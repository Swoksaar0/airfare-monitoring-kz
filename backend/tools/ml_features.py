"""Prepare chronological next-observation examples from a verified dataset export."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import shutil
import statistics
import sys
import tempfile

FEATURES = ('origin_iata destination_iata provider transfers days_before_departure '
            'departure_weekday departure_month collection_weekday current_price_kzt '
            'previous_price_kzt price_change_kzt price_change_pct prior_median_kzt '
            'prior_mean_last_3_kzt prior_count').split()
LINEAGE = ('dataset_id departure_date feature_at_utc feature_source_at_utc feature_identity '
           'target_at_utc target_source_at_utc target_identity target_gap_hours').split()
TARGET = 'next_price_kzt'
FIELDS = LINEAGE + FEATURES + [TARGET]
NAMES = ('observations.csv', 'verified_observations.csv', 'daily_history.csv')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def instant(value):
    t = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('Missing timestamp offset')
    return t.astimezone(timezone.utc)


def iso(t):
    return t.isoformat().replace('+00:00', 'Z')


def load_export(folder):
    folder = Path(folder)
    manifest = json.loads((folder / 'dataset_manifest.json').read_text(encoding='utf-8'))
    if manifest['format_version'] != 1 or manifest['audit']['status'] not in ('pass', 'pass_with_warnings'):
        raise ValueError('Unsupported or failed export')
    for name, count in zip(NAMES, ('observations', 'verified_candidates', 'daily_checks')):
        meta = manifest['files'][name]
        if sha(folder / name) != meta['sha256'] or meta['rows'] != manifest['counts'][count]:
            raise ValueError('Invalid export checksum or count')
        with (folder / name).open(encoding='utf-8', newline='') as f:
            reader = csv.DictReader(f)
            if len(set(reader.fieldnames or [])) != len(reader.fieldnames or []):
                raise ValueError('Duplicate CSV headers')
            if name == 'verified_observations.csv':
                rows = list(reader)
                actual = len(rows)
            else:
                actual = sum(1 for _ in reader)
        if actual != meta['rows']:
            raise ValueError('Invalid export row count')
    return manifest, rows


def parse_rows(manifest, rows):
    as_of = instant(manifest['as_of_utc'])
    hours = manifest['freshness_hours']
    if type(hours) is not int or hours <= 0:
        raise ValueError('Invalid freshness window')
    seen = set()
    groups = defaultdict(list)
    for row in rows:
        identity = row['source_identity_sha256']
        collected, source = instant(row['collected_at_utc']), instant(row['source_found_at_utc'])
        dep = date.fromisoformat(row['departure_date'])
        amount = Decimal(row['price_kzt'])
        transfers = int(row['transfers'])
        if (row['dataset_id'] != manifest['dataset_id'] or row['schema'] != manifest['schema']
                or row['verified_candidate'] != 'True' or row['verified_exclusion_reason']
                or row['stored_is_fresh'] != 'True' or row['source_time_category'] != 'within_window_at_collection'
                or row['currency'] != 'KZT' or not amount.is_finite() or not Decimal('0.01') <= amount <= 10000000
                or amount != amount.quantize(Decimal('0.01')) or not 0 <= transfers <= 2147483647
                or not source <= collected <= as_of or collected-source > timedelta(hours=hours)
                or dep < collected.date() or not re.fullmatch(r'[0-9a-f]{64}', identity) or identity in seen
                or not all(re.fullmatch(r'[A-Z]{3}', row[k]) for k in ('origin_iata', 'destination_iata'))
                or row['origin_iata'] == row['destination_iata'] or not row['provider']
                or (row['provider'] == 'serpapi_google_flights' and row['stored_is_cached'] != 'True')
                or (manifest['schema'] == 'legacy' and row['legacy_source_time_status'] != 'known')):
            raise ValueError('Invalid verified candidate')
        seen.add(identity)
        key = (row['origin_iata'], row['destination_iata'], dep, row['provider'], transfers)
        groups[key].append((collected, source, amount, identity))
    return groups


def examples(manifest, rows):
    groups = parse_rows(manifest, rows)
    output, counts = [], Counter()
    event_days = set()
    for (origin, dest, dep, provider, transfers), events in sorted(groups.items()):
        by_time = defaultdict(list)
        for event in events:
            by_time[event[0]].append(event)
        ordered, last_source = [], None
        for at, candidates in sorted(by_time.items()):
            # Compare only genuinely later source instants within this series.
            fresh = [e for e in candidates if last_source is None or e[1] > last_source]
            counts['nonadvancing_source'] += len(candidates)-len(fresh)
            if not fresh:
                continue
            # At a shared collection instant use the minimum among available candidates.
            selected = min(fresh, key=lambda e: (e[2], -e[1].timestamp(), e[3]))
            counts['simultaneous_other_offers'] += len(fresh)-1
            last_source = max(e[1] for e in fresh)
            ordered.append(selected)
            event_days.add(at.date())
        past = []
        for i, (at, source, current, identity) in enumerate(ordered[:-1]):
            target_at, target_source, target, target_id = ordered[i+1]
            previous = past[-1] if past else None
            change = current-previous if previous is not None else None
            output.append(dict(dataset_id=manifest['dataset_id'], departure_date=dep.isoformat(),
                feature_at_utc=iso(at), feature_source_at_utc=iso(source), feature_identity=identity,
                target_at_utc=iso(target_at), target_source_at_utc=iso(target_source), target_identity=target_id,
                target_gap_hours=(target_at-at).total_seconds()/3600,
                origin_iata=origin, destination_iata=dest, provider=provider, transfers=transfers,
                days_before_departure=(dep-at.date()).days, departure_weekday=dep.weekday(),
                departure_month=dep.month, collection_weekday=at.weekday(), current_price_kzt=current,
                previous_price_kzt=previous, price_change_kzt=change,
                price_change_pct=(100*change/previous) if previous is not None else None,
                prior_median_kzt=statistics.median(past) if past else None,
                prior_mean_last_3_kzt=statistics.mean(past[-3:]) if past else None,
                prior_count=len(past), next_price_kzt=target))
            past.append(current)
    output.sort(key=lambda r: (instant(r['feature_at_utc']), r['feature_identity']))
    return output, sorted(event_days), dict(counts)


def split_examples(rows, days):
    splits = {k: [] for k in ('train', 'validation', 'test')}
    if len(days) < 3:
        return splits, None, len(rows)
    n = len(days)
    first = min(n-2, max(1, int(n*.6)))
    second = min(n-1, max(first+1, int(n*.8)))
    val_start, test_start = days[first], days[second]
    def partition(d):
        return 'train' if d < val_start else 'validation' if d < test_start else 'test'
    dropped = 0
    for row in rows:
        part = partition(instant(row['feature_at_utc']).date())
        if part != partition(instant(row['target_at_utc']).date()):
            dropped += 1
        else:
            splits[part].append(row)
    return splits, {'validation_start_utc_date': val_start.isoformat(), 'test_start_utc_date': test_start.isoformat()}, dropped


def prepare(input_dir, output_dir):
    manifest, candidates = load_export(input_dir)
    rows, days, exclusions = examples(manifest, candidates)
    splits, cutoffs, dropped = split_examples(rows, days)
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError('Feature output already exists')
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.features-', dir=output_dir.parent))
    try:
        files = {}
        for name, items in [('examples', rows), *splits.items()]:
            path = temp / (name+'.csv')
            with path.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
                w.writeheader()
                w.writerows(items)
            files[path.name] = {'rows': len(items), 'sha256': sha(path)}
        counts = {k: len(v) for k, v in splits.items()}
        sufficient = len(days) >= 30 and sum(counts.values()) >= 100 and all(counts.values())
        result = dict(format_version=1, dataset_id=manifest['dataset_id'],
            input_manifest_sha256=sha(Path(input_dir)/'dataset_manifest.json'),
            status='experimental_split_available' if sufficient else 'insufficient_data',
            ml_ready=False, verified_candidates=len(candidates), collection_days=len(days),
            examples=len(rows), split_counts=counts, dropped_cross_boundary=dropped, cutoffs=cutoffs,
            exclusions=exclusions, feature_columns=FEATURES, lineage_columns=LINEAGE, target_column=TARGET,
            files=files, note='Next observed offer, not a fixed-horizon or same-ticket forecast. Split by UTC collection dates; boundary-crossing targets excluded. Validation/test history is available only up to each feature timestamp (rolling evaluation). Export-time sightings and target metadata are not features. 30 days/100 retained pairs is a provisional experimental gate, not evidence of readiness.')
        (temp/'feature_manifest.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n', encoding='utf-8')
        output_dir.mkdir(exist_ok=False)
        try:
            for path in temp.iterdir():
                path.rename(output_dir/path.name)
        except Exception:
            shutil.rmtree(output_dir)
            raise
        return result
    finally:
        shutil.rmtree(temp)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = prepare(args.input_dir, args.output_dir)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, csv.Error):
        print('Feature preparation failed: check export integrity, schema and output path.', file=sys.stderr)
        return 2
    print(json.dumps({k: result[k] for k in ('status', 'verified_candidates', 'examples', 'split_counts', 'dropped_cross_boundary')}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
