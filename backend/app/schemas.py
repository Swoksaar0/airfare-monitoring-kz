from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class RouteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    origin_iata: str
    origin_city: str
    destination_iata: str
    destination_city: str
    is_active: bool


class PriceSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    departure_date: date
    price_kzt: float
    currency: str = "KZT"
    airline_code: Optional[str] = None
    flight_number: Optional[str] = None
    transfers: int = 0
    provider: str = "travelpayouts"
    source_found_at: Optional[datetime] = None
    flight_departure_at: Optional[datetime] = None
    collected_at: datetime
    last_seen_at: Optional[datetime] = None
    seen_count: int = 1
    is_fresh: bool
    is_cached: bool = True
    is_demo: bool = False
    days_before_departure: int


class RouteAnalyticsOut(BaseModel):
    route_id: int
    origin_iata: str
    destination_iata: str
    departure_date: date
    current_min_price_kzt: Optional[float]
    historical_median_kzt: Optional[float]
    expected_price_linear_kzt: Optional[float]
    price_assessment: str
    total_observations: int
    latest_observed_price_kzt: Optional[float] = None
    latest_observed_at: Optional[datetime] = None
    latest_observed_provider: Optional[str] = None
    latest_observed_is_fresh: bool = False
    observed_historical_median_kzt: Optional[float] = None
    observed_total_observations: int = 0


class AlertCreate(BaseModel):
    device_token: str = Field(..., min_length=1, max_length=255, description="FCM-токен мобильного устройства")
    route_id: int = Field(..., strict=True, ge=1, le=2147483647)
    departure_date: date
    threshold_kzt: Decimal = Field(..., gt=0, description="Порог цены в тенге")

    @field_validator("device_token")
    @classmethod
    def validate_device_token(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or not cleaned.isprintable() or any(ch.isspace() for ch in cleaned):
            raise ValueError("Invalid device token")
        return cleaned

    @field_validator("threshold_kzt", mode="before")
    @classmethod
    def validate_threshold_finite(cls, value: object) -> Decimal:
        if isinstance(value, bool):
            raise ValueError("Invalid threshold")
        try:
            amount = Decimal(str(value))
            if not amount.is_finite():
                raise ValueError("Invalid threshold")
            if not Decimal("0.01") <= amount <= Decimal("9999999999.99"):
                raise ValueError("Threshold outside allowed range")
            if amount != amount.quantize(Decimal("0.01")):
                raise ValueError("Threshold has fractional minor units")
            return amount
        except (InvalidOperation, TypeError) as exc:
            raise ValueError("Invalid threshold") from exc

    @field_validator("departure_date", mode="before")
    @classmethod
    def validate_departure_date_format(cls, value: object) -> date:
        if type(value) is date:
            return value
        if isinstance(value, str):
            try:
                parsed = date.fromisoformat(value)
                if parsed.isoformat() == value:
                    return parsed
            except ValueError:
                pass
        raise ValueError("departure_date must use YYYY-MM-DD")

    @field_validator("departure_date")
    @classmethod
    def validate_future_departure_date(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("departure_date cannot be in the past")
        return value


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_id: int
    departure_date: date
    threshold_kzt: float
    is_active: bool
    last_notified_price_kzt: Optional[float]
    last_notified_at: Optional[datetime]


class CollectionRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trigger_mode: str
    provider: str
    status: str
    started_at: datetime
    finished_at: Optional[datetime] = None
    requests_made: int
    snapshots_saved: int
    duplicates_skipped: int
    empty_responses: int
    error_count: int
    alerts_triggered: int
