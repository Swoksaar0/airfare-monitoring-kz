from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
import re
from typing import Optional
import httpx

from app.money import validate_quote_price
from app.services.providers.responses import departure_calendar_date, provider_failure

SERPAPI_SEARCH_URL = "https://serpapi.com/search.json"

_KNOWN_AIRLINE_CODES = {
    "air astana": "KC",
    "flyarystan": "FS",
    "scat": "DV",
    "scat airlines": "DV",
    "qazaq air": "IQ",
    "vietjet qazaqstan": "IQ",
}

_FLIGHT_PREFIX_RE = re.compile(r"^\s*([A-Za-z0-9]{2})\s*[- ]?\s*(\d+[A-Za-z]?)\s*$")


def _extract_airline_and_flight(leg: dict) -> tuple[Optional[str], Optional[str]]:
    raw_flight = leg.get("flight_number")
    raw_airline = leg.get("airline")

    airline_code: Optional[str] = None
    flight_number: Optional[str] = None

    if raw_flight not in (None, ""):
        match = _FLIGHT_PREFIX_RE.match(str(raw_flight))
        if match:
            airline_code = match.group(1).upper()
            flight_number = match.group(2)
        else:
            flight_number = str(raw_flight).strip()[:20] or None

    if airline_code is None and raw_airline not in (None, ""):
        name_clean = str(raw_airline).strip()
        mapped = _KNOWN_AIRLINE_CODES.get(name_clean.lower())
        if mapped:
            airline_code = mapped
        elif len(name_clean) <= 10 and name_clean.isalnum():
            airline_code = name_clean.upper()

    return airline_code, flight_number


def _parse_flight_departure_time(leg: dict) -> Optional[str]:
    dep_info = leg.get("departure_airport")
    if not isinstance(dep_info, dict):
        return None
    raw_time = dep_info.get("time")
    if not raw_time:
        return None
    text = str(raw_time).strip()
    try:
        departure_calendar_date(text)
        if len(text) == 10:
            return None
        return datetime.fromisoformat(text).isoformat()
    except ValueError:
        return None


def _search_observation_time(metadata: object) -> Optional[str]:
    if not isinstance(metadata, dict):
        return None
    value = metadata.get("created_at")
    if not isinstance(value, str):
        return None
    try:
        if value.endswith(" UTC"):
            value = value[:-4] + "+00:00"
        instant = datetime.fromisoformat(value)
        if instant.tzinfo is None or instant.utcoffset() is None:
            return None
        return instant.astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        return None


def fetch_serpapi_google_flights_quotes(
    origin: str,
    destination: str,
    dep_date: date,
    api_key: str,
    direct_only: bool = True,
    client: Optional[httpx.Client] = None,
) -> dict:
    """Query SerpApi Google Flights for one-way KZT fares (cache permitted) on a specific route/date."""
    if not api_key:
        return {
            "status": "skipped_no_token",
            "provider": "serpapi_google_flights",
            "quotes": [],
            "is_synthetic": False,
        }

    params = {
        "engine": "google_flights",
        "type": "2",
        "departure_id": origin,
        "arrival_id": destination,
        "outbound_date": dep_date.isoformat(),
        "currency": "KZT",
        "gl": "kz",
        "hl": "ru",
        "stops": "1" if direct_only else "0",
        "api_key": api_key,
    }

    try:
        if client is not None:
            resp = client.get(SERPAPI_SEARCH_URL, params=params)
        else:
            with httpx.Client(timeout=15.0) as local_client:
                resp = local_client.get(SERPAPI_SEARCH_URL, params=params)
        resp.raise_for_status()
        payload = resp.json(parse_float=Decimal)
    except (httpx.HTTPError, ValueError) as exc:
        return provider_failure("serpapi_google_flights", exc)

    if not isinstance(payload, dict):
        return provider_failure("serpapi_google_flights", status="invalid_payload", reason="Expected an object")
    metadata = payload.get("search_metadata")
    if payload.get("error") or (
        isinstance(metadata, dict) and metadata.get("status") not in (None, "Success")
    ):
        return provider_failure("serpapi_google_flights", reason="Provider reported unsuccessful search")

    buckets = [payload[key] for key in ("best_flights", "other_flights") if key in payload]
    if any(not isinstance(items, list) for items in buckets) or (
        not buckets and not (isinstance(metadata, dict) and metadata.get("status") == "Success")
    ):
        return provider_failure("serpapi_google_flights", status="invalid_payload", reason="Expected flight lists")
    itineraries = [item for items in buckets for item in items]

    observed_at = _search_observation_time(metadata)
    parsed_quotes: list[dict] = []
    invalid_prices = 0
    invalid_quotes = 0

    for itinerary in itineraries:
        if not isinstance(itinerary, dict):
            invalid_quotes += 1
            continue
        try:
            price = validate_quote_price(itinerary.get("price"))
        except ValueError:
            invalid_prices += 1
            continue

        legs = itinerary.get("flights")
        if not isinstance(legs, list) or not legs or not all(isinstance(leg, dict) for leg in legs):
            invalid_quotes += 1
            continue

        first_leg = legs[0]
        last_leg = legs[-1]

        dep_airport = first_leg.get("departure_airport")
        arr_airport = last_leg.get("arrival_airport")
        if not isinstance(dep_airport, dict) or dep_airport.get("id") != origin:
            invalid_quotes += 1
            continue
        if not isinstance(arr_airport, dict) or arr_airport.get("id") != destination:
            invalid_quotes += 1
            continue

        transfers = max(len(legs) - 1, 0)
        if direct_only and transfers > 0:
            continue

        airline_code, flight_number = _extract_airline_and_flight(first_leg)
        flight_dep_at = _parse_flight_departure_time(first_leg)
        try:
            if departure_calendar_date(flight_dep_at) != dep_date:
                raise ValueError("Departure date does not match target")
        except ValueError:
            invalid_quotes += 1
            continue
        raw_sha = hashlib.sha256(
            json.dumps(itinerary, sort_keys=True, default=str).encode("utf-8")
        ).hexdigest()

        parsed_quotes.append(
            {
                "price": price,
                "currency": "KZT",
                "airline": airline_code,
                "flight_number": flight_number,
                "transfers": transfers,
                "found_at": observed_at,
                "flight_departure_at": flight_dep_at,
                "provider": "serpapi_google_flights",
                "is_cached": True,
                "is_synthetic": False,
                "raw_payload_sha256": raw_sha,
            }
        )

    if not parsed_quotes:
        return {
            "status": "invalid_payload" if invalid_prices or invalid_quotes else "no_offer",
            "invalid_prices": invalid_prices,
            "invalid_quotes": invalid_quotes,
            "provider": "serpapi_google_flights",
            "quotes": [],
            "is_synthetic": False,
        }

    parsed_quotes.sort(key=lambda q: q["price"])
    return {
        "status": "ok",
        "provider": "serpapi_google_flights",
        "quotes": parsed_quotes,
        "invalid_prices": invalid_prices,
        "invalid_quotes": invalid_quotes,
        "cheapest": parsed_quotes[0],
        "is_synthetic": False,
    }
