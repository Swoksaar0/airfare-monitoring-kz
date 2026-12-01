from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
import os
import re
from threading import Event
import time
from unittest.mock import patch

from sqlalchemy import text

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import PriceSnapshot, Route, utcnow_naive
from app.services.collector import (
    collect_prices_for_active_routes,
    normalize_and_validate_quote,
    run_automated_collection,
    seed_initial_routes,
)


def check_database():
    expected = os.environ.get("ISSUE21_TEST_DATABASE", "")
    if not re.fullmatch(r"airfare_issue21_test_[0-9]+", expected):
        raise RuntimeError("A dedicated Issue 21 test database is required")
    if engine.dialect.name != "postgresql" or engine.url.host != "127.0.0.1":
        raise RuntimeError("Only local PostgreSQL is allowed")
    with engine.connect() as conn:
        actual = conn.execute(text("SELECT current_database()")).scalar_one()
        if actual != expected:
            raise RuntimeError("Unexpected database")
        if conn.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'")).scalar_one():
            raise RuntimeError("Test database must be empty")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_initial_routes(db)
    print("PASS: dedicated empty PostgreSQL database", flush=True)


def check_overlap(target, raw, legacy=False):
    with SessionLocal() as db:
        route = db.query(Route).filter_by(origin_iata="ALA", destination_iata="NQZ").one()
        route_id = route.id
        if legacy:
            normalized = normalize_and_validate_quote(raw, target)
            normalized["collected_at"] -= timedelta(days=3)
            normalized["last_seen_at"] = normalized["collected_at"]
            db.add(PriceSnapshot(route_id=route_id, observation_key="legacy-issue21", **normalized))
            db.commit()

    entered = Event()
    release = Event()
    second_started = Event()
    second_pid = []

    def single_fetch(origin, destination, departure):
        if (origin, destination, departure) == ("ALA", "NQZ", target):
            entered.set()
            if not release.wait(20):
                raise RuntimeError("Test synchronization timed out")
            return dict(raw)
        return {"status": "no_offer"}

    def batch_fetch(origin, destination, month, **kwargs):
        if (origin, destination, month) == ("ALA", "NQZ", target.strftime("%Y-%m")):
            return {"status": "ok", "quotes": [dict(raw, departure_date=target)]}
        return {"status": "no_offer", "quotes": []}

    def single():
        with SessionLocal() as db:
            return collect_prices_for_active_routes(db, days_ahead=(target - date.today()).days)

    def batch():
        with SessionLocal() as db:
            second_pid.append(db.execute(text("SELECT pg_backend_pid()")).scalar_one())
            second_started.set()
            return run_automated_collection(db, mode="travelpayouts")

    with patch.object(settings, "TRAVELPAYOUTS_TOKEN", "offline-test"), \
         patch.object(settings, "SERPAPI_KEY", ""), \
         patch.object(settings, "MAX_REQUESTS_PER_RUN", 100), \
         patch("app.services.collector.fetch_route_price_from_api", side_effect=single_fetch), \
         patch("app.services.collector.fetch_travelpayouts_month_quotes", side_effect=batch_fetch), \
         ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(single)
        try:
            assert entered.wait(10), "Single collector did not reach provider"
            second = workers.submit(batch)
            assert second_started.wait(10), "Batch collector did not start"
            deadline = time.monotonic() + 8
            blocked = False
            while time.monotonic() < deadline:
                with engine.connect() as conn:
                    blocked = bool(conn.execute(text(
                        "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE pid = :pid "
                        "AND locktype = 'advisory' AND NOT granted)"
                    ), {"pid": second_pid[0]}).scalar_one())
                if blocked or second.done():
                    break
                time.sleep(0.05)
            assert blocked, "Concurrent collector did not wait on the transaction lock"
        finally:
            release.set()
        results = [first.result(timeout=30), second.result(timeout=30)]

    assert all(r["status"] == "completed" and r["error_count"] == 0 for r in results), results
    assert sum(r["snapshots_saved"] for r in results) == (0 if legacy else 1), results
    assert sum(r["duplicates_skipped"] for r in results) == (2 if legacy else 1), results
    with SessionLocal() as db:
        rows = db.query(PriceSnapshot).filter_by(route_id=route_id, departure_date=target).all()
        assert len(rows) == 1, len(rows)
        row = rows[0]
        assert row.price_kzt == Decimal(str(raw["price"]))
        assert row.seen_count == (3 if legacy else 2), row.seen_count
        if legacy:
            assert row.observation_key == "legacy-issue21"
    label = "legacy cache replay" if legacy else "new source observation"
    print(f"PASS: {label}: serialized collectors, one row, exact seen_count", flush=True)


if __name__ == "__main__":
    check_database()
    base = date.today()
    source = (utcnow_naive() - timedelta(minutes=5)).isoformat() + "Z"
    check_overlap(base + timedelta(days=7), {
        "price": "25000.01", "provider": "travelpayouts", "found_at": source, "is_cached": True,
    })
    check_overlap(base + timedelta(days=8), {
        "price": "27000.99", "provider": "travelpayouts", "is_cached": True,
    }, legacy=True)
    print("ALL ISSUE 21 POSTGRESQL CHECKS PASSED", flush=True)
