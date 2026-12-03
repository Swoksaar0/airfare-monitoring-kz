import atexit
import contextlib
import copy
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import io
import json
import logging
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import httpx

_TEST_TMPDIR = Path(tempfile.mkdtemp(prefix="kz-airfare-tests-"))
atexit.register(lambda: shutil.rmtree(_TEST_TMPDIR, ignore_errors=True))

os.environ["DATABASE_URL"] = f"sqlite:///{(_TEST_TMPDIR / 'unit_test.sqlite3').as_posix()}"
os.environ["COLLECT_API_KEY"] = "test-operator-secret"
os.environ["TRAVELPAYOUTS_TOKEN"] = ""
os.environ["SERPAPI_KEY"] = ""

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.config import settings  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import CollectionRun, PriceAlert, PriceSnapshot, Route  # noqa: E402
from app import cli  # noqa: E402
from app.services.collector import (  # noqa: E402
    collect_prices_for_active_routes,
    fetch_travelpayouts_month_quotes,
    fetch_route_price_from_api,
    normalize_and_validate_quote,
    _evaluate_alerts_list,
    _persist_quote_and_check_alerts,
    _persist_quote_batched,
    _compute_observation_key,
    run_automated_collection,
    seed_initial_routes,
)
from app.services.providers.serpapi_flights import fetch_serpapi_google_flights_quotes  # noqa: E402
from app.services.schedule_plan import (  # noqa: E402
    build_fixed_cohort_dates,
    build_month_keys,
    build_target_dates,
)


@event.listens_for(engine, "connect")
def _enable_sqlite_fk(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _reset_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_initial_routes(db)


class SchedulePlanTests(unittest.TestCase):
    def test_fixed_cohorts_overlap_across_consecutive_days(self):
        day1 = build_fixed_cohort_dates(date(2026, 11, 30), weeks_ahead=5)
        day2 = build_fixed_cohort_dates(date(2026, 12, 1), weeks_ahead=5)

        self.assertTrue(len(day1) >= 8)
        self.assertTrue(all(d.weekday() in (0, 4) for d in day1))
        self.assertTrue(all(d > date(2026, 11, 30) for d in day1))
        overlap = set(day1) & set(day2)
        self.assertEqual(len(overlap), len(day1))

    def test_month_keys_crosses_year_boundary(self):
        keys = build_month_keys(date(2026, 11, 30), months=3)
        self.assertEqual(keys, ["2026-11", "2026-12", "2027-01"])

    def test_build_target_dates_sorted_and_unique(self):
        targets = build_target_dates(date(2026, 11, 30), include_rolling=True, weeks_ahead=4)
        self.assertEqual(targets, sorted(set(targets)))
        self.assertIn(date(2026, 12, 7), targets)


class SourceTimeTests(unittest.TestCase):
    def test_unknown_or_invalid_source_time_is_not_fresh(self):
        now = datetime(2026, 11, 30, 10, 0)
        for value in (None, "", "invalid", "2026-11-30", "2026-11-30T09:00:00"):
            with self.subTest(value=value), patch("app.services.collector.utcnow_naive", return_value=now):
                quote = normalize_and_validate_quote(
                    {"price": 20000, "found_at": value, "provider_fresh_window_hours": 1},
                    now.date() + timedelta(days=7),
                )
                self.assertIsNone(quote["source_found_at"])
                self.assertFalse(quote["is_fresh"])

    def test_explicit_source_time_is_normalized_and_checked(self):
        now = datetime(2026, 11, 30, 10, 0)
        cases = (
            ("2026-11-30T15:00:00+05:00", True),
            ("2026-11-30T10:00:00Z", True),
            ("2026-11-30T10:00:01Z", False),
            ("2026-11-28T10:00:00Z", True),
            ("2026-11-28T09:59:59Z", False),
        )
        with patch.object(settings, "CACHE_FRESHNESS_HOURS", 48):
            for value, expected in cases:
                with self.subTest(value=value), patch("app.services.collector.utcnow_naive", return_value=now):
                    quote = normalize_and_validate_quote(
                        {"price": 20000, "found_at": value}, now.date() + timedelta(days=7)
                    )
                    self.assertEqual(quote["is_fresh"], expected)
                    if expected and value.startswith("2026-11-30"):
                        self.assertEqual(quote["source_found_at"], now)

    def test_alerts_ignore_legacy_unverified_or_expired_source_times(self):
        now = datetime(2026, 11, 30, 10, 0)
        for value in (None, now + timedelta(seconds=1), now - timedelta(hours=49)):
            with self.subTest(value=value), patch("app.services.collector.utcnow_naive", return_value=now), patch.object(settings, "CACHE_FRESHNESS_HOURS", 48):
                snapshot = PriceSnapshot(price_kzt=20000, source_found_at=value, is_fresh=True, is_demo=False)
                alert = PriceAlert(threshold_kzt=25000)
                self.assertEqual(_evaluate_alerts_list([alert], snapshot), 0)
                self.assertIsNone(alert.last_notified_at)


    def test_alert_comparison_preserves_decimal_values(self):
        now = datetime(2026, 11, 30, 10, 0)
        snapshot = PriceSnapshot(price_kzt=Decimal("25000.01"), source_found_at=now, is_fresh=True, is_demo=False)
        with patch("app.services.collector.utcnow_naive", return_value=now):
            below = PriceAlert(threshold_kzt=Decimal("25000.00"))
            equal = PriceAlert(threshold_kzt=Decimal("25000.01"))
            previous = PriceAlert(threshold_kzt=Decimal("25000.02"), last_notified_price_kzt=Decimal("25000.02"))
            self.assertEqual(_evaluate_alerts_list([below, equal, previous], snapshot), 2)
            self.assertIsNone(below.last_notified_price_kzt)
            self.assertEqual(equal.last_notified_price_kzt, Decimal("25000.01"))
            self.assertEqual(previous.last_notified_price_kzt, Decimal("25000.01"))
            self.assertEqual(_evaluate_alerts_list([equal, previous], snapshot), 0)


class MoneyValidationTests(unittest.TestCase):
    def test_valid_prices_preserve_exact_minor_units(self):
        for value, expected in ((1, "1.00"), ("0.01", "0.01"), ("24567.10", "24567.10"),
                                (Decimal("123.4500"), "123.45"), (10000000, "10000000.00")):
            with self.subTest(value=value):
                quote = normalize_and_validate_quote({"price": value, "currency": "kzt"}, date.today())
                self.assertIsInstance(quote["price_kzt"], Decimal)
                self.assertEqual(str(quote["price_kzt"]), expected)

    def test_invalid_prices_are_rejected_without_rounding(self):
        values = (None, True, False, 0, -1, "NaN", "sNaN", "Infinity", "-Infinity",
                  float("nan"), float("inf"), "10000000.01", "0.001", "1.005",
                  "100.00000000000000001", "invalid", [], {})
        for value in values:
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_and_validate_quote({"price": value}, date.today())

    def test_unsupported_currency_is_rejected(self):
        with self.assertRaises(ValueError):
            normalize_and_validate_quote({"price": 20000, "currency": "USD"}, date.today())

    def test_monthly_batch_keeps_valid_quote_and_reports_invalid_prices(self):
        today = date(2026, 12, 1)
        dep = "2026-12-07T08:00:00+05:00"
        payload = {"currency": "kzt", "data": [
            {"departure_at": dep, "price": value}
            for value in ("broken", -10, "NaN", "20000.001", "21000.00", "20000.25")
        ]}
        client = MagicMock()
        client.get.return_value = httpx.Response(200, json=payload, request=httpx.Request("GET", "https://example.invalid"))
        with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "test-token"):
            result = fetch_travelpayouts_month_quotes("ALA", "NQZ", "2026-12", today, client)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["invalid_prices"], 4)
            self.assertEqual(len(result["quotes"]), 1)
            self.assertEqual(result["quotes"][0]["price"], Decimal("20000.25"))
            client.get.return_value = httpx.Response(
                200, content=b'{"currency":"kzt","data":[{"departure_at":"2026-12-07","price":100.00000000000000001}]}',
                request=httpx.Request("GET", "https://example.invalid"),
            )
            result = fetch_travelpayouts_month_quotes("ALA", "NQZ", "2026-12", today, client)
            self.assertEqual(result["status"], "invalid_payload")
            self.assertEqual(result["invalid_prices"], 1)
            self.assertEqual(result["quotes"], [])

    def test_serpapi_rejects_invalid_prices_before_selection(self):
        target = date.today() + timedelta(days=7)
        leg = {"departure_airport": {"id": "ALA", "time": f"{target} 07:30"}, "arrival_airport": {"id": "NQZ"}}
        payload = {"best_flights": [
            {"price": value, "flights": [leg]}
            for value in (True, "NaN", "0.005", 10000001, "21000.01", 20000)
        ]}
        client = MagicMock()
        client.get.return_value.json.return_value = payload
        result = fetch_serpapi_google_flights_quotes("ALA", "NQZ", target, "test-token", client=client)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["invalid_prices"], 4)
        self.assertEqual(len(result["quotes"]), 2)
        self.assertEqual(result["cheapest"]["price"], Decimal("20000.00"))
        payload["best_flights"] = payload["best_flights"][:4]
        result = fetch_serpapi_google_flights_quotes("ALA", "NQZ", target, "test-token", client=client)
        self.assertEqual(result["status"], "invalid_payload")
        self.assertEqual(result["quotes"], [])

    def test_batch_invalid_prices_do_not_abort_valid_database_writes(self):
        _reset_database()
        target = date.today() + timedelta(days=7)
        with SessionLocal() as db:
            routes = db.query(Route).order_by(Route.id).all()
            for route in routes[1:]:
                route.is_active = False
            db.commit()
            payload = {"currency": "kzt", "data": [
                {"departure_at": target.isoformat(), "price": value}
                for value in ("bad", "22000.25")
            ]}
            def response(url, params=None):
                data = payload if params["departure_at"] == target.strftime("%Y-%m") else {"data": []}
                return httpx.Response(200, json=data, request=httpx.Request("GET", "https://example.invalid"))
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "test-token"), patch("app.services.collector.httpx.Client") as client:
                client.return_value.__enter__.return_value.get.side_effect = response
                result = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
            self.assertEqual(result["status"], "partial")
            self.assertEqual(result["snapshots_saved"], 1)
            self.assertEqual(result["error_count"], 1)
            saved = db.query(PriceSnapshot).one()
            self.assertEqual(Decimal(str(saved.price_kzt)), Decimal("22000.25"))


