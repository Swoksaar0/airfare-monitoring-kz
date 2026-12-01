from datetime import date
import statistics
from sqlalchemy.orm import Session
from app.models import Route, PriceSnapshot, utcnow_naive
from app.schemas import RouteAnalyticsOut
from app.services.collector import _source_time_is_fresh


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
    return slope * target_x + intercept


def evaluate_route_price(db: Session, route_id: int, dep_date: date) -> RouteAnalyticsOut:
    route = db.query(Route).filter_by(id=route_id).first()
    observations = (
        db.query(PriceSnapshot)
        .filter_by(route_id=route_id, departure_date=dep_date, is_demo=False)
        .order_by(PriceSnapshot.collected_at.asc(), PriceSnapshot.id.asc())
        .all()
    )

    now = utcnow_naive()
    snapshots = [
        s for s in observations
        if s.is_fresh and _source_time_is_fresh(s.source_found_at, now)
    ]
    observed = {}
    if observations:
        latest = observations[-1]
        prior = [float(s.price_kzt) for s in observations[:-1]]
        observed = {
            "latest_observed_price_kzt": round(float(latest.price_kzt), 2),
            "latest_observed_at": latest.collected_at,
            "latest_observed_provider": latest.provider,
            "latest_observed_is_fresh": latest.is_fresh and _source_time_is_fresh(latest.source_found_at, now),
            "observed_historical_median_kzt": round(float(statistics.median(prior)), 2) if prior else None,
            "observed_total_observations": len(observations),
        }

    if not snapshots:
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

    prices = [float(s.price_kzt) for s in snapshots]
    current_price = prices[-1]
    prior_prices = prices[:-1]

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
    median_price = float(statistics.median(prior_prices))

    expected_linear = median_price
    if len(prior_prices) >= 2:
        x_days = [float(s.days_before_departure) for s in snapshots[:-1]]
        target_days = float(snapshots[-1].days_before_departure)
        expected_linear = float(_calculate_linear_prediction(x_days, prior_prices, target_days))

    if current_price <= median_price * 0.92:
        assessment = "LOW"
    elif current_price >= median_price * 1.08:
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
        total_observations=len(snapshots),
        **observed,
    )
