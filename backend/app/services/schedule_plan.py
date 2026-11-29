from datetime import date, timedelta

ROLLING_HORIZONS_DAYS = (1, 3, 7, 14, 21, 30)

# High-traffic Kazakhstan domestic routes monitored on both Tier 1 and live Tier 2
ANCHOR_ROUTE_PAIRS = (
    ("ALA", "NQZ"),
    ("NQZ", "ALA"),
    ("ALA", "CIT"),
    ("ALA", "SCO"),
)


def build_fixed_cohort_dates(today: date, weeks_ahead: int = 5) -> list[date]:
    """Return upcoming Mondays and Fridays strictly after `today`.

    Polling the same calendar departure dates every day produces true
    longitudinal price curves from D-35 down to D-1 instead of single-point horizons.
    """
    if weeks_ahead <= 0:
        return []
    cohorts: list[date] = []
    for offset in range(1, weeks_ahead * 7 + 1):
        candidate = today + timedelta(days=offset)
        if candidate.weekday() in (0, 4):
            cohorts.append(candidate)
    return cohorts


def build_target_dates(
    today: date,
    include_rolling: bool = True,
    weeks_ahead: int = 5,
) -> list[date]:
    """Return sorted unique target departure dates combining fixed cohorts and rolling horizons."""
    dates = set(build_fixed_cohort_dates(today, weeks_ahead=weeks_ahead))
    if include_rolling:
        for days in ROLLING_HORIZONS_DAYS:
            dates.add(today + timedelta(days=days))
    return sorted(dates)


def build_month_keys(today: date, months: int = 2) -> list[str]:
    """Return YYYY-MM strings starting from `today`'s month."""
    if months <= 0:
        return []
    keys: list[str] = []
    year = today.year
    month = today.month
    for _ in range(months):
        keys.append(f"{year:04d}-{month:02d}")
        month += 1
        if month > 12:
            month = 1
            year += 1
    return keys
