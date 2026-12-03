"""Read-only audit of restored Airfare Monitoring KZ datasets."""
import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import re
import statistics
import sys

from sqlalchemy import MetaData, Table, create_engine, inspect, select, text
from sqlalchemy.engine import make_url


MAX_PRICE = Decimal('10000000.00')
KEY = re.compile(r'[0-9a-f]{64}')
BASE = ('id', 'route_id', 'departure_date', 'collected_at', 'source_found_at',
        'is_fresh', 'days_before_departure', 'currency', 'observation_key',
        'airline_code', 'flight_number', 'transfers')
CURRENT = BASE + ('price_kzt', 'provider', 'is_demo', 'is_cached', 'seen_count',
                  'last_seen_at', 'collection_run_id', 'flight_departure_at')
LEGACY = BASE + ('price_minor_units', 'source', 'source_time_status')
DAILY = ('id', 'route_id', 'departure_date', 'checked_at', 'snapshot_id',
         'outcome', 'is_fresh', 'origin', 'http_status')
ROUTES = ('id', 'origin_iata', 'destination_iata', 'is_active')
RUNS = ('id', 'status', 'started_at', 'finished_at', 'requests_made',
        'snapshots_saved', 'duplicates_skipped', 'empty_responses', 'error_count')


def utc(value):
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    if not isinstance(value, datetime):
        raise ValueError('Invalid timestamp')
    return value.astimezone(timezone.utc).replace(tzinfo=None) if value.tzinfo else value


def day(value):
    if isinstance(value, datetime):
        raise ValueError('Expected calendar date')
    return date.fromisoformat(value) if isinstance(value, str) else value


def price(row, schema):
    try:
        raw = row['price_minor_units'] if schema == 'legacy' else row['price_kzt']
        if isinstance(raw, bool):
            return None
        value = Decimal(str(raw))
        if schema == 'legacy':
            if value != value.to_integral_value():
                return None
            value /= 100
        if not value.is_finite() or not Decimal('0.01') <= value <= MAX_PRICE:
            return None
        if value != value.quantize(Decimal('0.01')):
            return None
        return value
    except (InvalidOperation, TypeError, ValueError, OverflowError):
        return None


def temporal_coverage(series):
    # One date per route/departure/provider; multiple offers on a day are not
    # counted as separate training pairs. Gaps remain gaps, not consecutive days.
    counts = [len(days) for days in series.values()]
    return {'series': len(counts), 'series_with_2_or_more_days': sum(n >= 2 for n in counts),
            'series_with_3_or_more_days': sum(n >= 3 for n in counts),
            'distinct_series_days': sum(counts),
            'adjacent_observed_day_pairs': sum(max(n - 1, 0) for n in counts),
            'consecutive_calendar_day_pairs': sum(
                sum(d + timedelta(days=1) in days for d in days) for days in series.values()),
            'max_days_per_series': max(counts, default=0)}