class ProviderFailureTests(unittest.TestCase):
    def _calls(self, client):
        target = date.today() + timedelta(days=7)
        with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "secret-test-token"), patch(
            "app.services.collector.httpx.Client"
        ) as factory:
            factory.return_value.__enter__.return_value = client
            yield fetch_route_price_from_api("ALA", "NQZ", target)
            yield fetch_travelpayouts_month_quotes("ALA", "NQZ", target.strftime("%Y-%m"), client=client)
        yield fetch_serpapi_google_flights_quotes("ALA", "NQZ", target, "secret-test-token", client=client)

    def test_http_and_timeout_errors_do_not_expose_credentials(self):
        request = httpx.Request("GET", "https://example.invalid/?token=secret-test-token")
        for error in (
            httpx.HTTPStatusError("secret-test-token", request=request, response=httpx.Response(429, request=request)),
            httpx.ReadTimeout("secret-test-token", request=request),
        ):
            client = MagicMock()
            client.get.side_effect = error
            for result in self._calls(client):
                self.assertEqual(result["status"], "provider_error")
                self.assertNotIn("price", result)
                self.assertEqual(result["quotes"], [])
                self.assertNotIn("secret-test-token", str(result))

    def test_invalid_json_and_non_object_payloads_are_not_empty_searches(self):
        request = httpx.Request("GET", "https://example.invalid")
        for body in (b"not json", b"null", b"[]", b'"error"', b"{}"):
            client = MagicMock()
            client.get.return_value = httpx.Response(200, content=body, request=request)
            for result in self._calls(client):
                self.assertEqual(result["status"], "invalid_payload")
                self.assertNotIn("price", result)
                self.assertEqual(result["quotes"], [])

    def test_provider_declared_failure_overrides_fare_data(self):
        client = MagicMock()
        client.get.return_value.json.return_value = {
            "success": False, "error": "secret-test-token",
            "data": [{"price": 10000}], "best_flights": [{"price": 10000}],
        }
        for result in self._calls(client):
            self.assertEqual(result["status"], "provider_error")
            self.assertNotIn("price", result)
            self.assertEqual(result["quotes"], [])
            self.assertNotIn("secret-test-token", str(result))

    def test_explicit_empty_searches_remain_no_offer(self):
        client = MagicMock()
        client.get.return_value.json.return_value = {"success": True, "data": [], "best_flights": []}
        for result in self._calls(client):
            self.assertEqual(result["status"], "no_offer")
            self.assertNotIn("price", result)

    def test_serpapi_success_without_flight_lists_is_no_offer(self):
        target = date.today() + timedelta(days=7)
        for payload, expected in (
            ({"search_metadata": {"status": "Success"}}, "no_offer"),
            ({"search_metadata": {"status": "Success"}, "best_flights": None}, "invalid_payload"),
            ({"search_metadata": {"status": "Success"}, "other_flights": {}}, "invalid_payload"),
            ({"search_metadata": {"status": "Error"}}, "provider_error"),
            ({}, "invalid_payload"),
        ):
            with self.subTest(payload=payload):
                client = MagicMock()
                client.get.return_value.json.return_value = payload
                result = fetch_serpapi_google_flights_quotes(
                    "ALA", "NQZ", target, "offline-token", client=client
                )
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["quotes"], [])
                self.assertNotIn("cheapest", result)

    def test_serpapi_no_offer_is_not_a_collection_error(self):
        _reset_database()
        with SessionLocal() as db, patch.object(settings, "SERPAPI_KEY", "offline-token"), patch.object(
            settings, "SERPAPI_MAX_REQUESTS_PER_RUN", 1
        ), patch("app.services.collector.httpx.Client") as factory:
            factory.return_value.__enter__.return_value.get.return_value.json.return_value = {
                "search_metadata": {"status": "Success"}
            }
            result = run_automated_collection(db, mode="serpapi", trigger_mode="test")
            self.assertEqual(result["status"], "completed")
            self.assertEqual(result["error_count"], 0)
            self.assertEqual(result["empty_responses"], 1)
            self.assertEqual(db.query(PriceSnapshot).count(), 0)

    def test_failed_provider_runs_do_not_write_snapshots(self):
        _reset_database()
        with SessionLocal() as db, patch.object(settings, "TRAVELPAYOUTS_TOKEN", "test-token"), patch.object(
            settings, "SERPAPI_KEY", "test-token"
        ), patch("app.services.collector.httpx.Client") as factory:
            factory.return_value.__enter__.return_value.get.return_value.json.return_value = {"error": "quota exceeded"}
            for mode in ("travelpayouts", "serpapi"):
                result = run_automated_collection(db, mode=mode, trigger_mode="test")
                self.assertEqual(result["status"], "failed")
                self.assertGreater(result["error_count"], 0)
                self.assertEqual(result["snapshots_saved"], 0)
                self.assertEqual(result["empty_responses"], 0)
                self.assertEqual(db.query(PriceSnapshot).count(), 0)


class DemoIsolationTests(unittest.TestCase):
    def setUp(self):
        _reset_database()
        self.now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.target = self.now.date() + timedelta(days=7)
        with SessionLocal() as db:
            self.rid = db.query(Route).order_by(Route.id).first().id

    def test_demo_rows_are_excluded_from_history_analytics_and_status(self):
        with SessionLocal() as db:
            db.add_all([
                PriceSnapshot(route_id=self.rid, departure_date=self.target,
                              price_kzt=24000, is_demo=False, is_fresh=True,
                              source_found_at=self.now, collected_at=self.now,
                              days_before_departure=7),
                PriceSnapshot(route_id=self.rid, departure_date=self.target,
                              price_kzt=100, is_demo=True, is_fresh=True,
                              source_found_at=self.now, collected_at=self.now + timedelta(seconds=1),
                              days_before_departure=7),
                PriceSnapshot(route_id=self.rid, departure_date=self.target + timedelta(days=1),
                              price_kzt=100, is_demo=True, is_fresh=True,
                              days_before_departure=8),
            ])
            db.commit()
        with TestClient(app) as client:
            for fresh in (True, False):
                response = client.get(f"/api/v1/routes/{self.rid}/history",
                                      params={"only_fresh": fresh, "departure_date": self.target.isoformat()})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([r["price_kzt"] for r in response.json()], [24000])
            response = client.get(f"/api/v1/routes/{self.rid}/analytics",
                                  params={"departure_date": self.target.isoformat()})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["current_min_price_kzt"], 24000)
            self.assertEqual(response.json()["total_observations"], 1)
        status = cli.cmd_status()
        self.assertEqual(status["snapshots_count"], 1)
        self.assertEqual(status["distinct_route_date_cohorts"], 1)

    def test_synthetic_quotes_cannot_be_persisted_or_trigger_alerts(self):
        with SessionLocal() as db:
            for flag in ("is_synthetic", "is_demo"):
                raw = {"price": 100, flag: True}
                with self.assertRaises(ValueError):
                    _persist_quote_and_check_alerts(db, self.rid, raw, self.target)
                with self.assertRaises(ValueError):
                    _persist_quote_batched(db, self.rid, raw, self.target, None, {}, {})
            alert = PriceAlert(route_id=self.rid, departure_date=self.target, threshold_kzt=20000)
            demo = PriceSnapshot(price_kzt=100, is_demo=True, is_fresh=True, source_found_at=self.now)
            self.assertEqual(_evaluate_alerts_list([alert], demo), 0)
            self.assertIsNone(alert.last_notified_price_kzt)
            self.assertEqual(db.query(PriceSnapshot).count(), 0)

    def test_legacy_demo_does_not_suppress_real_cached_quote(self):
        raw = {"price": 24000, "provider": "travelpayouts", "is_cached": True}
        with SessionLocal() as db:
            demo = PriceSnapshot(route_id=self.rid, departure_date=self.target,
                                 price_kzt=24000, is_demo=True, is_fresh=True,
                                 collected_at=self.now, days_before_departure=7)
            db.add(demo)
            db.commit()
            result = _persist_quote_and_check_alerts(db, self.rid, raw, self.target)
            self.assertEqual(result, (True, False, 0))
            db.commit()
            self.assertEqual(demo.seen_count, 1)
            self.assertEqual(db.query(PriceSnapshot).filter_by(is_demo=False).count(), 1)
            result = _persist_quote_batched(db, self.rid, raw, self.target, None, {}, {})
            self.assertEqual(result, (True, False, 0))
            db.rollback()

    def test_demo_key_collision_is_not_counted_as_real_observation(self):
        raw = {"price": 24000, "found_at": self.now.isoformat() + "Z"}
        normalized = normalize_and_validate_quote(raw, self.target)
        key = _compute_observation_key(self.rid, normalized)
        normalized["is_demo"] = True
        with SessionLocal() as db:
            demo = PriceSnapshot(route_id=self.rid, observation_key=key, **normalized)
            db.add(demo)
            db.commit()
            with self.assertRaises(ValueError):
                _persist_quote_and_check_alerts(db, self.rid, raw, self.target)
            with self.assertRaises(ValueError):
                _persist_quote_batched(db, self.rid, raw, self.target, None, {key: demo}, {})
            self.assertEqual(demo.seen_count, 1)
            self.assertEqual(db.query(PriceSnapshot).filter_by(is_demo=False).count(), 0)


