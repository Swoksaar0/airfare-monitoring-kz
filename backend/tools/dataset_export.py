"""Export audited observations from an isolated, read-only PostgreSQL database."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

from sqlalchemy import create_engine, text

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.data_quality_audit import analyze, day, guarded_url, load_dataset, price, utc

OBS = 'dataset_id,schema,snapshot_id,route_id,origin_iata,destination_iata,departure_date,collected_at_utc,source_found_at_utc,price_kzt,currency,provider,airline_code,flight_number,transfers,flight_departure_at_utc,days_before_departure,departure_weekday,departure_month,collection_weekday,observation_key,source_time_category,stored_is_fresh,stored_is_cached,legacy_source_time_status,source_identity_sha256,verified_candidate,verified_exclusion_reason,seen_count_as_of_export,last_seen_at_utc_as_of_export,collection_run_id'.split(',')
DAILY = 'dataset_id,schema,check_id,route_id,origin_iata,destination_iata,departure_date,checked_at_utc,snapshot_id,outcome,origin,http_status,stored_is_fresh'.split(',')


def stamp(value):
    return utc(value).isoformat() + 'Z' if value is not None else None


def write_csv(path, fields, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    return {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'rows': len(rows), 'bytes': path.stat().st_size}


def export_dataset(*, routes, snapshots, schema, daily=None, runs=None, as_of, freshness_hours=48, dataset_id, output_dir):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', dataset_id):
        raise ValueError('Invalid dataset identifier')
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError('Export already exists')
    report = analyze(routes, snapshots, schema=schema, daily=daily, runs=runs, as_of=as_of, freshness_hours=freshness_hours)
    if report['status'] == 'fail':
        raise ValueError('Dataset failed integrity audit')
    route_map = {r['id']: r for r in routes}
    observations, verified, checks = [], [], []
    identities, exclusions = set(), Counter()
    for row in sorted(snapshots, key=lambda r: (utc(r['collected_at']) or datetime.min, r['id'])):
        if schema == 'current' and row['is_demo']:
            continue
        route = route_map[row['route_id']]
        dep, collected, source = day(row['departure_date']), utc(row['collected_at']), utc(row['source_found_at'])
        amount = format(price(row, schema), '.2f')
        provider = row['provider'] if schema == 'current' else row['source']
        if source is None:
            category = 'unknown'
        elif source > collected:
            category = 'future_or_invalid'
        elif collected - source > timedelta(hours=freshness_hours):
            category = 'stale_at_collection'
        else:
            category = 'within_window_at_collection'
        identity = None
        if source is not None:
            parts = [route['origin_iata'], route['destination_iata'], dep.isoformat(), provider, stamp(source), amount, row['currency'], row['airline_code'], row['flight_number'], row['transfers'], stamp(row.get('flight_departure_at'))]
            identity = hashlib.sha256(json.dumps(parts, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
        reason = None
        if category != 'within_window_at_collection':
            reason = category
        elif not row['is_fresh']:
            reason = 'stored_not_fresh'
        elif provider == 'serpapi_google_flights' and not row.get('is_cached'):
            reason = 'serpapi_uncached_flag_review'
        elif schema == 'legacy' and row['source_time_status'] != 'known':
            reason = 'legacy_source_status_review'
        elif identity in identities:
            reason = 'repeated_known_source_identity'
        if reason:
            exclusions[reason] += 1
        else:
            identities.add(identity)
        out = dict(dataset_id=dataset_id, schema=schema, snapshot_id=row['id'], route_id=row['route_id'], origin_iata=route['origin_iata'], destination_iata=route['destination_iata'], departure_date=dep.isoformat(), collected_at_utc=stamp(collected), source_found_at_utc=stamp(source), price_kzt=amount, currency=row['currency'], provider=provider, airline_code=row['airline_code'], flight_number=row['flight_number'], transfers=row['transfers'], flight_departure_at_utc=stamp(row.get('flight_departure_at')), days_before_departure=(dep-collected.date()).days, departure_weekday=dep.weekday(), departure_month=dep.month, collection_weekday=collected.weekday(), observation_key=row['observation_key'], source_time_category=category, stored_is_fresh=row['is_fresh'], stored_is_cached=row.get('is_cached'), legacy_source_time_status=row.get('source_time_status'), source_identity_sha256=identity, verified_candidate=reason is None, verified_exclusion_reason=reason, seen_count_as_of_export=row.get('seen_count'), last_seen_at_utc_as_of_export=stamp(row.get('last_seen_at')), collection_run_id=row.get('collection_run_id'))
        observations.append(out)
        if reason is None:
            verified.append(out)
    for row in sorted(daily or [], key=lambda r: (utc(r['checked_at']), r['id'])):
        route = route_map[row['route_id']]
        checks.append(dict(dataset_id=dataset_id, schema=schema, check_id=row['id'], route_id=row['route_id'], origin_iata=route['origin_iata'], destination_iata=route['destination_iata'], departure_date=day(row['departure_date']).isoformat(), checked_at_utc=stamp(row['checked_at']), snapshot_id=row['snapshot_id'], outcome=row['outcome'], origin=row['origin'], http_status=row['http_status'], stored_is_fresh=row['is_fresh']))
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix='.export-', dir=output_dir.parent))
    try:
        files = {name: write_csv(tmp / name, fields, rows) for name, fields, rows in [('observations.csv', OBS, observations), ('verified_observations.csv', OBS, verified), ('daily_history.csv', DAILY, checks)]}
        manifest = dict(format_version=1, ml_ready=False, daily_history_available=daily is not None, dataset_id=dataset_id, schema=schema, as_of_utc=stamp(as_of), freshness_hours=freshness_hours, counts=dict(observations=len(observations), verified_candidates=len(verified), daily_checks=len(checks)), verified_exclusions=dict(exclusions), files=files, audit=report, note='Verified candidates are not guaranteed live inventory or ML labels. Export-time sightings and last_seen_at may leak future information; do not use them as historical features. Current schema has no daily check table.')
        (tmp / 'dataset_manifest.json').write_text(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False)+'\n', encoding='utf-8')
        output_dir.mkdir(exist_ok=False)
        try:
            for f in tmp.iterdir():
                f.rename(output_dir / f.name)
        except Exception:
            shutil.rmtree(output_dir)
            raise
        return manifest
    finally:
        shutil.rmtree(tmp)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset-id', required=True)
    parser.add_argument('--as-of', type=utc, default=None)
    parser.add_argument('--freshness-hours', type=int, default=48)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        url = guarded_url(os.environ.get('AIRFARE_AUDIT_DATABASE_URL', ''))
        engine = create_engine(url, hide_parameters=True)
        try:
            with engine.connect() as conn, conn.begin():
                conn.execute(text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
                if conn.execute(text('SELECT current_database()')).scalar_one() != url.database or conn.execute(text('SHOW transaction_read_only')).scalar_one() != 'on':
                    raise ValueError('Wrong audit database or transaction mode')
                manifest = export_dataset(**load_dataset(conn), dataset_id=args.dataset_id, as_of=args.as_of or datetime.now(timezone.utc), freshness_hours=args.freshness_hours, output_dir=args.output_dir)
        finally:
            engine.dispose()
        print(json.dumps(manifest['counts']))
        return 0
    except Exception:
        print('Export failed: check audit database, integrity and output path.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