def analyze(routes, snapshots, *, schema, as_of, freshness_hours=48, daily=None, runs=None):
    if schema not in ('current', 'legacy') or freshness_hours <= 0:
        raise ValueError('Invalid audit settings')
    as_of = utc(as_of)
    limit = timedelta(hours=freshness_hours)
    errors, warnings = Counter(), Counter()
    route_map = {r['id']: r for r in routes}
    route_pairs = Counter((r['origin_iata'], r['destination_iata']) for r in routes)
    errors['duplicate_route_pairs'] = sum(n - 1 for n in route_pairs.values())
    errors['duplicate_route_ids'] = len(routes) - len(route_map)
    keys, ids, known_identities = Counter(), Counter(), Counter()
    providers, timestamps, missing, by_day = Counter(), Counter(), Counter(), Counter()
    route_counts = {r['id']: {'route': f"{r['origin_iata']}-{r['destination_iata']}",
                             'active': r['is_active'] is True, 'rows': 0,
                             'verified_rows': 0, 'departure_dates': set(),
                             'collection_days': set()} for r in routes}
    observed_series, verified_series = defaultdict(set), defaultdict(set)
    daily_series, collector_series = defaultdict(set), defaultdict(set)
    prices, dates, collected_days = [], set(), set()
    row_map, valid_ids, run_ids = {}, set(), {r['id'] for r in runs or []}
    current_count = verified_count = sightings = demo_count = real_count = 0
    for row in snapshots:
        rid, sid = row['route_id'], row['id']
        ids[sid] += 1
        row_map[sid] = row
        key = row['observation_key']
        if key is not None:
            keys[key if schema == 'current' else (rid, row['departure_date'], key)] += 1
        if schema == 'current' and row['is_demo']:
            demo_count += 1
            continue
        real_count += 1
        provider = row['provider'] if schema == 'current' else row['source']
        providers[provider or '(missing)'] += 1
        dep, collected, source = day(row['departure_date']), utc(row['collected_at']), utc(row['source_found_at'])
        amount = price(row, schema)
        valid = True
        for condition, name in ((rid not in route_map, 'orphan_snapshot_route'),
                                (amount is None, 'invalid_price_for_current_contract'),
                                (row['currency'] != 'KZT', 'invalid_currency'),
                                (not provider, 'missing_provider'),
                                (dep is None or collected is None, 'missing_required_date'),
                                (key is not None and not KEY.fullmatch(str(key)), 'invalid_observation_key')):
            if condition:
                errors[name] += 1
                valid = False
        for field in ('airline_code', 'flight_number', 'transfers', 'source_found_at', 'observation_key'):
            if row[field] is None or row[field] == '':
                missing[field] += 1
        transfers = row['transfers']
        if transfers is not None and (type(transfers) is not int or not 0 <= transfers <= 2147483647):
            errors['invalid_transfers'] += 1
            valid = False
        if schema == 'current':
            if transfers is None:
                errors['missing_current_transfers'] += 1
                valid = False
            count, last = row['seen_count'], utc(row['last_seen_at'])
            if type(count) is not int or count < 1:
                errors['invalid_seen_count'] += 1
                valid = False
            else:
                sightings += count
            if last is None or (collected is not None and last < collected) or last > as_of:
                errors['invalid_last_seen_at'] += 1
                valid = False
            if row['collection_run_id'] is not None and row['collection_run_id'] not in run_ids:
                errors['orphan_collection_run'] += 1
                valid = False
            if row['flight_departure_at'] is None:
                missing['flight_departure_at'] += 1
            if provider == 'serpapi_google_flights' and not row['is_cached']:
                warnings['serpapi_uncached_flag_review'] += 1
        if dep is not None and collected is not None:
            dates.add(dep)
            collected_days.add(collected.date())
            by_day[collected.date().isoformat()] += 1
            delta = (dep - collected.date()).days
            if delta < 0 or collected > as_of:
                errors['invalid_collection_chronology'] += 1
                valid = False
            if row['days_before_departure'] != max(delta, 0):
                errors['days_before_departure_mismatch'] += 1
                valid = False
        if source is None:
            state = 'unknown'
        elif collected is None or source > collected:
            state = 'future_or_invalid'
        elif collected - source > limit:
            state = 'stale_at_collection'
        else:
            state = 'within_window_at_collection'
        timestamps[state] += 1
        if state == 'future_or_invalid':
            warnings['future_source_time_review'] += 1
        if row['is_fresh'] and state != 'within_window_at_collection':
            errors['fresh_flag_without_valid_source'] += 1
            valid = False
        if schema == 'legacy' and (row['source_time_status'] == 'known') != (state in ('within_window_at_collection', 'stale_at_collection')):
            warnings['legacy_source_status_review'] += 1
        if rid in route_counts:
            rc = route_counts[rid]
            rc['rows'] += 1
            if dep is not None:
                rc['departure_dates'].add(dep)
            if collected is not None:
                rc['collection_days'].add(collected.date())
        if not valid:
            continue
        valid_ids.add(sid)
        prices.append(amount)
        series_key = (rid, dep, provider)
        observed_series[series_key].add(collected.date())
        if source is not None:
            identity = (series_key, source, amount, row['currency'], row['airline_code'],
                        row['flight_number'], transfers, row.get('flight_departure_at'))
            known_identities[identity] += 1
        if state == 'within_window_at_collection':
            verified_count += 1
            route_counts[rid]['verified_rows'] += 1
            # Use original source day, not the date of a cache replay.
            verified_series[series_key].add(source.date())
            if row['is_fresh'] and as_of - source <= limit and dep >= as_of.date():
                current_count += 1
    errors['duplicate_snapshot_ids'] = sum(n - 1 for n in ids.values())
    errors['duplicate_persisted_keys'] = sum(n - 1 for n in keys.values())
    warnings['repeated_known_source_identity'] = sum(n - 1 for n in known_identities.values())
    warnings['missing_observation_keys'] = missing['observation_key']
    daily_report = None
    if daily is not None:
        outcomes, origins, checks, seen_ids, by_check_day = Counter(), Counter(), Counter(), Counter(), Counter()
        for row in daily:
            rid, sid = row['route_id'], row['snapshot_id']
            dep, checked = day(row['departure_date']), utc(row['checked_at'])
            outcomes[row['outcome']] += 1
            origins[row['origin']] += 1
            seen_ids[row['id']] += 1
            if checked is not None:
                by_check_day[checked.date().isoformat()] += 1
            checks[(rid, dep, checked.date() if checked else None)] += 1
            if rid not in route_map:
                errors['orphan_daily_route'] += 1
            if checked is None or dep is None or checked > as_of or dep < checked.date():
                errors['invalid_daily_chronology'] += 1
                continue
            successful = row['outcome'] in ('stored', 'duplicate')
            if successful != (sid is not None) or successful != (row['is_fresh'] is not None):
                errors['daily_outcome_reference_mismatch'] += 1
                continue
            if not successful:
                continue
            snap = row_map.get(sid)
            if snap is None:
                errors['orphan_daily_snapshot'] += 1
                continue
            if snap['route_id'] != rid or day(snap['departure_date']) != dep:
                errors['daily_snapshot_context_mismatch'] += 1
                continue
            if sid not in valid_ids:
                continue
            sk = (rid, dep, snap['source'])
            daily_series[sk].add(checked.date())
            if row['origin'] == 'collector':
                collector_series[sk].add(checked.date())
        errors['duplicate_daily_ids'] = sum(n - 1 for n in seen_ids.values())
        daily_report = {'rows': len(daily), 'outcomes': dict(outcomes), 'origins': dict(origins),
                        'rows_by_check_day': dict(sorted(by_check_day.items())),
                        'repeated_route_departure_check_day': sum(n - 1 for n in checks.values()),
                        'missing_http_status': sum(r['http_status'] is None for r in daily),
                        'observed_check_coverage_including_backfill': temporal_coverage(daily_series),
                        'observed_check_coverage_collector_only': temporal_coverage(collector_series)}
    run_report = None
    if runs is not None:
        statuses = Counter(r['status'] for r in runs)
        counters = ('requests_made', 'snapshots_saved', 'duplicates_skipped', 'empty_responses', 'error_count')
        for run in runs:
            if any(type(run[k]) is not int or run[k] < 0 for k in counters):
                errors['invalid_collection_run_counters'] += 1
            start, end = utc(run['started_at']), utc(run['finished_at'])
            if start is None or start > as_of or (end is not None and (end < start or end > as_of)):
                errors['invalid_collection_run_chronology'] += 1
        run_report = {'rows': len(runs), 'statuses': dict(statuses),
                      'totals': {k: sum(r[k] for r in runs if type(r[k]) is int) for k in counters}}
    if real_count == 0:
        warnings['empty_market_dataset'] += 1
    if verified_count == 0:
        warnings['no_verified_source_observations'] += 1
    warnings['active_routes_without_market_rows'] = sum(rc['active'] and not rc['rows'] for rc in route_counts.values())
    coverage = []
    for rc in sorted(route_counts.values(), key=lambda r: r['route']):
        rc['departure_dates'] = len(rc['departure_dates'])
        rc['collection_days'] = len(rc['collection_days'])
        coverage.append(rc)
    stats = {'count': len(prices), 'min_kzt': str(min(prices)) if prices else None,
             'max_kzt': str(max(prices)) if prices else None,
             'median_kzt': str(statistics.median(prices)) if prices else None}
    if len(prices) >= 4:
        q1, _, q3 = statistics.quantiles(prices, n=4, method='inclusive')
        iqr = q3 - q1
        lower, upper = q1 - Decimal('1.5') * iqr, q3 + Decimal('1.5') * iqr
        stats['global_iqr_screen'] = {'q1_kzt': str(q1), 'q3_kzt': str(q3),
                                      'outside_fences': sum(p < lower or p > upper for p in prices),
                                      'note': 'Descriptive screen across mixed routes; not evidence of invalid prices.'}
    return {'schema': schema, 'as_of_utc': as_of.isoformat() + 'Z', 'freshness_hours': freshness_hours,
            'status': 'fail' if any(errors.values()) else 'pass_with_warnings' if any(warnings.values()) else 'pass',
            'errors': {k: v for k, v in sorted(errors.items()) if v},
            'warnings': {k: v for k, v in sorted(warnings.items()) if v},
            'snapshots': {'physical_rows': len(snapshots), 'market_rows': real_count, 'demo_rows': demo_count,
                          'valid_market_rows': len(valid_ids), 'reported_sightings': sightings if schema == 'current' else None,
                          'providers': dict(providers), 'source_time_categories': dict(timestamps),
                          'historically_verified_valid_rows': verified_count,
                          'current_eligible_valid_rows': current_count, 'missing_fields': dict(missing),
                          'rows_by_collection_day': dict(sorted(by_day.items())), 'price_stats': stats,
                          'departure_date_count': len(dates), 'collection_day_count': len(collected_days)},
            'routes': coverage, 'daily_observations': daily_report, 'collection_runs': run_report,
            'ml_coverage_proxy': {'observed_snapshot_days': temporal_coverage(observed_series),
                                  'verified_source_days': temporal_coverage(verified_series),
                                  'note': 'Coverage only, not independent fare labels or ML readiness. Same-day offers are collapsed; sightings are not new source observations. Backfill and cache may repeat information.'}}