class CollectorAndDeduplicationTests(unittest.TestCase):
    def setUp(self):
        _reset_database()

    def test_travelpayouts_monthly_sweep_deduplicates_cache_hits(self):
        dep1 = (date.today() + timedelta(days=5)).isoformat()
        dep2 = (date.today() + timedelta(days=12)).isoformat()
        past_dep = (date.today() - timedelta(days=1)).isoformat()

        with SessionLocal() as db:
            routes = db.query(Route).order_by(Route.id.asc()).all()
            for r in routes[1:]:
                r.is_active = False
            active_route = routes[0]
            db.commit()

            price_for_dep1 = 22500

            def fake_get(url, params=None):
                month_filter = (params or {}).get("departure_at", "")
                all_items = [
                    {
                        "origin": active_route.origin_iata,
                        "destination": active_route.destination_iata,
                        "price": price_for_dep1,
                        "airline": "FS",
                        "flight_number": "7051",
                        "departure_at": f"{dep1}T08:15:00+05:00",
                        "transfers": 0,
                    },
                    {
                        "origin": active_route.origin_iata,
                        "destination": active_route.destination_iata,
                        "price": 26900,
                        "airline": "KC",
                        "flight_number": "851",
                        "departure_at": f"{dep2}T14:00:00+05:00",
                        "transfers": 0,
                    },
                    {
                        "origin": active_route.origin_iata,
                        "destination": active_route.destination_iata,
                        "price": 19000,
                        "airline": "DV",
                        "flight_number": "701",
                        "departure_at": f"{past_dep}T10:00:00+05:00",
                        "transfers": 0,
                    },
                ]
                filtered = [
                    item
                    for item in all_items
                    if not month_filter or item["departure_at"].startswith(month_filter)
                ]
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                resp.json.return_value = {
                    "success": True,
                    "currency": "kzt",
                    "data": filtered,
                }
                return resp

            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "test-tp-token"), patch(
                "app.services.collector.httpx.Client"
            ) as mock_client_cls:
                mock_client_cls.return_value.__enter__.return_value.get.side_effect = fake_get

                first = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
                self.assertEqual(first["status"], "completed")
                self.assertEqual(first["snapshots_saved"], 2)
                self.assertEqual(first["duplicates_skipped"], 0)

                snapshots = db.query(PriceSnapshot).order_by(PriceSnapshot.departure_date.asc()).all()
                self.assertEqual(len(snapshots), 2)
                self.assertIsNone(snapshots[0].source_found_at)
                self.assertIsNotNone(snapshots[0].flight_departure_at)
                self.assertFalse(snapshots[0].is_fresh)
                self.assertTrue(snapshots[0].is_cached)
                self.assertEqual(snapshots[0].seen_count, 1)

                # Replay exact same monthly response -> deduplicated
                second = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
                self.assertEqual(second["snapshots_saved"], 0)
                self.assertEqual(second["duplicates_skipped"], 2)
                self.assertEqual(db.query(PriceSnapshot).count(), 2)
                refreshed = db.query(PriceSnapshot).filter_by(id=snapshots[0].id).one()
                self.assertEqual(refreshed.seen_count, 2)

                # Price drops on dep1 while dep2 stays unchanged -> 1 saved, 1 duplicate
                price_for_dep1 = 21100
                third = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
                self.assertEqual(third["snapshots_saved"], 1)
                self.assertEqual(third["duplicates_skipped"], 1)
                self.assertEqual(db.query(PriceSnapshot).count(), 3)

                refreshed.observation_key = "legacy-batch-key"
                refreshed.collected_at -= timedelta(days=70)
                db.commit()
                price_for_dep1 = 22500
                fourth = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
                self.assertEqual(fourth["snapshots_saved"], 1)
                self.assertEqual(fourth["duplicates_skipped"], 1)
                self.assertEqual(db.query(PriceSnapshot).count(), 4)
                self.assertEqual(refreshed.seen_count, 2)

    def test_single_collection_reuses_recent_legacy_cached_identity(self):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        target = now.date() + timedelta(days=7)
        raw = {"price": "25000.01", "provider": "travelpayouts", "is_cached": True}
        with SessionLocal() as db:
            rid = db.query(Route).first().id
            with patch("app.services.collector.utcnow_naive", return_value=now - timedelta(days=1)):
                normalized = normalize_and_validate_quote(raw, target)
            db.add(PriceSnapshot(route_id=rid, observation_key="legacy-key", **normalized))
            db.commit()
            with patch("app.services.collector.utcnow_naive", return_value=now):
                self.assertEqual(_persist_quote_and_check_alerts(db, rid, raw, target), (False, True, 0))
            db.commit()
            row = db.query(PriceSnapshot).one()
            self.assertEqual(row.observation_key, "legacy-key")
            self.assertEqual(row.seen_count, 2)
            self.assertEqual(row.collected_at, now - timedelta(days=1))
            self.assertEqual(row.last_seen_at, now)

    def test_unknown_cache_price_return_and_window(self):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        target = now.date() + timedelta(days=7)
        with SessionLocal() as db:
            rid = db.query(Route).first().id
            for hours, price, saved in [(0, 40869, True), (1, 40869, False),
                                        (2, 50000, True), (3, 40869, True),
                                        (4, 40869, False), (52, 40869, True)]:
                with patch("app.services.collector.utcnow_naive", return_value=now + timedelta(hours=hours)):
                    result = _persist_quote_and_check_alerts(db, rid, {"price": price, "is_cached": True}, target)
                self.assertEqual(result, (saved, not saved, 0))
                db.commit()
            rows = db.query(PriceSnapshot).order_by(PriceSnapshot.collected_at).all()
            self.assertEqual([r.price_kzt for r in rows], [40869, 50000, 40869, 40869])
            self.assertEqual([r.seen_count for r in rows], [2, 1, 2, 1])
            self.assertTrue(all(r.source_found_at is None and not r.is_fresh for r in rows))

    def test_observation_identity_distinguishes_context_and_source_time(self):
        now = datetime(2026, 11, 30, 10)
        target = now.date() + timedelta(days=7)
        raw = {"price": "25000.01", "provider": "travelpayouts", "is_cached": True,
               "airline": "KC", "flight_number": "851",
               "flight_departure_at": f"{target}T08:00:00+05:00"}
        with patch("app.services.collector.utcnow_naive", return_value=now):
            base = normalize_and_validate_quote(raw, target)
            key = _compute_observation_key(1, base)
            self.assertNotEqual(key, _compute_observation_key(2, base))
            for change in (
                {"departure_date": target + timedelta(days=1)},
                {"provider": "other"}, {"airline_code": "FS"}, {"flight_number": "852"},
                {"transfers": 1}, {"price_kzt": Decimal("25000.02")},
                {"flight_departure_at": base["flight_departure_at"] + timedelta(hours=1)},
                {"source_found_at": now - timedelta(hours=1)}, {"is_cached": False},
            ):
                with self.subTest(change=change):
                    self.assertNotEqual(key, _compute_observation_key(1, {**base, **change}))
            self.assertNotEqual(key, _compute_observation_key(1, {**base, "collected_at": now + timedelta(days=3)}))
            first = normalize_and_validate_quote({**raw, "found_at": "2026-11-30T09:00:00Z"}, target)
            offset = normalize_and_validate_quote({**raw, "found_at": "2026-11-30T14:00:00+05:00"}, target)
            later = normalize_and_validate_quote({**raw, "found_at": "2026-11-30T09:01:00Z"}, target)
            self.assertEqual(_compute_observation_key(1, first), _compute_observation_key(1, offset))
            self.assertNotEqual(_compute_observation_key(1, first), _compute_observation_key(1, later))

    def test_batched_collection_triggers_alert_once_and_suppresses_replay(self):
        utc_today = datetime.now(timezone.utc).date()
        dep_date = utc_today + timedelta(days=6)
        dep_str = dep_date.isoformat()
        found_at = datetime.now(timezone.utc).isoformat()

        with SessionLocal() as db:
            routes = db.query(Route).order_by(Route.id.asc()).all()
            for r in routes[1:]:
                r.is_active = False
            active_route = routes[0]
            db.add(
                PriceAlert(
                    device_token="test-fcm-device",
                    route_id=active_route.id,
                    departure_date=dep_date,
                    threshold_kzt=25000,
                    is_active=True,
                )
            )
            db.commit()

            def fake_get(url, params=None):
                month_filter = (params or {}).get("departure_at", "")
                items = [
                    {
                        "origin": active_route.origin_iata,
                        "destination": active_route.destination_iata,
                        "price": 22500,
                        "airline": "FS",
                        "flight_number": "7051",
                        "departure_at": f"{dep_str}T08:15:00+05:00",
                        "found_at": found_at,
                        "transfers": 0,
                    }
                ]
                filtered = [i for i in items if not month_filter or i["departure_at"].startswith(month_filter)]
                resp = MagicMock()
                resp.raise_for_status.return_value = None
                resp.json.return_value = {"success": True, "currency": "kzt", "data": filtered}
                return resp

            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "test-tp-token"), patch(
                "app.services.collector.httpx.Client"
            ) as mock_client_cls:
                mock_client_cls.return_value.__enter__.return_value.get.side_effect = fake_get

                first = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
                self.assertEqual(first["alerts_triggered"], 1)

                second = run_automated_collection(db, mode="travelpayouts", trigger_mode="test")
                self.assertEqual(second["alerts_triggered"], 0)
                self.assertEqual(second["duplicates_skipped"], 1)


class SerpApiAdapterTests(unittest.TestCase):
    def setUp(self):
        _reset_database()

    def _matching_response(self, payload, params):
        result = copy.deepcopy(payload)
        result["search_metadata"]["created_at"] = datetime.now(timezone.utc).isoformat()
        for key in ("best_flights", "other_flights"):
            for itinerary in result.get(key, []):
                legs = itinerary["flights"]
                legs[0]["departure_airport"] = {"id": params["departure_id"], "time": params["outbound_date"] + " 07:30"}
                legs[-1]["arrival_airport"]["id"] = params["arrival_id"]
        return httpx.Response(200, json=result, request=httpx.Request("GET", "https://example.invalid"))

    def test_serpapi_parses_direct_cheapest_quote_and_respects_budget(self):
        target = date.today() + timedelta(days=7)
        mock_payload = {
            "search_metadata": {"status": "Success"},
            "best_flights": [
                {
                    "price": 29500,
                    "flights": [
                        {
                            "airline": "Air Astana",
                            "flight_number": "KC 851",
                            "departure_airport": {"id": "ALA", "time": f"{target.isoformat()} 07:30"},
                            "arrival_airport": {"id": "NQZ", "time": f"{target.isoformat()} 09:15"},
                        }
                    ],
                },
                {
                    "price": 15200,
                    "flights": [
                        {
                            "airline": "SCAT",
                            "flight_number": "DV 701",
                            "departure_airport": {"id": "ALA", "time": f"{target.isoformat()} 06:00"},
                            "arrival_airport": {"id": "CIT", "time": f"{target.isoformat()} 07:10"},
                        },
                        {
                            "airline": "SCAT",
                            "flight_number": "DV 702",
                            "departure_airport": {"id": "CIT", "time": f"{target.isoformat()} 09:00"},
                            "arrival_airport": {"id": "NQZ", "time": f"{target.isoformat()} 10:45"},
                        },
                    ],
                },
            ],
            "other_flights": [
                {
                    "price": 19900,
                    "flights": [
                        {
                            "airline": "FlyArystan",
                            "flight_number": "FS 7121",
                            "departure_airport": {"id": "ALA", "time": f"{target.isoformat()} 11:20"},
                            "arrival_airport": {"id": "NQZ", "time": f"{target.isoformat()} 13:05"},
                        }
                    ],
                }
            ],
        }

        mock_client = MagicMock()
        mock_client.get.return_value.raise_for_status.return_value = None
        mock_client.get.return_value.json.return_value = mock_payload

        res = fetch_serpapi_google_flights_quotes(
            "ALA",
            "NQZ",
            target,
            api_key="test-serp-key",
            direct_only=True,
            client=mock_client,
        )
        self.assertEqual(res["status"], "ok")
        self.assertFalse(res["is_synthetic"])
        self.assertEqual(len(res["quotes"]), 2)
        self.assertEqual(res["cheapest"]["price"], 19900.0)
        self.assertEqual(res["cheapest"]["airline"], "FS")
        self.assertEqual(res["cheapest"]["flight_number"], "7121")
        self.assertTrue(res["cheapest"]["is_cached"])
        self.assertIsNone(res["cheapest"]["found_at"])

        with SessionLocal() as db, patch.object(settings, "SERPAPI_KEY", "test-serp-key"), patch.object(
            settings, "SERPAPI_MAX_REQUESTS_PER_RUN", 3
        ), patch("app.services.collector.httpx.Client") as mock_http_cls:
            mock_http_cls.return_value.__enter__.return_value.get.side_effect = (
                lambda url, params=None: self._matching_response(mock_payload, params)
            )
            summary = run_automated_collection(db, mode="serpapi", trigger_mode="test")
            self.assertEqual(summary["requests_made"], 3)
            live_rows = db.query(PriceSnapshot).filter_by(provider="serpapi_google_flights").all()
            self.assertGreaterEqual(len(live_rows), 1)
            self.assertTrue(live_rows[0].is_cached)
            self.assertIsNotNone(live_rows[0].source_found_at)
            self.assertEqual(summary["error_count"], 0)

    def test_serpapi_daily_guard_counts_empty_and_failed_attempts(self):
        for status_code, expected in ((200, "completed"), (503, "failed")):
            with self.subTest(status_code=status_code):
                _reset_database()
                with patch.object(settings, "SERPAPI_KEY", "offline-serp"), patch.object(
                    settings, "SERPAPI_MAX_REQUESTS_PER_RUN", 2
                ), patch.object(settings, "TRAVELPAYOUTS_TOKEN", ""), patch.object(
                    settings, "MAX_REQUESTS_PER_RUN", 80
                ), patch("app.services.collector.httpx.Client") as factory:
                    get = factory.return_value.__enter__.return_value.get
                    get.side_effect = lambda url, params=None: httpx.Response(
                        status_code, json={"search_metadata": {"status": "Success"}},
                        request=httpx.Request("GET", url),
                    )
                    with SessionLocal() as db:
                        first = run_automated_collection(db, mode="hybrid", trigger_mode="test")
                        self.assertEqual(first["status"], expected)
                        self.assertEqual(first["requests_made"], 2)
                        self.assertEqual(db.query(PriceSnapshot).count(), 0)
                    with SessionLocal() as db:
                        second = run_automated_collection(db, mode="serpapi", trigger_mode="test")
                        self.assertEqual(second["requests_made"], 0)
                        self.assertEqual(second["tiers"]["serpapi_google_flights"]["skipped_reason"],
                                         "already_collected_today")
                        self.assertEqual(get.call_count, 2)
                        prior_day = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=1)
                        db.query(CollectionRun).update({CollectionRun.started_at: prior_day,
                                                       CollectionRun.finished_at: prior_day})
                        db.commit()
                    with SessionLocal() as db:
                        third = run_automated_collection(db, mode="serpapi", trigger_mode="test")
                        self.assertEqual(third["requests_made"], 2)
                        fourth = run_automated_collection(db, mode="hybrid", trigger_mode="test")
                        self.assertEqual(fourth["requests_made"], 0)
                        self.assertEqual(get.call_count, 4)

    def test_serpapi_guard_does_not_count_travelpayouts_or_zero_request_runs(self):
        with SessionLocal() as db, patch.object(settings, "SERPAPI_KEY", "offline-serp"), patch.object(
            settings, "TRAVELPAYOUTS_TOKEN", "offline-tp"
        ), patch.object(settings, "SERPAPI_MAX_REQUESTS_PER_RUN", 2), patch.object(
            settings, "MAX_REQUESTS_PER_RUN", 1
        ), patch("app.services.collector.httpx.Client") as factory:
            get = factory.return_value.__enter__.return_value.get
            get.side_effect = lambda url, params=None: httpx.Response(
                200, json=({"search_metadata": {"status": "Success"}} if "serpapi.com" in url
                           else {"success": True, "data": []}), request=httpx.Request("GET", url),
            )
            first = run_automated_collection(db, mode="hybrid", trigger_mode="test")
            self.assertEqual(first["tiers"]["serpapi_google_flights"]["requests"], 0)
            with patch.object(settings, "MAX_REQUESTS_PER_RUN", 0):
                zero = run_automated_collection(db, mode="serpapi", trigger_mode="test")
                self.assertEqual(zero["requests_made"], 0)
            second = run_automated_collection(db, mode="serpapi", trigger_mode="test")
            self.assertEqual(second["requests_made"], 1)
            third = run_automated_collection(db, mode="hybrid", trigger_mode="test")
            self.assertEqual(third["tiers"]["travelpayouts"]["requests"], 1)
            self.assertEqual(third["tiers"]["serpapi_google_flights"]["requests"], 0)
            self.assertEqual(get.call_count, 3)

    def test_serpapi_daily_guard_skips_second_same_day_run_unless_forced(self):
        target = datetime.now(timezone.utc).date() + timedelta(days=7)
        mock_payload = {
            "search_metadata": {"status": "Success"},
            "best_flights": [
                {
                    "price": 24500,
                    "flights": [
                        {
                            "airline": "FlyArystan",
                            "flight_number": "FS 7057",
                            "departure_airport": {"id": "ALA", "time": f"{target.isoformat()} 18:00"},
                            "arrival_airport": {"id": "NQZ", "time": f"{target.isoformat()} 19:45"},
                        }
                    ],
                }
            ],
        }
        mock_client = MagicMock()
        mock_client.get.return_value.raise_for_status.return_value = None
        mock_client.get.return_value.json.return_value = mock_payload

        with SessionLocal() as db, patch.object(settings, "SERPAPI_KEY", "test-serp-key"), patch.object(
            settings, "SERPAPI_MAX_REQUESTS_PER_RUN", 2
        ), patch("app.services.collector.httpx.Client") as mock_http_cls:
            mock_http_cls.return_value.__enter__.return_value.get.side_effect = (
                lambda url, params=None: self._matching_response(mock_payload, params)
            )
            first = run_automated_collection(db, mode="serpapi", trigger_mode="test")
            self.assertEqual(first["status"], "completed")
            self.assertEqual(first["tiers"]["serpapi_google_flights"]["requests"], 2)

            second = run_automated_collection(db, mode="serpapi", trigger_mode="test")
            self.assertEqual(second["status"], "completed")
            self.assertEqual(second["requests_made"], 0)
            self.assertEqual(second["tiers"]["serpapi_google_flights"]["requests"], 0)
            self.assertEqual(
                second["tiers"]["serpapi_google_flights"]["skipped_reason"],
                "already_collected_today",
            )

            forced = run_automated_collection(
                db, mode="serpapi", trigger_mode="test", force_serpapi=True
            )
            self.assertEqual(forced["tiers"]["serpapi_google_flights"]["requests"], 2)


