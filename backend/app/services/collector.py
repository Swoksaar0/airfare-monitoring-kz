from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from typing import Optional
import httpx
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.models import CollectionRun, PriceAlert, PriceSnapshot, Route, utcnow_naive
from app.money import validate_quote_price
from app.services.providers.responses import (
    departure_calendar_date, provider_failure, travelpayouts_data, validate_transfers,
)
from app.services.providers.serpapi_flights import fetch_serpapi_google_flights_quotes
from app.services.schedule_plan import (
    ANCHOR_ROUTE_PAIRS,
    build_fixed_cohort_dates,
    build_month_keys,
)

TRAVELPAYOUTS_PRICES_URL = "https://api.travelpayouts.com/aviasales/v3/prices_for_dates"

DEFAULT_KZ_ROUTES = [
    ("ALA", "Алматы", "NQZ", "Астана"),
    ("NQZ", "Астана", "ALA", "Алматы"),
    ("ALA", "Алматы", "CIT", "Шымкент"),
    ("ALA", "Алматы", "SCO", "Актау"),
    ("ALA", "Алматы", "GUW", "Атырау"),
    ("ALA", "Алматы", "AKX", "Актобе"),
    ("NQZ", "Астана", "CIT", "Шымкент"),
    ("NQZ", "Астана", "SCO", "Актау"),
    ("NQZ", "Астана", "GUW", "Атырау"),
    ("NQZ", "Астана", "AKX", "Актобе"),
    ("NQZ", "Астана", "UKK", "Усть-Каменогорск"),
    ("ALA", "Алматы", "KGF", "Караганда"),
]


def _lock_collection(db: Session) -> None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(217202621)"))


def seed_initial_routes(db: Session, *, commit: bool = True) -> int:
    _lock_collection(db)
    added = 0
    for orig_code, orig_city, dest_code, dest_city in DEFAULT_KZ_ROUTES:
        exists = (
            db.query(Route)
            .filter_by(origin_iata=orig_code, destination_iata=dest_code)
            .first()
        )
        if not exists:
            db.add(
                Route(
                    origin_iata=orig_code,
                    origin_city=orig_city,
                    destination_iata=dest_code,
                    destination_city=dest_city,
                )
            )
            added += 1
    if commit:
        db.commit()
    else:
        db.flush()
    return added


def _parse_utc_naive(value: str) -> datetime:
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _parse_source_time(value: object) -> Optional[datetime]:
    # A source timestamp must identify an unambiguous instant.
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None or dt.utcoffset() is None:
            return None
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError):
        return None


def _source_time_is_fresh(source_time: Optional[datetime], now: datetime) -> bool:
    if source_time is None:
        return False
    age = now - source_time
    return timedelta(0) <= age <= timedelta(hours=settings.CACHE_FRESHNESS_HOURS)


def _clean_optional_str(value: object, upper: bool = False, max_len: Optional[int] = None) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    if upper:
        text = text.upper()
    if max_len is not None:
        text = text[:max_len]
    return text


def normalize_and_validate_quote(raw_item: dict, target_date: date) -> dict:
    if raw_item.get("is_synthetic") or raw_item.get("is_demo"):
        raise ValueError("Synthetic quotes are not allowed in real observation normalization")

    price_kzt = validate_quote_price(raw_item.get("price"))
    currency = str(raw_item.get("currency") or "KZT").strip().upper()
    if currency != "KZT":
        raise ValueError(f"Unsupported currency: {currency}")

    now = utcnow_naive()
    source_found_at = _parse_source_time(raw_item.get("found_at"))
    is_fresh = _source_time_is_fresh(source_found_at, now)

    flight_dep_raw = raw_item.get("flight_departure_at")
    flight_departure_at: Optional[datetime] = None
    if flight_dep_raw not in (None, ""):
        if departure_calendar_date(flight_dep_raw) != target_date:
            raise ValueError("Departure date does not match target")
        try:
            flight_departure_at = _parse_utc_naive(flight_dep_raw)
        except (ValueError, OverflowError) as exc:
            raise ValueError("Invalid departure timestamp") from exc

    if "departure_date" in raw_item and raw_item["departure_date"] != target_date:
        raise ValueError("Quote date does not match target")
    transfers = validate_transfers(raw_item.get("transfers", 0))

    days_before = max((target_date - now.date()).days, 0)

    return {
        "departure_date": target_date,
        "price_kzt": price_kzt,
        "currency": currency,
        "airline_code": _clean_optional_str(raw_item.get("airline"), upper=True, max_len=10),
        "flight_number": _clean_optional_str(raw_item.get("flight_number"), max_len=20),
        "transfers": transfers,
        "provider": _clean_optional_str(raw_item.get("provider"), max_len=40) or "travelpayouts",
        "source_found_at": source_found_at,
        "flight_departure_at": flight_departure_at,
        "collected_at": now,
        "last_seen_at": now,
        "seen_count": 1,
        "is_fresh": is_fresh,
        "is_cached": bool(raw_item.get("is_cached", True)),
        "is_demo": False,
        "days_before_departure": days_before,
        "raw_payload_sha256": _clean_optional_str(raw_item.get("raw_payload_sha256"), max_len=64),
    }