def load_dataset(conn):
    inspector = inspect(conn)
    tables = set(inspector.get_table_names(schema='public'))
    cols = {c['name'] for c in inspector.get_columns('price_snapshots', schema='public')}
    if set(CURRENT) <= cols and 'collection_runs' in tables and 'price_minor_units' not in cols:
        schema = 'current'
    elif set(LEGACY) <= cols and 'daily_observations' in tables and 'price_kzt' not in cols:
        schema = 'legacy'
    else:
        raise ValueError('Unsupported or mixed dataset schema')

    def read(name, fields):
        table = Table(name, MetaData(), schema='public', autoload_with=conn, resolve_fks=False)
        return [dict(r) for r in conn.execute(select(*(table.c[k] for k in fields))).mappings()]

    return dict(routes=read('routes', ROUTES), snapshots=read('price_snapshots', CURRENT if schema == 'current' else LEGACY),
                schema=schema, daily=read('daily_observations', DAILY) if schema == 'legacy' else None,
                runs=read('collection_runs', RUNS) if schema == 'current' else None)


def read_dataset(conn, as_of, freshness_hours):
    return analyze(**load_dataset(conn), as_of=as_of, freshness_hours=freshness_hours)


def guarded_url(value):
    url = make_url(value)
    if (url.drivername not in ('postgresql', 'postgresql+psycopg2') or url.host != '127.0.0.1'
            or not re.fullmatch(r'airfare_quality_audit_[0-9]+', url.database or '') or url.query):
        raise ValueError('Only dedicated local PostgreSQL audit databases are accepted')
    return url


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--as-of', type=utc, default=None, help='UTC reference instant; default current UTC')
    parser.add_argument('--freshness-hours', type=int, default=48)
    args = parser.parse_args(argv)
    try:
        url = guarded_url(os.environ.get('AIRFARE_AUDIT_DATABASE_URL', ''))
        engine = create_engine(url, hide_parameters=True)
        try:
            with engine.connect() as conn, conn.begin():
                conn.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
                if conn.execute(text('SELECT current_database()')).scalar_one() != url.database:
                    raise ValueError('Wrong audit database')
                if conn.execute(text('SHOW transaction_read_only')).scalar_one() != 'on':
                    raise ValueError('Read-only transaction required')
                report = read_dataset(conn, args.as_of or datetime.now(timezone.utc), args.freshness_hours)
        finally:
            engine.dispose()
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
        print(json.dumps({'status': report['status'], 'schema': report['schema'],
                          'snapshots': report['snapshots']['physical_rows'], 'errors': report['errors'],
                          'warnings': report['warnings']}, ensure_ascii=False))
        return 1 if report['status'] == 'fail' else 0
    except Exception:
        print('Audit failed: check the dedicated database, schema, credentials and output path.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