class AnalyticsFreshnessTests(unittest.TestCase):
    def setUp(self):
        _reset_database()
        self.now = datetime.now(timezone.utc).replace(tzinfo=None)
        self.target = self.now.date() + timedelta(days=7)
        with SessionLocal() as db:
            self.rid = db.query(Route).order_by(Route.id).first().id

    def add_snapshot(self, price, collected_at, source_found_at=None, **kwargs):
        with SessionLocal() as db:
            db.add(PriceSnapshot(route_id=self.rid, departure_date=self.target,
                                 price_kzt=price, collected_at=collected_at,
                                 source_found_at=source_found_at, days_before_departure=7,
                                 **kwargs))
            db.commit()

    def test_history_rechecks_source_time_without_changing_database(self):
        self.add_snapshot(20000, self.now - timedelta(minutes=3), is_fresh=True)
        self.add_snapshot(21000, self.now - timedelta(minutes=2),
                          self.now - timedelta(hours=settings.CACHE_FRESHNESS_HOURS + 1), is_fresh=True)
        self.add_snapshot(22000, self.now - timedelta(minutes=1),
                          self.now + timedelta(hours=1), is_fresh=True)
        self.add_snapshot(23000, self.now, self.now, is_fresh=True)
        with TestClient(app) as client:
            path = f"/api/v1/routes/{self.rid}/history"
            params = {"departure_date": self.target.isoformat()}
            strict = client.get(path, params=params).json()
            self.assertEqual([row["price_kzt"] for row in strict], [23000])
            all_rows = client.get(path, params={**params, "only_fresh": False}).json()
            self.assertEqual([row["is_fresh"] for row in all_rows], [False, False, False, True])
        with SessionLocal() as db:
            self.assertEqual(db.query(PriceSnapshot).filter_by(is_fresh=True).count(), 4)

    def test_cached_only_analytics_exposes_observations_without_current_price(self):
        self.add_snapshot(24000, self.now - timedelta(hours=2), is_fresh=False)
        self.add_snapshot(20000, self.now, is_fresh=True)
        self.add_snapshot(100, self.now, is_fresh=True, is_demo=True)
        with TestClient(app) as client:
            response = client.get(f"/api/v1/routes/{self.rid}/analytics",
                                  params={"departure_date": self.target.isoformat()})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertIsNone(result["current_min_price_kzt"])
        self.assertIsNone(result["historical_median_kzt"])
        self.assertEqual(result["price_assessment"], "INSUFFICIENT_DATA")
        self.assertEqual(result["total_observations"], 0)
        self.assertEqual(result["latest_observed_price_kzt"], 20000)
        self.assertEqual(result["observed_historical_median_kzt"], 24000)
        self.assertEqual(result["observed_total_observations"], 2)
        self.assertFalse(result["latest_observed_is_fresh"])
        self.assertEqual(result["latest_observed_provider"], "travelpayouts")

    def test_verified_and_unverified_analytics_stay_distinct(self):
        prior = self.now - timedelta(hours=2)
        self.add_snapshot(25000, prior, prior, is_fresh=True, provider="serpapi_google_flights")
        self.add_snapshot(22000, self.now - timedelta(hours=1), self.now - timedelta(hours=1),
                          is_fresh=True, provider="serpapi_google_flights")
        self.add_snapshot(19000, self.now, is_fresh=False)
        with TestClient(app) as client:
            result = client.get(f"/api/v1/routes/{self.rid}/analytics",
                                params={"departure_date": self.target.isoformat()}).json()
        self.assertEqual(result["current_min_price_kzt"], 22000)
        self.assertEqual(result["historical_median_kzt"], 25000)
        self.assertEqual(result["total_observations"], 2)
        self.assertEqual(result["latest_observed_price_kzt"], 19000)
        self.assertFalse(result["latest_observed_is_fresh"])
        self.assertEqual(result["observed_total_observations"], 3)


    def analytics(self):
        with TestClient(app) as client:
            response = client.get(f"/api/v1/routes/{self.rid}/analytics",
                                  params={"departure_date": self.target.isoformat()})
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_expired_verified_history_contributes_to_prior_median(self):
        old = self.now - timedelta(hours=settings.CACHE_FRESHNESS_HOURS + 24)
        self.add_snapshot(10000, old, old, is_fresh=False, seen_count=12)
        self.add_snapshot(20000, self.now, self.now, is_fresh=True)
        result = self.analytics()
        self.assertEqual(result["current_min_price_kzt"], 20000)
        self.assertEqual(result["historical_median_kzt"], 10000)
        self.assertEqual(result["expected_price_linear_kzt"], 10000)
        self.assertEqual(result["price_assessment"], "HIGH")
        self.assertEqual(result["total_observations"], 2)

    def test_invalid_or_later_history_cannot_influence_assessment(self):
        old = self.now - timedelta(hours=3)
        current = self.now - timedelta(hours=1)
        self.add_snapshot(10000, old, old, is_fresh=True)
        self.add_snapshot(100, old, None, is_fresh=True)
        self.add_snapshot(200, old, old + timedelta(minutes=1), is_fresh=True)
        self.add_snapshot(300, old, old - timedelta(hours=settings.CACHE_FRESHNESS_HOURS + 1),
                          is_fresh=True)
        self.add_snapshot(400, old, old, is_demo=True, is_fresh=True)
        self.add_snapshot(20000, current, current, is_fresh=True)
        self.add_snapshot(90000, self.now, self.now, is_fresh=False)
        result = self.analytics()
        self.assertEqual(result["current_min_price_kzt"], 20000)
        self.assertEqual(result["historical_median_kzt"], 10000)
        self.assertEqual(result["total_observations"], 2)
        self.assertEqual(result["latest_observed_price_kzt"], 90000)

    def test_constant_and_hand_calculable_prior_histories(self):
        for prices, current_price, median, assessment in (
            ([10000, 20000], 15000, 15000, "TYPICAL"),
            ([20000, 30000], 15000, 25000, "LOW"),
            ([15000, 15000], 15000, 15000, "TYPICAL"),
            ([10000.01, 20000.01], 16200.01, 15000.01, "TYPICAL"),
        ):
            with self.subTest(prices=prices, current_price=current_price):
                with SessionLocal() as db:
                    db.query(PriceSnapshot).delete()
                    db.commit()
                for i, price in enumerate(prices):
                    stamp = self.now - timedelta(hours=3-i)
                    self.add_snapshot(price, stamp, stamp, is_fresh=True)
                self.add_snapshot(current_price, self.now, self.now, is_fresh=True)
                result = self.analytics()
                self.assertEqual(result["historical_median_kzt"], median)
                self.assertEqual(result["expected_price_linear_kzt"], median)
                self.assertEqual(result["price_assessment"], assessment)
                self.assertEqual(result["total_observations"], 3)

    def test_legacy_replays_do_not_weight_history_or_analytics(self):
        old = self.now - timedelta(hours=3)
        replay = self.now - timedelta(hours=2)
        mid = self.now - timedelta(hours=1)
        self.add_snapshot(10000, old, old, is_fresh=True,
                          observation_key="legacy-a", seen_count=2, last_seen_at=old)
        self.add_snapshot(10000, replay, old, is_fresh=True,
                          observation_key="legacy-b", seen_count=3, last_seen_at=replay)
        self.add_snapshot(30000, mid, mid, is_fresh=True, last_seen_at=mid)
        self.add_snapshot(20000, self.now, self.now, is_fresh=True, last_seen_at=self.now)
        with TestClient(app) as client:
            history = client.get(f"/api/v1/routes/{self.rid}/history", params={
                "departure_date": self.target.isoformat(), "only_fresh": False,
            }).json()
        self.assertEqual([row["price_kzt"] for row in history], [10000, 30000, 20000])
        self.assertEqual(history[0]["seen_count"], 5)
        self.assertEqual(datetime.fromisoformat(history[0]["last_seen_at"]), replay)
        result = self.analytics()
        self.assertEqual(result["historical_median_kzt"], 20000)
        self.assertEqual(result["price_assessment"], "TYPICAL")
        self.assertEqual(result["total_observations"], 3)
        self.assertEqual(result["observed_total_observations"], 3)
        with SessionLocal() as db:
            self.assertEqual(db.query(PriceSnapshot).count(), 4)
            self.assertEqual(db.query(PriceSnapshot).filter_by(observation_key="legacy-a").one().seen_count, 2)

    def test_unknown_cache_replays_preserve_distinct_provider_and_price(self):
        old = self.now - timedelta(days=4)
        self.add_snapshot(10000, old, is_fresh=False, observation_key="cached-a")
        self.add_snapshot(20000, old + timedelta(hours=1), is_fresh=False)
        self.add_snapshot(10000, self.now, is_fresh=False, observation_key="cached-b")
        self.add_snapshot(10000, self.now, is_fresh=False, provider="another-provider")
        with TestClient(app) as client:
            path = f"/api/v1/routes/{self.rid}/history"
            params = {"departure_date": self.target.isoformat()}
            history = client.get(path, params={**params, "only_fresh": False}).json()
            self.assertEqual(client.get(path, params=params).json(), [])
        self.assertEqual([row["price_kzt"] for row in history], [10000, 20000, 10000, 10000])
        self.assertEqual(history[0]["seen_count"], 1)
        self.assertEqual(self.analytics()["observed_total_observations"], 4)
        self.assertEqual(self.analytics()["latest_observed_price_kzt"], 10000)
        with SessionLocal() as db:
            self.assertEqual(db.query(PriceSnapshot).count(), 4)

    def test_legacy_unknown_cache_groups_only_consecutive_within_window(self):
        old = self.now - timedelta(hours=60)
        for hours, price in [(0, 40869), (1, 40869), (2, 50000), (3, 40869),
                             (4, 40869), (52, 40869)]:
            stamp = old + timedelta(hours=hours)
            self.add_snapshot(price, stamp, is_fresh=False, last_seen_at=stamp,
                              observation_key=f"legacy-cache-{hours}")
        with TestClient(app) as client:
            history = client.get(f"/api/v1/routes/{self.rid}/history", params={
                "departure_date": self.target.isoformat(), "only_fresh": False,
            }).json()
        self.assertEqual([row["price_kzt"] for row in history], [40869, 50000, 40869, 40869])
        self.assertEqual([row["seen_count"] for row in history], [2, 1, 2, 1])
        result = self.analytics()
        self.assertEqual(result["latest_observed_price_kzt"], 40869)
        self.assertEqual(result["observed_total_observations"], 4)
        self.assertIsNone(result["current_min_price_kzt"])
        with SessionLocal() as db:
            self.assertEqual(db.query(PriceSnapshot).count(), 6)

    def mobile_contract_payloads(self):
        clock = datetime(2026, 12, 1, 12)
        self.target = date(2026, 12, 8)
        old = clock - timedelta(hours=72)
        current = clock - timedelta(hours=1)
        replay = clock - timedelta(minutes=30)
        self.add_snapshot(25000.50, old, old, is_fresh=False,
                          last_seen_at=old, provider="serpapi_google_flights")
        self.add_snapshot(22000.25, current, current, is_fresh=True,
                          last_seen_at=current, provider="serpapi_google_flights")
        self.add_snapshot(22000.25, replay, current, is_fresh=True,
                          last_seen_at=replay, provider="serpapi_google_flights")
        self.add_snapshot(19000.99, clock, is_fresh=False, last_seen_at=clock)
        self.add_snapshot(1, clock, clock, is_demo=True, last_seen_at=clock)
        mixed_date = self.target
        self.target += timedelta(days=1)
        self.add_snapshot(24000.50, current, is_fresh=False, last_seen_at=current)
        self.add_snapshot(20000.25, clock, is_fresh=False, last_seen_at=clock)
        cached_date = self.target
        empty_date = self.target + timedelta(days=1)
        cases = {}
        with patch.object(settings, "CACHE_FRESHNESS_HOURS", 48), \
                patch("app.main.utcnow_naive", return_value=clock), \
                patch("app.services.analytics.utcnow_naive", return_value=clock), \
                TestClient(app) as client:
            for name, target in (("mixed", mixed_date), ("cached_only", cached_date),
                                 ("empty", empty_date)):
                params = {"departure_date": target.isoformat()}
                prefix = f"/api/v1/routes/{self.rid}"
                responses = {
                    "history_all": client.get(prefix + "/history", params={**params, "only_fresh": False}),
                    "history_fresh": client.get(prefix + "/history", params=params),
                    "analytics": client.get(prefix + "/analytics", params=params),
                }
                for response in responses.values():
                    self.assertEqual(response.status_code, 200)
                cases[name] = {"departure_date": target.isoformat(),
                               **{key: response.json() for key, response in responses.items()}}
        return {"fixture_clock_utc": clock.isoformat() + "Z", "route_id": self.rid,
                "cases": cases}

    def test_mobile_contract_fixture_matches_backend_responses(self):
        actual = self.mobile_contract_payloads()
        mixed = actual["cases"]["mixed"]
        self.assertEqual([row["price_kzt"] for row in mixed["history_all"]],
                         [25000.50, 22000.25, 19000.99])
        self.assertEqual(mixed["history_all"][1]["seen_count"], 2)
        self.assertEqual(mixed["analytics"]["current_min_price_kzt"], 22000.25)
        self.assertEqual(mixed["analytics"]["historical_median_kzt"], 25000.50)
        self.assertEqual(mixed["analytics"]["latest_observed_price_kzt"], 19000.99)
        cached = actual["cases"]["cached_only"]
        self.assertEqual(cached["history_fresh"], [])
        self.assertIsNone(cached["analytics"]["current_min_price_kzt"])
        self.assertEqual(cached["analytics"]["price_assessment"], "INSUFFICIENT_DATA")
        self.assertEqual(actual["cases"]["empty"]["history_all"], [])
        path = Path(__file__).parent / "fixtures" / "issue21_mobile_contract.json"
        self.assertEqual(actual, json.loads(path.read_text(encoding="utf-8")))

    def test_expired_only_history_does_not_create_current_price(self):
        old = self.now - timedelta(hours=settings.CACHE_FRESHNESS_HOURS + 24)
        self.add_snapshot(10000, old, old, is_fresh=False)
        result = self.analytics()
        self.assertIsNone(result["current_min_price_kzt"])
        self.assertIsNone(result["historical_median_kzt"])
        self.assertIsNone(result["expected_price_linear_kzt"])
        self.assertEqual(result["price_assessment"], "INSUFFICIENT_DATA")
        self.assertEqual(result["latest_observed_price_kzt"], 10000)
        self.assertFalse(result["latest_observed_is_fresh"])


