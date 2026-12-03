from datetime import date
from decimal import Decimal
import statistics
import math
from sqlalchemy.orm import Session
from app.models import Route, PriceSnapshot, utcnow_naive
from app.schemas import RouteAnalyticsOut
from app.money import MAX_QUOTE_KZT, KZT_MINOR_UNIT
from app.services.collector import _source_time_is_fresh
from app.services.observations import group_observations, is_current_observation


def _calculate_linear_prediction(x_vals: list[float], y_vals: list[float], target_x: float) -> float:
    n = len(x_vals)
    if n < 2:
        return y_vals[-1]
    x_mean = statistics.mean(x_vals)
    y_mean = statistics.mean(y_vals)
    denominator = sum((x - x_mean) ** 2 for x in x_vals)
    if denominator == 0:
        return y_mean
    slope = sum((x - x_mean) * (y - y_mean) for x, y in zip(x_vals, y_vals)) / denominator
    intercept = y_mean - slope * x_mean
    estimate = slope * target_x + intercept
    if not math.isfinite(estimate) or not float(KZT_MINOR_UNIT) <= estimate <= float(MAX_QUOTE_KZT):
        return statistics.median(y_vals)
    return estimate


def evaluate_route_price(db: Session, route_id: int, dep_date: date) -> RouteAnalyticsOut:
    route = db.query(Route).filter_by(id=route_id).first()
    observations = (
        db.query(PriceSnapshot)
        .filter_by(route_id=route_id, departure_date=dep_date, is_demo=False)
        .order_by(PriceSnapshot.collected_at.asc(), PriceSnapshot.id.asc())
        .all()
    )

    observations = [group.snapshot for group in group_observations(observations)]
    now = utcnow_naive()
    verified = [
        s for s in observations
        if s.collected_at <= now
        and _source_time_is_fresh(s.source_found_at, s.collected_at)
    ]
    current = next((
        s for s in reversed(verified)
        if is_current_observation(s, now)
    ), None)
    observed = {}
    if observations:
        latest = observations[-1]
        prior = [float(s.price_kzt) for s in observations[:-1]]
        observed = {
            "latest_observed_price_kzt": round(float(latest.price_kzt), 2),
            "latest_observed_at": latest.collected_at,
            "latest_observed_provider": latest.provider,
            "latest_observed_is_fresh": is_current_observation(latest, now),
            "observed_historical_median_kzt": round(float(statistics.median(prior)), 2) if prior else None,
            "observed_total_observations": len(observations),
        }

    if current is None:
        return RouteAnalyticsOut(
            route_id=route.id,
            origin_iata=route.origin_iata,
            destination_iata=route.destination_iata,
            departure_date=dep_date,
            current_min_price_kzt=None,
            historical_median_kzt=None,
            expected_price_linear_kzt=None,
            price_assessment="INSUFFICIENT_DATA",
            total_observations=0,
            **observed,
        )

    prior = verified[:verified.index(current)]
    current_price = Decimal(str(current.price_kzt))
    prior_prices = [Decimal(str(s.price_kzt)) for s in prior]

    if not prior_prices:
        return RouteAnalyticsOut(
            route_id=route.id,
            origin_iata=route.origin_iata,
            destination_iata=route.destination_iata,
            departure_date=dep_date,
            current_min_price_kzt=round(current_price, 2),
            historical_median_kzt=None,
            expected_price_linear_kzt=None,
            price_assessment="INSUFFICIENT_DATA",
            total_observations=1,
            **observed,
        )

    # Compare the latest observation strictly against prior observations only.
    median_price = statistics.median(prior_prices)

    expected_linear = float(median_price)
    if len(prior_prices) >= 2:
        x_days = [float(s.days_before_departure) for s in prior]
        target_days = float(current.days_before_departure)
        expected_linear = _calculate_linear_prediction(
            x_days, [float(price) for price in prior_prices], target_days
        )

    if current_price <= median_price * Decimal("0.92"):
        assessment = "LOW"
    elif current_price >= median_price * Decimal("1.08"):
        assessment = "HIGH"
    else:
        assessment = "TYPICAL"

    return RouteAnalyticsOut(
        route_id=route.id,
        origin_iata=route.origin_iata,
        destination_iata=route.destination_iata,
        departure_date=dep_date,
        current_min_price_kzt=round(current_price, 2),
        historical_median_kzt=round(median_price, 2),
        expected_price_linear_kzt=round(expected_linear, 2),
        price_assessment=assessment,
        total_observations=len(prior) + 1,
        **observed,
    )
