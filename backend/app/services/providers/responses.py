from datetime import date, datetime
from typing import Optional

import httpx


def provider_failure(
    provider: str,
    exc: Optional[Exception] = None,
    *,
    status: str = "provider_error",
    reason: str = "Provider request failed",
) -> dict:
    if isinstance(exc, httpx.HTTPStatusError):
        reason = f"HTTP {exc.response.status_code}"
    elif isinstance(exc, httpx.TimeoutException):
        reason = "Provider request timed out"
    elif isinstance(exc, ValueError):
        status = "invalid_payload"
        reason = "Invalid JSON response"
    return {
        "status": status,
        "provider": provider,
        "quotes": [],
        "is_synthetic": False,
        "error": reason,
    }


def travelpayouts_data(payload: object) -> tuple[Optional[list], Optional[dict]]:
    provider = "travelpayouts"
    if not isinstance(payload, dict):
        return None, provider_failure(provider, status="invalid_payload", reason="Expected an object")
    if payload.get("success") is False or payload.get("error"):
        return None, provider_failure(provider, reason="Provider reported unsuccessful request")
    data = payload.get("data")
    if not isinstance(data, list):
        return None, provider_failure(provider, status="invalid_payload", reason="Expected data list")
    return data, None


def departure_calendar_date(value: object) -> date:
    if not isinstance(value, str) or len(value) < 10:
        raise ValueError("Missing or invalid departure date")
    day = date.fromisoformat(value[:10])
    if day.isoformat() != value[:10]:
        raise ValueError("Invalid departure date format")
    if len(value) != 10:
        if value[10] not in ("T", " "):
            raise ValueError("Invalid departure timestamp")
        datetime.fromisoformat(value)
    return day


def validate_transfers(value: object) -> int:
    if type(value) is not int or not 0 <= value <= 2147483647:
        raise ValueError("Invalid transfers count")
    return value