class ApiEndpointTests(unittest.TestCase):
    def setUp(self):
        _reset_database()

    def test_collection_rejects_unauthorized_requests_before_dispatch(self):
        cases = (
            ("test-operator-secret", {}),
            ("test-operator-secret", {"X-Collect-Token": "wrong-token"}),
            ("test-operator-secret", {"Authorization": "Basic wrong-token"}),
            ("test-operator-secret", {"Authorization": "Bearer "}),
            ("test-operator-secret", [(b"x-collect-token", b"\xe9")]),
            ("test-operator-secret", [(b"authorization", b"Bearer \xe9")]),
            ("", {"X-Collect-Token": "test-operator-secret"}),
        )
        with TestClient(app) as client, patch(
            "app.main.collect_prices_for_active_routes"
        ) as single, patch("app.main.run_automated_collection") as automated:
            for mode in ("single", "hybrid", "travelpayouts", "serpapi"):
                for key, headers in cases:
                    with self.subTest(mode=mode, headers=headers), patch.object(
                        settings, "COLLECT_API_KEY", key
                    ):
                        response = client.post(
                            "/api/v1/collect", params={"mode": mode}, headers=headers
                        )
                        self.assertEqual(response.status_code, 401)
                        self.assertEqual(response.json(), {"detail": "Operator authorization required"})
            single.assert_not_called()
            automated.assert_not_called()
        with SessionLocal() as db:
            self.assertEqual(db.query(PriceSnapshot).count(), 0)
            self.assertEqual(db.query(CollectionRun).count(), 0)

    def test_collection_accepts_both_operator_header_formats(self):
        with TestClient(app) as client, patch.object(
            settings, "COLLECT_API_KEY", "test-operator-secret"
        ), patch("app.main.collect_prices_for_active_routes", return_value={"status": "completed"}) as single, patch(
            "app.main.run_automated_collection", return_value={"status": "completed"}
        ) as automated:
            for headers in (
                {"X-Collect-Token": "test-operator-secret"},
                {"Authorization": "bEaReR test-operator-secret"},
            ):
                for mode in ("single", "hybrid", "travelpayouts", "serpapi"):
                    with self.subTest(mode=mode, headers=headers):
                        response = client.post("/api/v1/collect", params={"mode": mode}, headers=headers)
                        self.assertEqual(response.status_code, 200)
            self.assertEqual(single.call_count, 2)
            self.assertEqual(automated.call_count, 6)

    def test_authorized_collection_enforces_http_request_budgets(self):
        cases = (
            ("single", 2, 8, 2, 0),
            ("travelpayouts", 3, 8, 3, 0),
            ("serpapi", 5, 2, 0, 2),
            ("hybrid", 2, 8, 2, 0),
            ("hybrid", 13, 8, 12, 1),
            ("hybrid", 20, 2, 12, 2),
        )
        for mode, budget, serp_budget, tp_expected, serp_expected in cases:
            for failure in (False, True):
                with self.subTest(mode=mode, budget=budget, failure=failure):
                    _reset_database()
                    counts = {"tp": 0, "serp": 0}

                    def response(url, params=None):
                        is_serp = "serpapi.com" in url
                        counts["serp" if is_serp else "tp"] += 1
                        payload = ({"search_metadata": {"status": "Success"}}
                                   if is_serp else {"success": True, "data": []})
                        return httpx.Response(503 if failure else 200, json=payload,
                                              request=httpx.Request("GET", url))

                    with TestClient(app) as client, patch.object(
                        settings, "TRAVELPAYOUTS_TOKEN", "offline-tp"
                    ), patch.object(settings, "SERPAPI_KEY", "offline-serp"), patch.object(
                        settings, "MAX_REQUESTS_PER_RUN", budget
                    ), patch.object(settings, "SERPAPI_MAX_REQUESTS_PER_RUN", serp_budget), patch(
                        "app.services.collector.build_month_keys", return_value=[date.today().strftime("%Y-%m")]
                    ), patch("app.services.collector.httpx.Client") as factory:
                        factory.return_value.__enter__.return_value.get.side_effect = response
                        result = client.post("/api/v1/collect", params={"mode": mode},
                                             headers={"X-Collect-Token": "test-operator-secret"})
                    self.assertEqual(result.status_code, 200)
                    summary = result.json()
                    expected = tp_expected + serp_expected
                    self.assertEqual(counts, {"tp": tp_expected, "serp": serp_expected})
                    self.assertEqual(summary["requests_made"], expected)
                    self.assertEqual(summary["status"], "failed" if failure else "completed")
                    self.assertEqual(summary["error_count"], expected if failure else 0)
                    self.assertEqual(summary["empty_responses"], 0 if failure else expected)
                    self.assertEqual(summary["snapshots_saved"], 0)
                    with SessionLocal() as db:
                        run = db.get(CollectionRun, summary["run_id"])
                        self.assertEqual(run.requests_made, expected)
                        self.assertEqual(run.status, summary["status"])
                        self.assertEqual(db.query(PriceSnapshot).count(), 0)

    def test_collection_without_credentials_or_budget_makes_no_http_requests(self):
        cases = (
            ("single", "", "", 80, 8, "skipped_no_token"),
            ("hybrid", "", "", 80, 8, "skipped_no_token"),
            ("single", "offline-tp", "", 0, 8, "skipped_budget"),
            ("hybrid", "offline-tp", "offline-serp", 0, 8, "skipped_budget"),
            ("serpapi", "", "offline-serp", 80, 0, "skipped_budget"),
            ("hybrid", "", "offline-serp", 80, 0, "skipped_budget"),
        )
        for mode, tp, serp, budget, serp_budget, expected in cases:
            with self.subTest(mode=mode, expected=expected):
                with TestClient(app) as client, patch.object(
                    settings, "TRAVELPAYOUTS_TOKEN", tp
                ), patch.object(settings, "SERPAPI_KEY", serp), patch.object(
                    settings, "MAX_REQUESTS_PER_RUN", budget
                ), patch.object(settings, "SERPAPI_MAX_REQUESTS_PER_RUN", serp_budget), patch(
                    "app.services.collector.httpx.Client"
                ) as factory:
                    response = client.post("/api/v1/collect", params={"mode": mode},
                                           headers={"X-Collect-Token": "test-operator-secret"})
                    factory.return_value.__enter__.return_value.get.assert_not_called()
                self.assertEqual(response.status_code, 200)
                summary = response.json()
                self.assertEqual(summary["status"], expected)
                self.assertEqual(summary["requests_made"], 0)
                self.assertEqual(summary["empty_responses"], 0)
                self.assertEqual(summary["snapshots_saved"], 0)

    def test_alert_validation_and_response_never_echo_credentials(self):
        marker = "offline-device-secret"
        with SessionLocal() as db:
            active, inactive = db.query(Route).order_by(Route.id).limit(2).all()
            active_id, inactive_id = active.id, inactive.id
            inactive.is_active = False
            db.commit()
        today = date.today()
        valid = {"device_token": marker, "route_id": active_id,
                 "departure_date": (today + timedelta(days=7)).isoformat(), "threshold_kzt": "25000.01"}
        cases = [
            (404, {"route_id": inactive_id}), (404, {"route_id": 999999}),
            (422, {"route_id": 0}), (422, {"route_id": True}),
            (422, {"route_id": 2147483648}), (422, {"route_id": "1"}),
            (422, {"departure_date": (today - timedelta(days=1)).isoformat()}),
            (422, {"departure_date": "2026-02-30"}), (422, {"departure_date": None}),
            (422, {"departure_date": 1893456000}),
            (422, {"departure_date": "2030-01-01T00:00:00"}),
            (422, {"device_token": " "}), (422, {"device_token": marker + " x"}),
            (422, {"device_token": marker + "\x00"}), (422, {"device_token": marker * 20}),
            (422, {"threshold_kzt": 0}), (422, {"threshold_kzt": True}),
            (422, {"threshold_kzt": "NaN"}), (422, {"threshold_kzt": "Infinity"}),
            (422, {"threshold_kzt": "1.001"}), (422, {"threshold_kzt": "10000000000"}),
        ]
        with TestClient(app) as client:
            for expected, changes in cases:
                with self.subTest(changes=changes):
                    response = client.post("/api/v1/alerts", json={**valid, **changes})
                    self.assertEqual(response.status_code, expected)
                    self.assertNotIn(marker, response.text)
                    if expected == 422:
                        self.assertTrue(all("input" not in e and "ctx" not in e for e in response.json()["detail"]))
            for body in (json.dumps([valid]), '{"device_token":"' + marker + '"'):
                response = client.post("/api/v1/alerts", content=body, headers={"Content-Type": "application/json"})
                self.assertEqual(response.status_code, 422)
                self.assertNotIn(marker, response.text)
            with SessionLocal() as db:
                self.assertEqual(db.query(PriceAlert).count(), 0)
            response = client.post("/api/v1/alerts", json=valid)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn(marker, response.text)
            self.assertEqual(response.json()["threshold_kzt"], 25000.01)
            self.assertIsNone(response.json()["last_notified_at"])
        with SessionLocal() as db:
            self.assertEqual(db.query(PriceAlert).one().threshold_kzt, Decimal("25000.01"))

    def test_failed_alert_and_collection_transactions_preserve_history(self):
        target = date.today() + timedelta(days=7)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        with SessionLocal() as db:
            rid = db.query(Route).order_by(Route.id).first().id
            db.query(Route).filter(Route.id != rid).update({Route.is_active: False})
            db.add(PriceSnapshot(route_id=rid, departure_date=target, price_kzt=25000,
                                 source_found_at=now, collected_at=now, is_fresh=True, days_before_departure=7))
            db.add(PriceAlert(route_id=rid, departure_date=target, device_token="offline-old-token", threshold_kzt=30000))
            db.commit()
        quote = {"price": "10000.25", "provider": "travelpayouts", "found_at": now.isoformat() + "Z"}
        injected = []

        def fail_commit(session):
            session.flush()
            injected.append((session.query(PriceSnapshot).count(), session.query(PriceAlert).count()))
            session.execute(update(PriceAlert).values(threshold_kzt=0))

        with TestClient(app) as client:
            event.listen(Session, "before_commit", fail_commit)
            try:
                response = client.post("/api/v1/alerts", json={"device_token": "offline-new-token",
                    "route_id": rid, "departure_date": target.isoformat(), "threshold_kzt": 35000})
                self.assertEqual(response.status_code, 500)
                self.assertEqual(response.json(), {"detail": "Failed to persist price alert"})
                self.assertEqual(injected[-1], (1, 2))
                with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline-tp"), patch.object(
                    settings, "MAX_REQUESTS_PER_RUN", 1
                ), patch("app.services.collector.fetch_route_price_from_api", return_value=quote), patch(
                    "app.services.collector.fetch_travelpayouts_month_quotes",
                    return_value={"status": "ok", "quotes": [dict(quote, departure_date=target)]}
                ):
                    for mode in ("single", "travelpayouts"):
                        response = client.post("/api/v1/collect", params={"mode": mode},
                                               headers={"X-Collect-Token": "test-operator-secret"})
                        self.assertEqual(response.status_code, 500)
                        self.assertEqual(response.json(), {"detail": "Collection failed"})
                        self.assertEqual(injected[-1], (2, 1))
                        history = client.get(f"/api/v1/routes/{rid}/history", params={
                            "departure_date": target.isoformat(), "only_fresh": False})
                        self.assertEqual(history.status_code, 200)
                        self.assertEqual([r["price_kzt"] for r in history.json()], [25000])
            finally:
                event.remove(Session, "before_commit", fail_commit)
            self.assertEqual(len(injected), 3)
        with SessionLocal() as db:
            self.assertEqual(db.query(CollectionRun).count(), 0)
            self.assertEqual(db.query(PriceSnapshot).count(), 1)
            alert = db.query(PriceAlert).one()
            self.assertEqual(alert.threshold_kzt, Decimal("30000"))
            self.assertIsNone(alert.last_notified_at)
            self.assertIsNone(alert.last_notified_price_kzt)

    def test_history_and_analytics_require_departure_date(self):
        target = date.today() + timedelta(days=7)
        other_date = target + timedelta(days=1)
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        with TestClient(app) as client:
            routes = client.get("/api/v1/routes").json()
            rid, other_rid = routes[0]["id"], routes[1]["id"]
            with SessionLocal() as db:
                for route_id, dep, price in (
                    (rid, target, 24000),
                    (rid, other_date, 31000),
                    (other_rid, target, 42000),
                ):
                    db.add(PriceSnapshot(
                        route_id=route_id, departure_date=dep, price_kzt=price,
                        source_found_at=now, collected_at=now, is_fresh=True,
                        days_before_departure=(dep - date.today()).days,
                    ))
                db.commit()
            for endpoint in ("history", "analytics"):
                path = f"/api/v1/routes/{rid}/{endpoint}"
                for params in ({}, {"departure_date": "2026-02-30"}, {"departure_date": ""}):
                    with self.subTest(endpoint=endpoint, params=params):
                        self.assertEqual(client.get(path, params=params).status_code, 422)
            for fresh in ("true", "false"):
                response = client.get(f"/api/v1/routes/{rid}/history", params={
                    "departure_date": target.isoformat(), "only_fresh": fresh,
                })
                self.assertEqual(response.status_code, 200)
                self.assertEqual(len(response.json()), 1)
                self.assertEqual(response.json()[0]["price_kzt"], 24000)
                self.assertEqual(response.json()[0]["route_id"], rid)
                self.assertEqual(response.json()[0]["departure_date"], target.isoformat())
            response = client.get(f"/api/v1/routes/{rid}/analytics", params={
                "departure_date": target.isoformat(),
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["total_observations"], 1)
            self.assertEqual(response.json()["current_min_price_kzt"], 24000)
            self.assertEqual(response.json()["price_assessment"], "INSUFFICIENT_DATA")
            empty = client.get(f"/api/v1/routes/{rid}/history", params={
                "departure_date": (other_date + timedelta(days=1)).isoformat(),
            })
            self.assertEqual(empty.status_code, 200)
            self.assertEqual(empty.json(), [])

    def test_collect_auth_and_history_date_isolation_and_alerts(self):
        target1 = date.today() + timedelta(days=7)
        target2 = date.today() + timedelta(days=10)
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        with TestClient(app) as client:
            routes = client.get("/api/v1/routes").json()
            self.assertEqual(len(routes), 12)
            rid = routes[0]["id"]

            self.assertEqual(client.post("/api/v1/collect", params={"days_ahead": 99}).status_code, 422)
            self.assertEqual(client.post("/api/v1/collect", params={"days_ahead": 7}).status_code, 401)
            self.assertEqual(
                client.post(
                    "/api/v1/collect",
                    params={"days_ahead": 7},
                    headers={"X-Collect-Token": "wrong-token"},
                ).status_code,
                401,
            )

            with patch.object(settings, "COLLECT_API_KEY", "test-operator-secret"):
                ok_resp = client.post(
                    "/api/v1/collect",
                    params={"days_ahead": 7},
                    headers={"X-Collect-Token": "test-operator-secret"},
                )
            self.assertEqual(ok_resp.status_code, 200)
            self.assertEqual(ok_resp.json()["snapshots_saved"], 0)

            runs_resp = client.get("/api/v1/collection-runs")
            self.assertEqual(runs_resp.status_code, 200)
            self.assertGreaterEqual(len(runs_resp.json()), 1)

            with SessionLocal() as db:
                db.add(
                    PriceSnapshot(
                        route_id=rid,
                        departure_date=target1,
                        price_kzt=24000,
                        airline_code="KC",
                        flight_number="851",
                        source_found_at=now,
                        collected_at=now,
                        is_fresh=True,
                        days_before_departure=7,
                    )
                )
                db.add(
                    PriceSnapshot(
                        route_id=rid,
                        departure_date=target2,
                        price_kzt=31000,
                        airline_code="DV",
                        flight_number="703",
                        source_found_at=now,
                        collected_at=now,
                        is_fresh=True,
                        days_before_departure=10,
                    )
                )
                db.commit()

            hist1 = client.get(
                f"/api/v1/routes/{rid}/history",
                params={"departure_date": target1.isoformat()},
            ).json()
            self.assertEqual(len(hist1), 1)
            self.assertEqual(hist1[0]["departure_date"], target1.isoformat())
            self.assertEqual(hist1[0]["flight_number"], "851")

            self.assertEqual(
                client.post(
                    "/api/v1/alerts",
                    json={
                        "device_token": "   ",
                        "route_id": rid,
                        "departure_date": target1.isoformat(),
                        "threshold_kzt": 25000,
                    },
                ).status_code,
                422,
            )
            self.assertEqual(
                client.post(
                    "/api/v1/alerts",
                    json={
                        "device_token": "fcm-token-ok",
                        "route_id": 999999,
                        "departure_date": target1.isoformat(),
                        "threshold_kzt": 25000,
                    },
                ).status_code,
                404,
            )


class CliTests(unittest.TestCase):
    def setUp(self):
        _reset_database()

    def test_cli_failures_and_http_logging_do_not_expose_secrets(self):
        marker = "offline-secret-in-exception"
        with patch("app.cli.cmd_collect", side_effect=RuntimeError(marker)), patch(
            "app.cli.cmd_status", side_effect=RuntimeError(marker)
        ), contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(["collect"]), 1)
            self.assertEqual(cli.main(["status"]), 1)
            cli.cmd_daemon(max_runs=1)
        self.assertNotIn(marker, error.getvalue())
        self.assertEqual(len(error.getvalue().splitlines()), 3)
        self.assertTrue(engine.hide_parameters)
        self.assertGreaterEqual(logging.getLogger("httpx").getEffectiveLevel(), logging.WARNING)
        self.assertGreaterEqual(logging.getLogger("httpcore").getEffectiveLevel(), logging.WARNING)

    def test_cli_plan_collect_and_status(self):
        summary_file = _TEST_TMPDIR / "cli_summary.md"
        plan_buf = io.StringIO()
        with contextlib.redirect_stdout(plan_buf):
            self.assertEqual(cli.main(["plan"]), 0)
        plan_json = json.loads(plan_buf.getvalue())
        self.assertGreaterEqual(len(plan_json["fixed_cohort_dates"]), 8)

        collect_buf = io.StringIO()
        with contextlib.redirect_stdout(collect_buf):
            self.assertEqual(
                cli.main(["collect", "--mode", "hybrid", "--summary-markdown", str(summary_file)]),
                0,
            )
        collect_json = json.loads(collect_buf.getvalue())
        self.assertEqual(collect_json["status"], "skipped_no_token")
        self.assertTrue(summary_file.exists())
        self.assertIn("skipped_no_token", summary_file.read_text(encoding="utf-8"))

        status_buf = io.StringIO()
        with contextlib.redirect_stdout(status_buf):
            self.assertEqual(cli.main(["status"]), 0)
        status_json = json.loads(status_buf.getvalue())
        self.assertEqual(status_json["routes_count"], 12)
        self.assertEqual(len(status_json["recent_runs"]), 1)


