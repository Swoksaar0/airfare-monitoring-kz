import argparse
from datetime import date
import json
from pathlib import Path
import sys
import time
from typing import Optional

from sqlalchemy import func

from app.config import settings
from app.database import Base, SessionLocal, get_migration_engine
from app.models import CollectionRun, PriceSnapshot, Route
from app.services.collector import (
    collect_prices_for_active_routes,
    run_automated_collection,
    seed_initial_routes,
)
from app.services.schedule_plan import (
    ANCHOR_ROUTE_PAIRS,
    ROLLING_HORIZONS_DAYS,
    build_fixed_cohort_dates,
    build_month_keys,
    build_target_dates,
)


def _format_summary_markdown(result: dict) -> str:
    lines = [
        "## Airfare Collection Summary",
        "",
        f"- **Status:** `{result.get('status')}`",
        f"- **Mode:** `{result.get('mode', 'single')}`",
        f"- **Run ID:** `{result.get('run_id')}`",
        f"- **Requests made:** {result.get('requests_made', 0)}",
        f"- **New snapshots saved:** {result.get('snapshots_saved', 0)}",
        f"- **Duplicates skipped:** {result.get('duplicates_skipped', 0)}",
        f"- **Empty responses:** {result.get('empty_responses', 0)}",
        f"- **Errors:** {result.get('error_count', 0)}",
        f"- **Alerts triggered:** {result.get('alerts_triggered', 0)}",
    ]
    tiers = result.get("tiers") or {}
    if tiers:
        lines.extend(
            [
                "",
                "| Provider | Requests | Saved | Duplicates | Empty | Errors | Note |",
                "| --- | ---: | ---: | ---: | ---: | ---: | --- |",
            ]
        )
        for name, stats in tiers.items():
            note = stats.get("skipped_reason") or "ok"
            lines.append(
                f"| `{name}` | {stats.get('requests', 0)} | {stats.get('saved', 0)} | "
                f"{stats.get('duplicates', 0)} | {stats.get('empty', 0)} | {stats.get('errors', 0)} | {note} |"
            )
    if result.get("status") == "skipped_no_token":
        lines.extend(
            [
                "",
                "> No provider token (`TRAVELPAYOUTS_TOKEN` or `SERPAPI_KEY`) was configured; "
                "no synthetic quotes were generated.",
            ]
        )
    lines.append("")
    return "\n".join(lines)


def cmd_plan() -> dict:
    today = date.today()
    months = build_month_keys(today, months=2 if today.day < 20 else 3)
    cohorts = build_fixed_cohort_dates(today, weeks_ahead=5)
    targets = build_target_dates(today, include_rolling=True, weeks_ahead=5)
    return {
        "today": today.isoformat(),
        "month_keys": months,
        "rolling_horizons_days": list(ROLLING_HORIZONS_DAYS),
        "fixed_cohort_dates": [d.isoformat() for d in cohorts],
        "all_target_dates_count": len(targets),
        "anchor_routes_for_live_tier": [f"{o}->{d}" for o, d in ANCHOR_ROUTE_PAIRS],
        "budgets": {
            "max_requests_per_run": settings.MAX_REQUESTS_PER_RUN,
            "serpapi_max_requests_per_run": settings.SERPAPI_MAX_REQUESTS_PER_RUN,
        },
    }


def cmd_collect(
    mode: str = "hybrid",
    days_ahead: int = 7,
    summary_markdown: Optional[Path] = None,
    force_serpapi: bool = False,
) -> dict:
    Base.metadata.create_all(bind=get_migration_engine())
    with SessionLocal() as db:
        seed_initial_routes(db)
        if mode == "single":
            result = collect_prices_for_active_routes(db, days_ahead=days_ahead)
            result["mode"] = "single"
        else:
            result = run_automated_collection(
                db,
                mode=mode,
                trigger_mode="cli_scheduled",
                force_serpapi=force_serpapi,
            )

    if summary_markdown is not None:
        summary_markdown.write_text(_format_summary_markdown(result), encoding="utf-8")
    return result