def _travelpayouts_item_to_raw_quote(item: dict, origin: str, destination: str, currency: str) -> Optional[dict]:
    if not isinstance(item, dict) or "price" not in item:
        return None
    item_origin = item.get("origin")
    if item_origin and str(item_origin).upper() != origin.upper():
        return None
    item_dest = item.get("destination")
    if item_dest and str(item_dest).upper() != destination.upper():
        return None

    return {
        "price": item["price"],
        "currency": currency,
        "airline": item.get("airline"),
        "flight_number": item.get("flight_number"),
        "transfers": item.get("transfers", 0),
        "found_at": item.get("found_at"),
        "flight_departure_at": item.get("departure_at"),
        "provider": "travelpayouts",
        "is_cached": True,
        "is_synthetic": False,
        "raw_payload_sha256": hashlib.sha256(
            json.dumps(item, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest(),
    }


def fetch_route_price_from_api(origin: str, destination: str, dep_date: date) -> dict:
    """Fetch a single route/date offer from Travelpayouts without inventing fallback quotes."""
    if not settings.TRAVELPAYOUTS_TOKEN:
        return {
            "status": "skipped_no_token",
            "provider": "travelpayouts",
            "is_synthetic": False,
            "error": "TRAVELPAYOUTS_TOKEN is not configured",
        }

    params = {
        "origin": origin,
        "destination": destination,
        "departure_at": dep_date.strftime("%Y-%m-%d"),
        "currency": "kzt",
        "market": settings.TRAVELPAYOUTS_MARKET,
        "one_way": "true",
        "direct": "true" if settings.TRAVELPAYOUTS_DIRECT_ONLY else "false",
        "limit": 1,
        "token": settings.TRAVELPAYOUTS_TOKEN,
    }
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(TRAVELPAYOUTS_PRICES_URL, params=params)
            resp.raise_for_status()
            payload = resp.json(parse_float=Decimal)
    except (httpx.HTTPError, ValueError) as exc:
        return provider_failure("travelpayouts", exc)

    data, failure = travelpayouts_data(payload)
    if failure is not None:
        return failure
    if not data:
        return {
            "status": "no_offer",
            "provider": "travelpayouts",
            "is_synthetic": False,
        }

    currency = str(payload.get("currency") or "kzt").upper()
    quote = _travelpayouts_item_to_raw_quote(data[0], origin, destination, currency)
    if quote is None:
        return {
            "status": "invalid_payload",
            "provider": "travelpayouts",
            "is_synthetic": False,
            "error": "Mismatched route or missing price in provider response",
        }
    try:
        if departure_calendar_date(quote["flight_departure_at"]) != dep_date:
            raise ValueError("Mismatched departure date")
        quote["price"] = validate_quote_price(quote["price"])
        normalized = normalize_and_validate_quote(quote, dep_date)
        if settings.TRAVELPAYOUTS_DIRECT_ONLY and normalized["transfers"] != 0:
            raise ValueError("Non-direct offer")
    except ValueError:
        return provider_failure("travelpayouts", status="invalid_payload", reason="Invalid quote context or price")
    quote["status"] = "ok"
    return quote


def fetch_travelpayouts_month_quotes(
    origin: str,
    destination: str,
    month_yyyy_mm: str,
    today: Optional[date] = None,
    client: Optional[httpx.Client] = None,
) -> dict:
    """Fetch daily lowest cached quotes for a full calendar month in one API call."""
    if not settings.TRAVELPAYOUTS_TOKEN:
        return {
            "status": "skipped_no_token",
            "provider": "travelpayouts",
            "quotes": [],
            "is_synthetic": False,
        }

    ref_today = today or date.today()
    params = {
        "origin": origin,
        "destination": destination,
        "departure_at": month_yyyy_mm,
        "currency": "kzt",
        "market": settings.TRAVELPAYOUTS_MARKET,
        "one_way": "true",
        "direct": "true" if settings.TRAVELPAYOUTS_DIRECT_ONLY else "false",
        "limit": 31,
        "token": settings.TRAVELPAYOUTS_TOKEN,
    }
    try:
        if client is not None:
            resp = client.get(TRAVELPAYOUTS_PRICES_URL, params=params)
        else:
            with httpx.Client(timeout=15.0) as local_client:
                resp = local_client.get(TRAVELPAYOUTS_PRICES_URL, params=params)
        resp.raise_for_status()
        payload = resp.json(parse_float=Decimal)
    except (httpx.HTTPError, ValueError) as exc:
        return provider_failure("travelpayouts", exc)

    data, failure = travelpayouts_data(payload)
    if failure is not None:
        return failure
    if not data:
        return {
            "status": "no_offer",
            "provider": "travelpayouts",
            "quotes": [],
            "is_synthetic": False,
        }

    currency = str(payload.get("currency") or "kzt").upper()
    by_date: dict[date, dict] = {}
    invalid_prices = 0
    invalid_quotes = 0
    for item in data:
        dep_raw = item.get("departure_at") if isinstance(item, dict) else None
        try:
            dep_date = departure_calendar_date(dep_raw)
            if dep_date.strftime("%Y-%m") != month_yyyy_mm:
                raise ValueError("Departure month does not match request")
        except ValueError:
            invalid_quotes += 1
            continue
        if dep_date <= ref_today or dep_date > ref_today + timedelta(days=65):
            continue
        quote = _travelpayouts_item_to_raw_quote(item, origin, destination, currency)
        if quote is None:
            invalid_quotes += 1
            continue
        try:
            quote["price"] = validate_quote_price(quote["price"])
        except ValueError:
            invalid_prices += 1
            continue
        try:
            normalized = normalize_and_validate_quote(quote, dep_date)
            if settings.TRAVELPAYOUTS_DIRECT_ONLY and normalized["transfers"] != 0:
                raise ValueError("Non-direct offer")
        except ValueError:
            invalid_quotes += 1
            continue
        quote["departure_date"] = dep_date
        existing = by_date.get(dep_date)
        if existing is None or quote["price"] < existing["price"]:
            by_date[dep_date] = quote

    quotes = [by_date[d] for d in sorted(by_date)]
    return {
        "status": "ok" if quotes else ("invalid_payload" if invalid_prices or invalid_quotes else "no_offer"),
        "provider": "travelpayouts",
        "quotes": quotes,
        "invalid_prices": invalid_prices,
        "invalid_quotes": invalid_quotes,
        "is_synthetic": False,
    }


def _compute_observation_key(route_id: int, normalized: dict) -> str:
    source = normalized["source_found_at"]
    if source is not None:
        identity = ["source", source.isoformat()]
    elif normalized["is_cached"]:
        identity = ["unknown_cache", normalized["collected_at"].isoformat()]
    else:
        identity = ["collection", normalized["collected_at"].isoformat()]
    departure = normalized["flight_departure_at"]
    parts = [
        "v2",
        route_id,
        normalized["departure_date"].isoformat(),
        normalized["provider"],
        normalized["currency"],
        normalized["airline_code"],
        normalized["flight_number"],
        departure.isoformat() if departure is not None else None,
        normalized["transfers"],
        f"{validate_quote_price(normalized['price_kzt']):.2f}",
        identity,
    ]
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode("utf-8")).hexdigest()


def _snapshot_fields(snapshot: PriceSnapshot) -> dict:
    fields = (
        "departure_date", "provider", "currency", "airline_code", "flight_number",
        "flight_departure_at", "transfers", "price_kzt", "source_found_at",
        "is_cached", "collected_at",
    )
    return {field: getattr(snapshot, field) for field in fields}


def _snapshot_observation_key(snapshot: PriceSnapshot) -> str:
    return _compute_observation_key(snapshot.route_id, _snapshot_fields(snapshot))


def _unknown_cache(fields: dict) -> bool:
    return fields["source_found_at"] is None and fields["is_cached"]


def _cache_slot(route_id: int, fields: dict) -> tuple:
    return route_id, fields["departure_date"], fields["provider"], fields["currency"]


def _same_cache_episode(snapshot: PriceSnapshot, normalized: dict) -> bool:
    previous = _snapshot_fields(snapshot)
    if not _unknown_cache(previous) or not _unknown_cache(normalized):
        return False
    age = normalized["collected_at"] - snapshot.collected_at
    if not timedelta(0) <= age <= timedelta(hours=settings.CACHE_FRESHNESS_HOURS):
        return False
    try:
        return _snapshot_observation_key(snapshot) == _compute_observation_key(
            snapshot.route_id, {**normalized, "collected_at": snapshot.collected_at}
        )
    except ValueError:
        return False


def _find_legacy_observation(db: Session, route_id: int, normalized: dict) -> Optional[PriceSnapshot]:
    if _unknown_cache(normalized):
        latest = db.query(PriceSnapshot).filter_by(
            route_id=route_id, departure_date=normalized["departure_date"],
            provider=normalized["provider"], currency=normalized["currency"], is_demo=False,
        ).order_by(PriceSnapshot.collected_at.desc(), PriceSnapshot.id.desc()).first()
        return latest if latest is not None and _same_cache_episode(latest, normalized) else None
    query = db.query(PriceSnapshot).filter_by(
        route_id=route_id,
        departure_date=normalized["departure_date"],
        provider=normalized["provider"],
        currency=normalized["currency"],
        airline_code=normalized["airline_code"],
        flight_number=normalized["flight_number"],
        flight_departure_at=normalized["flight_departure_at"],
        transfers=normalized["transfers"],
        price_kzt=normalized["price_kzt"],
        source_found_at=normalized["source_found_at"],
        is_demo=False,
    )
    if normalized["source_found_at"] is None:
        query = query.filter_by(is_cached=normalized["is_cached"])
        if not normalized["is_cached"]:
            query = query.filter_by(collected_at=normalized["collected_at"])
    return query.order_by(PriceSnapshot.collected_at.asc(), PriceSnapshot.id.asc()).first()


def _evaluate_alerts_list(alerts: list[PriceAlert], snapshot: PriceSnapshot) -> int:
    if (
        not alerts
        or snapshot.is_demo
        or not snapshot.is_fresh
        or not _source_time_is_fresh(snapshot.source_found_at, utcnow_naive())
    ):
        return 0
    triggered = 0
    price = Decimal(str(snapshot.price_kzt))
    for alert in alerts:
        if price <= Decimal(str(alert.threshold_kzt)):
            if (
                alert.last_notified_price_kzt is None
                or price < Decimal(str(alert.last_notified_price_kzt))
            ):
                alert.last_notified_price_kzt = snapshot.price_kzt
                alert.last_notified_at = utcnow_naive()
                triggered += 1
    return triggered


def _evaluate_alerts_for_snapshot(db: Session, snapshot: PriceSnapshot) -> int:
    if not snapshot.is_fresh:
        return 0
    alerts = (
        db.query(PriceAlert)
        .filter_by(route_id=snapshot.route_id, departure_date=snapshot.departure_date, is_active=True)
        .all()
    )
    return _evaluate_alerts_list(alerts, snapshot)


def _persist_quote_and_check_alerts(
    db: Session,
    route_id: int,
    raw_quote: dict,
    target_date: date,
    run_id: Optional[int] = None,
) -> tuple[bool, bool, int]:
    """Validate, deduplicate, and persist a quote; returns (saved, duplicate, alerts_triggered)."""
    normalized = normalize_and_validate_quote(raw_quote, target_date)
    obs_key = _compute_observation_key(route_id, normalized)

    existing = db.query(PriceSnapshot).filter_by(observation_key=obs_key).first()
    if existing is not None and existing.is_demo:
        raise ValueError("Observation key conflicts with a demo snapshot")

    if existing is None:
        existing = _find_legacy_observation(db, route_id, normalized)

    if existing is not None:
        existing.last_seen_at = max(existing.last_seen_at or existing.collected_at, normalized["collected_at"])
        existing.seen_count = (existing.seen_count or 1) + 1
        triggered = _evaluate_alerts_for_snapshot(db, existing)
        return False, True, triggered

    snapshot = PriceSnapshot(
        route_id=route_id,
        observation_key=obs_key,
        collection_run_id=run_id,
        **normalized,
    )
    db.add(snapshot)
    db.flush()
    triggered = _evaluate_alerts_for_snapshot(db, snapshot)
    return True, False, triggered


def _persist_quote_batched(
    db: Session,
    route_id: int,
    raw_quote: dict,
    target_date: date,
    run_id: Optional[int],
    by_obs_key: dict[str, PriceSnapshot],
    alerts_by_slot: dict[tuple[int, date], list[PriceAlert]],
    latest_by_slot: Optional[dict[tuple, PriceSnapshot]] = None,
) -> tuple[bool, bool, int]:
    """Validate, deduplicate against preloaded caches, and queue insert/update without per-row flush."""
    normalized = normalize_and_validate_quote(raw_quote, target_date)
    obs_key = _compute_observation_key(route_id, normalized)

    existing = by_obs_key.get(obs_key)
    if existing is not None and existing.is_demo:
        raise ValueError("Observation key conflicts with a demo snapshot")

    slot = _cache_slot(route_id, normalized)
    if existing is None and _unknown_cache(normalized) and latest_by_slot is not None:
        latest = latest_by_slot.get(slot)
        if latest is not None and _same_cache_episode(latest, normalized):
            existing = latest

    slot_alerts = alerts_by_slot.get((route_id, target_date), [])

    if existing is not None:
        existing.last_seen_at = max(existing.last_seen_at or existing.collected_at, normalized["collected_at"])
        existing.seen_count = (existing.seen_count or 1) + 1
        triggered = _evaluate_alerts_list(slot_alerts, existing)
        return False, True, triggered

    snapshot = PriceSnapshot(
        route_id=route_id,
        observation_key=obs_key,
        collection_run_id=run_id,
        **normalized,
    )
    db.add(snapshot)
    by_obs_key[obs_key] = snapshot
    if latest_by_slot is not None:
        latest_by_slot[slot] = snapshot
    triggered = _evaluate_alerts_list(slot_alerts, snapshot)
    return True, False, triggered


def collect_prices_for_active_routes(db: Session, days_ahead: int = 7) -> dict:
    """Collect one target date across active routes under a finite request budget."""
    _lock_collection(db)
    routes = db.query(Route).filter_by(is_active=True).all()
    target_date = date.today() + timedelta(days=days_ahead)

    run = CollectionRun(
        trigger_mode="api",
        provider="travelpayouts",
        status="running",
    )
    db.add(run)
    db.flush()

    requests_made = 0
    saved_count = 0
    duplicates_skipped = 0
    empty_responses = 0
    error_count = 0
    triggered_alerts = 0

    try:
        for route in routes:
            if requests_made >= settings.MAX_REQUESTS_PER_RUN:
                break
            raw_quote = fetch_route_price_from_api(route.origin_iata, route.destination_iata, target_date)
            if raw_quote.get("status") == "skipped_no_token":
                break
            requests_made += 1
            if "price" not in raw_quote:
                status = raw_quote.get("status")
                if status == "no_offer":
                    empty_responses += 1
                else:
                    error_count += 1
                continue

            try:
                saved, duplicate, alerts = _persist_quote_and_check_alerts(
                    db, route.id, raw_quote, target_date, run_id=run.id
                )
                if saved:
                    saved_count += 1
                elif duplicate:
                    duplicates_skipped += 1
                triggered_alerts += alerts
            except ValueError:
                error_count += 1

        run.requests_made = requests_made
        run.snapshots_saved = saved_count
        run.duplicates_skipped = duplicates_skipped
        run.empty_responses = empty_responses
        run.error_count = error_count
        run.alerts_triggered = triggered_alerts
        if requests_made == 0:
            if not routes:
                run.status = "skipped_no_routes"
            elif settings.MAX_REQUESTS_PER_RUN <= 0:
                run.status = "skipped_budget"
            else:
                run.status = "skipped_no_token"
        elif error_count > 0 and saved_count == 0 and duplicates_skipped == 0 and empty_responses == 0:
            run.status = "failed"
        elif error_count > 0:
            run.status = "partial"
        else:
            run.status = "completed"
        run.finished_at = utcnow_naive()
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "run_id": run.id,
        "status": run.status,
        "requests_made": requests_made,
        "snapshots_saved": saved_count,
        "duplicates_skipped": duplicates_skipped,
        "empty_responses": empty_responses,
        "error_count": error_count,
        "alerts_triggered": triggered_alerts,
    }