class PostMergeIntegrityTests(unittest.TestCase):
    def setUp(self):
        _reset_database()
        self.today = date.today()
        self.target = self.today + timedelta(days=7)
        self.now = datetime.now(timezone.utc).replace(microsecond=0)

    def response(self, payload):
        return httpx.Response(200, json=payload, request=httpx.Request("GET", "https://example.invalid"))

    def tp_item(self, target, **fields):
        return {"origin": "ALA", "destination": "NQZ", "departure_at": f"{target}T00:15:00+05:00",
                "price": 25000, "transfers": 0, **fields}

    def serp_payload(self, target, metadata=None):
        return {"search_metadata": {"status": "Success", **(metadata or {})}, "best_flights": [
            {"price": 25000, "flights": [{"departure_airport": {"id": "ALA", "time": f"{target} 07:30"},
                "arrival_airport": {"id": "NQZ"}, "flight_number": "KC 123"}]}]}

    def test_single_provider_checks_local_calendar_date_before_utc_conversion(self):
        with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch("httpx.Client.get") as get:
            for value in (self.target + timedelta(days=1), "bad-date", None):
                with self.subTest(value=value):
                    item = self.tp_item(self.target, departure_at=value.isoformat() if isinstance(value, date) else value)
                    get.return_value = self.response({"data": [item]})
                    result = fetch_route_price_from_api("ALA", "NQZ", self.target)
                    self.assertEqual(result["status"], "invalid_payload")
                    self.assertNotIn("price", result)
            get.return_value = self.response({"data": [self.tp_item(self.target)]})
            result = fetch_route_price_from_api("ALA", "NQZ", self.target)
            self.assertEqual(result["status"], "ok")
            normalized = normalize_and_validate_quote(result, self.target)
            self.assertEqual(normalized["departure_date"], self.target)
            self.assertEqual(normalized["flight_departure_at"].date(), self.target - timedelta(days=1))

    def test_month_checks_date_and_filters_invalid_cheapest_before_selection(self):
        today = date(2026, 12, 1)
        target = date(2026, 12, 7)
        client = MagicMock()
        invalid = [self.tp_item(date(2027, 1, 7)), self.tp_item(target, departure_at="2026-12-07broken"),
                   self.tp_item(target, price=1000, transfers={"invalid": 1}),
                   self.tp_item(target, price=2000, transfers=True)]
        with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"):
            client.get.return_value = self.response({"data": invalid + [self.tp_item(target)]})
            result = fetch_travelpayouts_month_quotes("ALA", "NQZ", "2026-12", today, client)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["invalid_quotes"], 4)
            self.assertEqual(len(result["quotes"]), 1)
            self.assertEqual(result["quotes"][0]["price"], Decimal("25000.00"))
            client.get.return_value = self.response({"data": invalid})
            result = fetch_travelpayouts_month_quotes("ALA", "NQZ", "2026-12", today, client)
            self.assertEqual(result["status"], "invalid_payload")
            self.assertEqual(result["invalid_quotes"], 4)

    def test_transfers_require_bounded_nonnegative_integer(self):
        for value in (True, False, None, [], {}, {"bad": 1}, 1.5, 1.0, "1", -1, 2147483648):
            with self.subTest(value=value), self.assertRaises(ValueError):
                normalize_and_validate_quote({"price": 25000, "transfers": value}, self.target)
        for value in (0, 1, 2):
            self.assertEqual(normalize_and_validate_quote({"price": 25000, "transfers": value}, self.target)["transfers"], value)

    def test_batch_persists_valid_quote_despite_malformed_transfers(self):
        with SessionLocal() as db:
            rid = db.query(Route).filter_by(origin_iata="ALA", destination_iata="NQZ").one().id
            db.query(Route).filter(Route.id != rid).update({Route.is_active: False})
            db.commit()
            payload = {"data": [self.tp_item(self.target, price=1000, transfers={"bad": 1}), self.tp_item(self.target)]}
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(settings, "MAX_REQUESTS_PER_RUN", 1), patch(
                "app.services.collector.build_month_keys", return_value=[self.target.strftime("%Y-%m")]
            ), patch("httpx.Client.get", return_value=self.response(payload)):
                result = run_automated_collection(db, mode="travelpayouts")
            self.assertEqual(result["status"], "partial")
            self.assertEqual(result["error_count"], 1)
            self.assertEqual(result["snapshots_saved"], 1)
            self.assertEqual(db.query(PriceSnapshot).one().price_kzt, Decimal("25000.00"))

    def test_serpapi_rejects_wrong_date_and_malformed_context_before_selection(self):
        payload = self.serp_payload(self.target)
        wrong = self.serp_payload(self.target + timedelta(days=1))["best_flights"][0]
        wrong["price"] = 1000
        missing = copy.deepcopy(payload["best_flights"][0])
        del missing["flights"][0]["departure_airport"]["time"]
        bad = {"price": 500, "flights": [None]}
        payload["best_flights"] += [wrong, missing, bad]
        client = MagicMock()
        client.get.return_value = self.response(payload)
        result = fetch_serpapi_google_flights_quotes("ALA", "NQZ", self.target, "offline", client=client)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["invalid_quotes"], 3)
        self.assertEqual(result["cheapest"]["price"], Decimal("25000.00"))
        payload["best_flights"] = [wrong, missing, bad]
        client.get.return_value = self.response(payload)
        result = fetch_serpapi_google_flights_quotes("ALA", "NQZ", self.target, "offline", client=client)
        self.assertEqual(result["status"], "invalid_payload")
        self.assertNotIn("cheapest", result)

    def test_serpapi_search_time_is_stable_across_replayed_response(self):
        timestamp = self.now.strftime("%Y-%m-%d %H:%M:%S UTC")
        payload = self.serp_payload(self.target, {"created_at": timestamp})
        with SessionLocal() as db:
            rid = db.query(Route).filter_by(origin_iata="ALA", destination_iata="NQZ").one().id
            db.query(Route).filter(Route.id != rid).update({Route.is_active: False})
            db.commit()
            with patch.object(settings, "SERPAPI_KEY", "offline"), patch.object(settings, "MAX_REQUESTS_PER_RUN", 1), patch(
                "app.services.collector.build_fixed_cohort_dates", return_value=[self.target]
            ), patch("httpx.Client.get", return_value=self.response(payload)) as get:
                with patch("app.services.collector.utcnow_naive", return_value=self.now.replace(tzinfo=None) + timedelta(minutes=1)):
                    first = run_automated_collection(db, mode="serpapi")
                with patch("app.services.collector.utcnow_naive", return_value=self.now.replace(tzinfo=None) + timedelta(minutes=2)):
                    second = run_automated_collection(db, mode="serpapi", force_serpapi=True)
                self.assertEqual(get.call_count, 2)
                self.assertNotIn("no_cache", get.call_args.kwargs["params"])
            self.assertEqual((first["snapshots_saved"], second["duplicates_skipped"]), (1, 1))
            row = db.query(PriceSnapshot).one()
            self.assertEqual(row.source_found_at, self.now.replace(tzinfo=None))
            self.assertEqual(row.seen_count, 2)
            self.assertTrue(row.is_cached)

    def test_serpapi_unknown_or_invalid_search_time_does_not_invent_freshness(self):
        client = MagicMock()
        for timestamp in (None, "broken", "2026-12-01T08:30:00"):
            with self.subTest(timestamp=timestamp):
                client.get.return_value = self.response(self.serp_payload(self.target, {"created_at": timestamp}))
                result = fetch_serpapi_google_flights_quotes("ALA", "NQZ", self.target, "offline", client=client)
                quote = normalize_and_validate_quote(result["cheapest"], self.target)
                self.assertIsNone(quote["source_found_at"])
                self.assertFalse(quote["is_fresh"])
                self.assertTrue(quote["is_cached"])
        future = self.now + timedelta(days=1)
        client.get.return_value = self.response(self.serp_payload(self.target, {"created_at": future.isoformat()}))
        result = fetch_serpapi_google_flights_quotes("ALA", "NQZ", self.target, "offline", client=client)
        self.assertFalse(normalize_and_validate_quote(result["cheapest"], self.target)["is_fresh"])

    def test_serpapi_unknown_time_replay_uses_existing_cache_episode(self):
        client = MagicMock()
        client.get.return_value = self.response(self.serp_payload(self.target))
        raw = fetch_serpapi_google_flights_quotes("ALA", "NQZ", self.target, "offline", client=client)["cheapest"]
        with SessionLocal() as db:
            rid = db.query(Route).order_by(Route.id).first().id
            now = self.now.replace(tzinfo=None)
            with patch("app.services.collector.utcnow_naive", return_value=now):
                first = _persist_quote_and_check_alerts(db, rid, raw, self.target)
                db.commit()
            with patch("app.services.collector.utcnow_naive", return_value=now + timedelta(minutes=10)):
                second = _persist_quote_and_check_alerts(db, rid, raw, self.target)
                db.commit()
            self.assertTrue(first[0])
            self.assertTrue(second[1])
            row = db.query(PriceSnapshot).one()
            self.assertEqual(row.seen_count, 2)
            self.assertIsNone(row.source_found_at)
            self.assertFalse(row.is_fresh)

    def test_single_wrong_date_does_not_write_snapshot(self):
        with SessionLocal() as db:
            rid = db.query(Route).order_by(Route.id).first().id
            db.query(Route).filter(Route.id != rid).update({Route.is_active: False})
            db.commit()
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(settings, "MAX_REQUESTS_PER_RUN", 1), patch(
                "httpx.Client.get", return_value=self.response({"data": [self.tp_item(self.target + timedelta(days=1))]})
            ):
                result = collect_prices_for_active_routes(db, days_ahead=7)
            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["error_count"], 1)
            self.assertEqual(db.query(PriceSnapshot).count(), 0)

    def test_analytics_falls_back_to_prior_median_for_impossible_estimate(self):
        from app.services.analytics import _calculate_linear_prediction
        self.assertEqual(_calculate_linear_prediction([20, 19], [50000, 20000], 18), 35000)
        self.assertEqual(_calculate_linear_prediction([20, 19], [1, 10000000], 18), 5000000.5)
        self.assertEqual(_calculate_linear_prediction([20, 19], [50000, 40000], 18), 30000)
        with SessionLocal() as db:
            rid = db.query(Route).order_by(Route.id).first().id
            for days, price, minutes in ((20, 50000, 30), (19, 20000, 20), (18, 15000, 10)):
                instant = self.now.replace(tzinfo=None) - timedelta(minutes=minutes)
                db.add(PriceSnapshot(route_id=rid, departure_date=self.target, price_kzt=price,
                    collected_at=instant, last_seen_at=instant, source_found_at=instant, is_fresh=True,
                    days_before_departure=days))
            db.commit()
        with TestClient(app) as client:
            result = client.get(f"/api/v1/routes/{rid}/analytics", params={"departure_date": self.target.isoformat()})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["expected_price_linear_kzt"], 35000)

    def test_cli_failed_collection_returns_nonzero_and_preserves_summary(self):
        summary_path = _TEST_TMPDIR / "failed_collection_summary.md"
        with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(settings, "MAX_REQUESTS_PER_RUN", 1), patch(
            "httpx.Client.get", return_value=httpx.Response(503, request=httpx.Request("GET", "https://example.invalid"))
        ), contextlib.redirect_stdout(io.StringIO()) as out:
            status = cli.main(["collect", "--mode", "travelpayouts", "--summary-markdown", str(summary_path)])
        self.assertEqual(status, 1)
        self.assertEqual(json.loads(out.getvalue())["status"], "failed")
        self.assertIn("`failed`", summary_path.read_text(encoding="utf-8"))
        with SessionLocal() as db:
            self.assertEqual(db.query(CollectionRun).one().status, "failed")
            self.assertEqual(db.query(PriceSnapshot).count(), 0)

    def test_cli_partial_completed_and_intentional_skips_retain_zero_exit(self):
        for status in ("partial", "completed", "skipped_no_token", "skipped_budget", "skipped_no_routes"):
            with self.subTest(status=status), patch.object(cli, "cmd_collect", return_value={"status": status}), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(["collect"]), 0)