def cmd_status() -> dict:
    Base.metadata.create_all(bind=get_migration_engine())
    with SessionLocal() as db:
        routes_count = db.query(func.count(Route.id)).scalar() or 0
        snapshots_count = db.query(func.count(PriceSnapshot.id)).filter_by(is_demo=False).scalar() or 0
        cohort_count = (
            db.query(PriceSnapshot.route_id, PriceSnapshot.departure_date)
            .filter_by(is_demo=False)
            .distinct()
            .count()
        )
        runs = (
            db.query(CollectionRun)
            .order_by(CollectionRun.started_at.desc(), CollectionRun.id.desc())
            .limit(5)
            .all()
        )
        recent_runs = [
            {
                "id": r.id,
                "trigger_mode": r.trigger_mode,
                "provider": r.provider,
                "status": r.status,
                "started_at": r.started_at.isoformat() if r.started_at else None,
                "requests_made": r.requests_made,
                "snapshots_saved": r.snapshots_saved,
                "duplicates_skipped": r.duplicates_skipped,
                "error_count": r.error_count,
            }
            for r in runs
        ]
    return {
        "routes_count": routes_count,
        "snapshots_count": snapshots_count,
        "distinct_route_date_cohorts": cohort_count,
        "recent_runs": recent_runs,
    }


def cmd_daemon(
    interval_hours: float = 12.0,
    mode: str = "hybrid",
    max_runs: Optional[int] = None,
) -> None:
    if interval_hours <= 0:
        raise ValueError("interval_hours must be positive")
    run_number = 0
    try:
        while max_runs is None or run_number < max_runs:
            run_number += 1
            try:
                result = cmd_collect(mode=mode)
                print(json.dumps({"daemon_iteration": run_number, **result}, ensure_ascii=False), flush=True)
            except Exception:
                print(
                    json.dumps(
                        {"daemon_iteration": run_number, "status": "error", "detail": "Collection failed"},
                        ensure_ascii=False,
                    ),
                    file=sys.stderr,
                    flush=True,
                )
            if max_runs is not None and run_number >= max_runs:
                break
            time.sleep(interval_hours * 3600.0)
    except KeyboardInterrupt:
        print("Daemon stopped by user.", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="KZ Domestic Airfare Collector CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("plan", help="Show cohort dates and request budget plan")

    collect_parser = subparsers.add_parser("collect", help="Run one collection cycle")
    collect_parser.add_argument(
        "--mode",
        choices=["hybrid", "travelpayouts", "serpapi", "single"],
        default="hybrid",
        help="Collection strategy (default: hybrid)",
    )
    collect_parser.add_argument(
        "--days-ahead",
        type=int,
        default=7,
        help="Target offset in days when --mode single is used",
    )
    collect_parser.add_argument(
        "--summary-markdown",
        type=Path,
        default=None,
        help="Optional output path for Markdown summary",
    )
    collect_parser.add_argument(
        "--force-serpapi",
        action="store_true",
        default=False,
        help="Allow SerpApi collection even if already collected today (UTC)",
    )

    daemon_parser = subparsers.add_parser("daemon", help="Run collection periodically in a loop")
    daemon_parser.add_argument(
        "--interval-hours",
        type=float,
        default=12.0,
        help="Sleep interval between runs in hours (default: 12.0)",
    )
    daemon_parser.add_argument(
        "--mode",
        choices=["hybrid", "travelpayouts", "serpapi"],
        default="hybrid",
        help="Collection strategy (default: hybrid)",
    )
    daemon_parser.add_argument(
        "--max-runs",
        type=int,
        default=None,
        help="Optional maximum iterations before exit",
    )

    subparsers.add_parser("status", help="Show stored snapshot counts and recent collection runs")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "plan":
        print(json.dumps(cmd_plan(), indent=2, ensure_ascii=False))
        return 0
    if args.command == "collect":
        try:
            result = cmd_collect(
                mode=args.mode,
                days_ahead=args.days_ahead,
                summary_markdown=args.summary_markdown,
                force_serpapi=args.force_serpapi,
            )
        except Exception:
            print(json.dumps({"status": "error", "detail": "Collection failed"}), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 1 if result.get("status") == "failed" else 0
    if args.command == "status":
        try:
            result = cmd_status()
        except Exception:
            print(json.dumps({"status": "error", "detail": "Status unavailable"}), file=sys.stderr)
            return 1
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if args.command == "daemon":
        cmd_daemon(
            interval_hours=args.interval_hours,
            mode=args.mode,
            max_runs=args.max_runs,
        )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
