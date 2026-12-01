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