class CollectorPerformanceTests(unittest.TestCase):
    def setUp(self):
        _reset_database()
        self.now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
        self.target = self.now.date() + timedelta(days=7)

    @contextlib.contextmanager
    def snapshot_queries(self):
        statements = []

        def capture(conn, cursor, statement, parameters, context, executemany):
            sql = statement.lower().strip()
            if sql.startswith("select") and ("from price_snapshots" in sql or "from price_alerts" in sql):
                statements.append(sql)

        event.listen(engine, "before_cursor_execute", capture)
        try:
            yield statements
        finally:
            event.remove(engine, "before_cursor_execute", capture)

    def test_skipped_runs_do_not_load_snapshots_or_alerts(self):
        for mode, tp, serp, budget, serp_budget, status in (
            ("hybrid", "", "", 80, 8, "skipped_no_token"),
            ("travelpayouts", "", "offline", 80, 8, "skipped_no_token"),
            ("travelpayouts", "offline", "", 0, 8, "skipped_budget"),
            ("serpapi", "", "offline", 80, 0, "skipped_budget"),
        ):
            with self.subTest(mode=mode, status=status), SessionLocal() as db, patch.object(
                settings, "TRAVELPAYOUTS_TOKEN", tp
            ), patch.object(settings, "SERPAPI_KEY", serp), patch.object(
                settings, "MAX_REQUESTS_PER_RUN", budget
            ), patch.object(settings, "SERPAPI_MAX_REQUESTS_PER_RUN", serp_budget), patch(
                "app.services.collector._serpapi_attempted_today", return_value=False
            ), patch("app.services.collector.httpx.Client.get") as get, self.snapshot_queries() as queries:
                result = run_automated_collection(db, mode=mode)
                self.assertEqual(result["status"], status)
                self.assertEqual(result["requests_made"], 0)
                self.assertEqual(queries, [])
                get.assert_not_called()
                self.assertEqual(db.get(CollectionRun, result["run_id"]).status, status)

    def test_no_active_routes_does_not_load_history(self):
        with SessionLocal() as db:
            db.query(Route).update({Route.is_active: False})
            db.commit()
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(
                settings, "SERPAPI_KEY", ""
            ), self.snapshot_queries() as queries:
                result = run_automated_collection(db, mode="travelpayouts")
            self.assertEqual(result["status"], "skipped_no_routes")
            self.assertEqual(queries, [])

    def test_empty_and_failed_responses_do_not_load_history(self):
        for response, expected in (({"status": "no_offer"}, "completed"),
                                   ({"status": "provider_error"}, "failed")):
            with self.subTest(response=response), SessionLocal() as db, patch.object(
                settings, "TRAVELPAYOUTS_TOKEN", "offline"
            ), patch.object(settings, "MAX_REQUESTS_PER_RUN", 1), patch(
                "app.services.collector.fetch_travelpayouts_month_quotes", return_value=response
            ), self.snapshot_queries() as queries:
                result = run_automated_collection(db, mode="travelpayouts")
                self.assertEqual(result["status"], expected)
                self.assertEqual(result["requests_made"], 1)
                self.assertEqual(queries, [])

    def test_scoped_preload_keeps_legacy_replay_and_excludes_unrelated_history(self):
        from app.services import collector
        raw = {"price": "25000.01", "provider": "travelpayouts", "is_cached": True,
               "found_at": (self.now - timedelta(minutes=5)).isoformat() + "Z"}
        with SessionLocal() as db:
            routes = db.query(Route).order_by(Route.id).all()
            rid, other = routes[0].id, routes[1].id
            for route_id, day, key in ((rid, self.target, "legacy-target"),
                                       (other, self.target, "other-route"),
                                       (rid, self.target + timedelta(days=1), "other-date")):
                row = normalize_and_validate_quote(raw, day)
                row["collected_at"] = self.now - timedelta(days=60)
                row["last_seen_at"] = row["collected_at"]
                db.add(PriceSnapshot(route_id=route_id, observation_key=key, **row))
            db.commit()
            response = {"status": "ok", "quotes": [dict(raw, departure_date=self.target)]}
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(
                settings, "MAX_REQUESTS_PER_RUN", 1
            ), patch("app.services.collector.fetch_travelpayouts_month_quotes", return_value=response), patch.object(
                collector, "_snapshot_observation_key", wraps=collector._snapshot_observation_key
            ) as hash_row, self.snapshot_queries() as queries:
                result = run_automated_collection(db, mode="travelpayouts")
            self.assertEqual((result["snapshots_saved"], result["duplicates_skipped"]), (0, 1))
            self.assertEqual(hash_row.call_count, 1)
            self.assertEqual(len(queries), 2)
            self.assertTrue(all("route_id =" in q and "departure_date in" in q for q in queries))
            rows = {r.observation_key: r.seen_count for r in db.query(PriceSnapshot).all()}
            self.assertEqual(rows, {"legacy-target": 2, "other-route": 1, "other-date": 1})

    def test_shared_slot_across_tiers_is_loaded_once_and_pending_quotes_preserved(self):
        raw = {"price": 25000, "provider": "travelpayouts", "is_cached": True}
        serp = dict(raw, provider="serpapi_google_flights")
        with SessionLocal() as db:
            rid = db.query(Route).order_by(Route.id).first().id
            db.query(Route).filter(Route.id != rid).update({Route.is_active: False})
            db.commit()
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(
                settings, "SERPAPI_KEY", "offline"
            ), patch.object(settings, "MAX_REQUESTS_PER_RUN", 2), patch.object(
                settings, "SERPAPI_MAX_REQUESTS_PER_RUN", 1
            ), patch("app.services.collector.build_month_keys", return_value=[self.target.strftime("%Y-%m")]), patch(
                "app.services.collector.build_fixed_cohort_dates", return_value=[self.target]
            ), patch("app.services.collector.fetch_travelpayouts_month_quotes", return_value={
                "status": "ok", "quotes": [dict(raw, departure_date=self.target)] * 2
            }), patch("app.services.collector.fetch_serpapi_google_flights_quotes", return_value={
                "status": "ok", "cheapest": serp
            }), self.snapshot_queries() as queries:
                result = run_automated_collection(db, mode="hybrid", force_serpapi=True)
            self.assertEqual((result["requests_made"], result["snapshots_saved"], result["duplicates_skipped"]), (2, 2, 1))
            self.assertEqual(len(queries), 2)
            rows = {r.provider: r.seen_count for r in db.query(PriceSnapshot).all()}
            self.assertEqual(rows, {"travelpayouts": 2, "serpapi_google_flights": 1})

    def test_scoped_preload_preserves_demo_collision_rejection(self):
        raw = {"price": 25000, "provider": "travelpayouts", "found_at": self.now.isoformat() + "Z"}
        with SessionLocal() as db:
            rid = db.query(Route).order_by(Route.id).first().id
            normalized = normalize_and_validate_quote(raw, self.target)
            key = _compute_observation_key(rid, normalized)
            normalized["is_demo"] = True
            db.add(PriceSnapshot(route_id=rid, observation_key=key, **normalized))
            db.commit()
            with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline"), patch.object(
                settings, "MAX_REQUESTS_PER_RUN", 1
            ), patch("app.services.collector.fetch_travelpayouts_month_quotes", return_value={
                "status": "ok", "quotes": [dict(raw, departure_date=self.target)]
            }):
                result = run_automated_collection(db, mode="travelpayouts")
            self.assertEqual((result["status"], result["error_count"], result["snapshots_saved"]), ("failed", 1, 0))
            self.assertEqual(db.query(PriceSnapshot).one().seen_count, 1)


if __name__ == "__main__":
    unittest.main()