def _serpapi_attempted_today(db: Session, day: date) -> bool:
    day_start = datetime.combine(day, datetime.min.time())
    day_end = day_start + timedelta(days=1)
    runs = db.query(CollectionRun).filter(
        CollectionRun.provider.in_(("hybrid", "serpapi")),
        CollectionRun.requests_made > 0,
        CollectionRun.started_at < day_end,
        (CollectionRun.started_at >= day_start) | (CollectionRun.finished_at >= day_start),
    ).all()
    for run in runs:
        if run.provider == "serpapi":
            return True
        try:
            tiers = json.loads(run.details_json or "null")["tiers"]
            if not isinstance(tiers, dict):
                return True
            stats = tiers.get("serpapi_google_flights")
            if stats is None:
                continue
            count = stats["requests"]
            if type(count) is not int or count != 0:
                return True
        except (ValueError, TypeError, KeyError):
            return True
    return db.query(PriceSnapshot.id).filter(
        PriceSnapshot.provider == "serpapi_google_flights",
        PriceSnapshot.is_demo.is_(False),
        PriceSnapshot.collected_at >= day_start,
        PriceSnapshot.collected_at < day_end,
    ).first() is not None


def run_automated_collection(
    db: Session,
    mode: str = "hybrid",
    trigger_mode: str = "cli_scheduled",
    force_serpapi: bool = False,
) -> dict:
    """Run automated multi-tier collection (Travelpayouts monthly matrix + SerpApi live cohorts)."""
    seed_initial_routes(db, commit=False)
    routes = db.query(Route).filter_by(is_active=True).order_by(Route.id.asc()).all()
    now_utc = utcnow_naive()
    today = now_utc.date()
    months = build_month_keys(today, months=2 if today.day < 20 else 3)
    cohort_dates = build_fixed_cohort_dates(today, weeks_ahead=5)

    by_obs_key: dict[str, PriceSnapshot] = {}
    latest_by_slot: dict[tuple, PriceSnapshot] = {}
    alerts_by_slot: dict[tuple[int, date], list[PriceAlert]] = {}
    loaded_slots: set[tuple[int, date]] = set()

    def preload_slots(route_id: int, dates: set[date]) -> None:
        missing = {d for d in dates if (route_id, d) not in loaded_slots}
        if not missing:
            return
        snapshots = (
            db.query(PriceSnapshot)
            .filter(PriceSnapshot.route_id == route_id, PriceSnapshot.departure_date.in_(missing))
            .order_by(PriceSnapshot.collected_at.asc(), PriceSnapshot.id.asc())
            .all()
        )
        for snap in snapshots:
            if snap.observation_key:
                by_obs_key[snap.observation_key] = snap
            if not snap.is_demo:
                latest_by_slot[_cache_slot(snap.route_id, _snapshot_fields(snap))] = snap
                try:
                    by_obs_key.setdefault(_snapshot_observation_key(snap), snap)
                except ValueError:
                    continue
        alerts = (
            db.query(PriceAlert)
            .filter(PriceAlert.route_id == route_id, PriceAlert.departure_date.in_(missing),
                    PriceAlert.is_active.is_(True))
            .all()
        )
        for alert in alerts:
            alerts_by_slot.setdefault((alert.route_id, alert.departure_date), []).append(alert)
        loaded_slots.update((route_id, d) for d in missing)

    run = CollectionRun(
        trigger_mode=trigger_mode,
        provider=mode,
        status="running",
    )
    db.add(run)
    db.flush()

    requests_made = 0
    saved_count = 0
    duplicates_skipped = 0
    empty_responses = 0
    error_count = 0
    triggered_alerts = 0
    tier_details: dict[str, dict] = {}

    try:
        # Tier 1: Travelpayouts monthly batch sweep across all active routes (~60 days per route)
        if mode in ("hybrid", "travelpayouts") and settings.TRAVELPAYOUTS_TOKEN:
            tp_stats = {"requests": 0, "saved": 0, "duplicates": 0, "empty": 0, "errors": 0}
            with httpx.Client(timeout=15.0) as client:
                for route in routes:
                    for month_key in months:
                        if requests_made >= settings.MAX_REQUESTS_PER_RUN:
                            break
                        requests_made += 1
                        tp_stats["requests"] += 1
                        res = fetch_travelpayouts_month_quotes(
                            route.origin_iata,
                            route.destination_iata,
                            month_key,
                            today=today,
                            client=client,
                        )
                        status = res.get("status")
                        invalid_quotes = res.get("invalid_prices", 0) + res.get("invalid_quotes", 0)
                        error_count += invalid_quotes
                        tp_stats["errors"] += invalid_quotes
                        if status == "invalid_payload":
                            if not invalid_quotes:
                                error_count += 1
                                tp_stats["errors"] += 1
                            continue
                        if status == "provider_error":
                            error_count += 1
                            tp_stats["errors"] += 1
                            continue
                        if status == "no_offer":
                            empty_responses += 1
                            tp_stats["empty"] += 1
                            continue
                        quotes = res.get("quotes", [])
                        preload_slots(route.id, {quote["departure_date"] for quote in quotes})
                        for quote in quotes:
                            dep_date = quote["departure_date"]
                            try:
                                saved, dup, alerts = _persist_quote_batched(
                                    db,
                                    route.id,
                                    quote,
                                    dep_date,
                                    run.id,
                                    by_obs_key,
                                    alerts_by_slot,
                                    latest_by_slot,
                                )
                                if saved:
                                    saved_count += 1
                                    tp_stats["saved"] += 1
                                elif dup:
                                    duplicates_skipped += 1
                                    tp_stats["duplicates"] += 1
                                triggered_alerts += alerts
                            except ValueError:
                                error_count += 1
                                tp_stats["errors"] += 1
                    if requests_made >= settings.MAX_REQUESTS_PER_RUN:
                        break
            tier_details["travelpayouts"] = tp_stats

        # Tier 2: SerpApi Google Flights benchmark (cache permitted) on anchor routes & nearest cohorts.
        # Skip repeat attempts after a recorded SerpApi run on the same UTC day.
        if mode in ("hybrid", "serpapi") and settings.SERPAPI_KEY:
            if not force_serpapi and _serpapi_attempted_today(db, utcnow_naive().date()):
                tier_details["serpapi_google_flights"] = {
                    "requests": 0,
                    "saved": 0,
                    "duplicates": 0,
                    "empty": 0,
                    "errors": 0,
                    "skipped_reason": "already_collected_today",
                }
            else:
                serp_stats = {"requests": 0, "saved": 0, "duplicates": 0, "empty": 0, "errors": 0}
                anchor_set = set(ANCHOR_ROUTE_PAIRS)
                anchor_routes = [
                    r for r in routes if (r.origin_iata, r.destination_iata) in anchor_set
                ] or routes[:4]
                live_dates = cohort_dates[:2]
                with httpx.Client(timeout=15.0) as client:
                    for route in anchor_routes:
                        for dep_date in live_dates:
                            if (
                                serp_stats["requests"] >= settings.SERPAPI_MAX_REQUESTS_PER_RUN
                                or requests_made >= settings.MAX_REQUESTS_PER_RUN
                            ):
                                break
                            requests_made += 1
                            serp_stats["requests"] += 1
                            res = fetch_serpapi_google_flights_quotes(
                                route.origin_iata,
                                route.destination_iata,
                                dep_date,
                                api_key=settings.SERPAPI_KEY,
                                direct_only=settings.TRAVELPAYOUTS_DIRECT_ONLY,
                                client=client,
                            )
                            status = res.get("status")
                            invalid_quotes = res.get("invalid_prices", 0) + res.get("invalid_quotes", 0)
                            error_count += invalid_quotes
                            serp_stats["errors"] += invalid_quotes
                            if status == "invalid_payload":
                                if not invalid_quotes:
                                    error_count += 1
                                    serp_stats["errors"] += 1
                                continue
                            if status == "provider_error":
                                error_count += 1
                                serp_stats["errors"] += 1
                                continue
                            if status != "ok" or not res.get("cheapest"):
                                empty_responses += 1
                                serp_stats["empty"] += 1
                                continue
                            preload_slots(route.id, {dep_date})
                            try:
                                saved, dup, alerts = _persist_quote_batched(
                                    db,
                                    route.id,
                                    res["cheapest"],
                                    dep_date,
                                    run.id,
                                    by_obs_key,
                                    alerts_by_slot,
                                    latest_by_slot,
                                )
                                if saved:
                                    saved_count += 1
                                    serp_stats["saved"] += 1
                                elif dup:
                                    duplicates_skipped += 1
                                    serp_stats["duplicates"] += 1
                                triggered_alerts += alerts
                            except ValueError:
                                error_count += 1
                                serp_stats["errors"] += 1
                        if (
                            serp_stats["requests"] >= settings.SERPAPI_MAX_REQUESTS_PER_RUN
                            or requests_made >= settings.MAX_REQUESTS_PER_RUN
                        ):
                            break
                tier_details["serpapi_google_flights"] = serp_stats

        serp_skipped_today = (
            tier_details.get("serpapi_google_flights", {}).get("skipped_reason")
            == "already_collected_today"
        )
        if requests_made == 0 and not serp_skipped_today:
            if not routes:
                run.status = "skipped_no_routes"
            elif settings.MAX_REQUESTS_PER_RUN <= 0 or (
                mode == "serpapi" and settings.SERPAPI_KEY
                and settings.SERPAPI_MAX_REQUESTS_PER_RUN <= 0
            ) or (
                mode == "hybrid" and not settings.TRAVELPAYOUTS_TOKEN
                and settings.SERPAPI_KEY and settings.SERPAPI_MAX_REQUESTS_PER_RUN <= 0
            ):
                run.status = "skipped_budget"
            else:
                run.status = "skipped_no_token"
        elif error_count > 0 and saved_count == 0 and duplicates_skipped == 0 and empty_responses == 0:
            run.status = "failed"
        elif error_count > 0:
            run.status = "partial"
        else:
            run.status = "completed"

        details_payload = {
            "months": months,
            "cohorts": [d.isoformat() for d in cohort_dates],
            "tiers": tier_details,
        }
        run.requests_made = requests_made
        run.snapshots_saved = saved_count
        run.duplicates_skipped = duplicates_skipped
        run.empty_responses = empty_responses
        run.error_count = error_count
        run.alerts_triggered = triggered_alerts
        run.details_json = json.dumps(details_payload, ensure_ascii=False)
        run.finished_at = utcnow_naive()
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "run_id": run.id,
        "status": run.status,
        "mode": mode,
        "requests_made": requests_made,
        "snapshots_saved": saved_count,
        "duplicates_skipped": duplicates_skipped,
        "empty_responses": empty_responses,
        "error_count": error_count,
        "alerts_triggered": triggered_alerts,
        "months": months,
        "cohorts": [d.isoformat() for d in cohort_dates],
        "tiers": tier_details,
    }
