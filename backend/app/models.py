from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base


def utcnow_naive() -> datetime:
    """Return current UTC timestamp without tzinfo for consistent DB storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Route(Base):
    __tablename__ = "routes"

    id = Column(Integer, primary_key=True, index=True)
    origin_iata = Column(String(3), nullable=False, index=True)
    origin_city = Column(String(100), nullable=False)
    destination_iata = Column(String(3), nullable=False, index=True)
    destination_city = Column(String(100), nullable=False)
    is_active = Column(Boolean, default=True)

    snapshots = relationship("PriceSnapshot", back_populates="route", cascade="all, delete-orphan")
    alerts = relationship("PriceAlert", back_populates="route", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("origin_iata", "destination_iata", name="uq_route_origin_dest"),
    )


class CollectionRun(Base):
    __tablename__ = "collection_runs"

    id = Column(Integer, primary_key=True, index=True)
    trigger_mode = Column(String(32), nullable=False, default="manual")
    provider = Column(String(40), nullable=False, default="travelpayouts")
    status = Column(String(24), nullable=False, default="running")
    started_at = Column(DateTime, default=utcnow_naive, nullable=False, index=True)
    finished_at = Column(DateTime, nullable=True)
    requests_made = Column(Integer, default=0, nullable=False)
    snapshots_saved = Column(Integer, default=0, nullable=False)
    duplicates_skipped = Column(Integer, default=0, nullable=False)
    empty_responses = Column(Integer, default=0, nullable=False)
    error_count = Column(Integer, default=0, nullable=False)
    alerts_triggered = Column(Integer, default=0, nullable=False)
    details_json = Column(Text, nullable=True)

    snapshots = relationship("PriceSnapshot", back_populates="collection_run")


class PriceSnapshot(Base):
    __tablename__ = "price_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(Integer, ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True)
    departure_date = Column(Date, nullable=False, index=True)
    price_kzt = Column(Numeric(12, 2, asdecimal=True), nullable=False)
    currency = Column(String(3), default="KZT", nullable=False)
    airline_code = Column(String(10), nullable=True)
    flight_number = Column(String(20), nullable=True)
    transfers = Column(Integer, default=0, nullable=False)

    provider = Column(String(40), default="travelpayouts", nullable=False, index=True)
    source_found_at = Column(DateTime, nullable=True)
    flight_departure_at = Column(DateTime, nullable=True)
    collected_at = Column(DateTime, default=utcnow_naive, nullable=False, index=True)
    last_seen_at = Column(DateTime, default=utcnow_naive, nullable=False)
    seen_count = Column(Integer, default=1, nullable=False)
    is_fresh = Column(Boolean, default=False, server_default="false", nullable=False)
    is_cached = Column(Boolean, default=True, nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    days_before_departure = Column(Integer, nullable=False)

    observation_key = Column(String(64), nullable=True, unique=True, index=True)
    raw_payload_sha256 = Column(String(64), nullable=True)
    collection_run_id = Column(Integer, ForeignKey("collection_runs.id", ondelete="SET NULL"), nullable=True)

    route = relationship("Route", back_populates="snapshots")
    collection_run = relationship("CollectionRun", back_populates="snapshots")

    __table_args__ = (
        CheckConstraint(
            "price_kzt BETWEEN 0.01 AND 10000000.00",
            name="ck_snapshot_price_kzt",
        ),
        CheckConstraint(
            "currency = 'KZT'",
            name="ck_snapshot_currency",
        ),
    )


class PriceAlert(Base):
    __tablename__ = "price_alerts"

    id = Column(Integer, primary_key=True, index=True)
    device_token = Column(String(255), nullable=False, index=True)
    route_id = Column(Integer, ForeignKey("routes.id", ondelete="CASCADE"), nullable=False)
    departure_date = Column(Date, nullable=False)
    threshold_kzt = Column(Numeric(12, 2, asdecimal=True), nullable=False)
    is_active = Column(Boolean, default=True)

    last_notified_price_kzt = Column(Numeric(12, 2, asdecimal=True), nullable=True)
    last_notified_at = Column(DateTime, nullable=True)

    route = relationship("Route", back_populates="alerts")

    __table_args__ = (
        CheckConstraint(
            "threshold_kzt BETWEEN 0.01 AND 9999999999.99",
            name="ck_alert_threshold_kzt",
        ),
        CheckConstraint(
            "last_notified_price_kzt IS NULL OR "
            "last_notified_price_kzt BETWEEN 0.01 AND 10000000.00",
            name="ck_alert_last_price_kzt",
        ),
    )
