"""Offline comparison of fixed next-observed-price models; no production deployment."""
import argparse
import csv
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import math
from pathlib import Path
import re
import shutil
import statistics
import sys
import tempfile

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.ml_features import FEATURES, FIELDS, LINEAGE, TARGET, instant, prepare, sha

PARTS = ('train', 'validation', 'test')
CATEGORICAL = FEATURES[:3]
NUMERIC = FEATURES[3:]
MODELS = ('last_price', 'historical_median', 'linear_regression', 'random_forest')
MISSING = {'previous_price_kzt', 'price_change_kzt', 'price_change_pct',
           'prior_median_kzt', 'prior_mean_last_3_kzt'}


def read_rows(folder, manifest, name):
    meta = manifest['files'][name+'.csv']
    path = folder/(name+'.csv')
    if sha(path) != meta['sha256']:
        raise ValueError('Feature checksum mismatch')
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError('Unexpected feature columns')
        rows = list(reader)
    if len(rows) != meta['rows'] or any(None in r or None in r.values() for r in rows):
        raise ValueError('Invalid feature row count or format')
    return rows


def number(value):
    x = float(value)
    if not math.isfinite(x):
        raise ValueError('Non-finite feature')
    return x


def amount(value):
    x = number(value)
    if not .01 <= x <= 10_000_000:
        raise ValueError('Price out of bounds')
    return x


def vector(row):
    result = {}
    for k in CATEGORICAL:
        if not row[k]:
            raise ValueError('Missing category')
        result[k] = row[k]
    for k in NUMERIC:
        if row[k] == '' and k in MISSING:
            continue
        result[k] = number(row[k])
    return result


def load_features(folder):
    folder = Path(folder)
    manifest = json.loads((folder/'feature_manifest.json').read_text(encoding='utf-8'))
    if (manifest['format_version'] != 1 or manifest['feature_columns'] != FEATURES
            or manifest['lineage_columns'] != LINEAGE or manifest['target_column'] != TARGET
            or manifest['status'] not in ('insufficient_data', 'experimental_split_available')):
        raise ValueError('Unsupported feature manifest')
    all_rows = read_rows(folder, manifest, 'examples')
    if len(all_rows) != manifest['examples']:
        raise ValueError('Examples count mismatch')
    def identity(r):
        return r['feature_identity']
    rows_by_id = {identity(r): r for r in all_rows}
    if len(rows_by_id) != len(all_rows):
        raise ValueError('Duplicate example identity')
    cuts = manifest['cutoffs']
    if cuts is not None:
        val, test = [date.fromisoformat(cuts[k]) for k in ('validation_start_utc_date', 'test_start_utc_date')]
        if val >= test:
            raise ValueError('Invalid temporal cutoffs')
        def partition(t):
            return 'train' if t.date() < val else 'validation' if t.date() < test else 'test'
    else:
        def partition(t):
            return None
    expected = {p: {} for p in PARTS}
    dropped = 0
    for r in all_rows:
        a, b = instant(r['feature_at_utc']), instant(r['target_at_utc'])
        sa, sb = instant(r['feature_source_at_utc']), instant(r['target_source_at_utc'])
        if (r['dataset_id'] != manifest['dataset_id'] or not sa <= a < b or not sa < sb <= b
                or not all(re.fullmatch(r'[0-9a-f]{64}', r[k]) for k in ('feature_identity','target_identity'))
                or r['feature_identity'] == r['target_identity']
                or date.fromisoformat(r['departure_date']) < b.date()):
            raise ValueError('Invalid temporal lineage')
        amount(r[TARGET]); amount(r['current_price_kzt'])
        if r['prior_median_kzt']:
            amount(r['prior_median_kzt'])
        vector(r)
        part = partition(a)
        if part is None or part != partition(b):
            dropped += 1
        else:
            expected[part][identity(r)] = r
    splits = {p: read_rows(folder, manifest, p) for p in PARTS}
    for p, rows in splits.items():
        actual = {identity(r): r for r in rows}
        if len(actual) != len(rows) or actual != expected[p] or len(rows) != manifest['split_counts'][p]:
            raise ValueError('Split differs from chronological examples')
    if dropped != manifest['dropped_cross_boundary']:
        raise ValueError('Boundary exclusion count mismatch')
    return manifest, splits


def metrics(actual, predicted):
    if not actual or len(actual) != len(predicted):
        raise ValueError('Invalid evaluation arrays')
    errors = [p-y for y,p in zip(actual, predicted)]
    return {'n': len(actual), 'mae_kzt': statistics.mean(abs(e) for e in errors),
            'rmse_kzt': math.sqrt(statistics.mean(e*e for e in errors)),
            'mean_error_kzt': statistics.mean(errors),
            'mape_pct': statistics.mean(abs(e)/y*100 for y,e in zip(actual, errors))}


def bounded(values):
    values = [number(v) for v in values]
    clipped = [min(10_000_000, max(.01, v)) for v in values]
    return clipped, sum(a != b for a,b in zip(values, clipped))


def evaluate_models(splits):
    import sklearn
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.linear_model import LinearRegression
    from sklearn.ensemble import RandomForestRegressor
    from sklearn.pipeline import make_pipeline
    # Missing historical numbers are represented by zero plus a missing indicator.
    def x(rows):
        result = []
        for row in rows:
            v = vector(row)
            for k in MISSING:
                v[k+'_missing'] = int(k not in v)
                v.setdefault(k, 0.)
            result.append(v)
        return result
    def y(rows):
        return [amount(r[TARGET]) for r in rows]
    train = splits['train']
    estimators = {
        'linear_regression': make_pipeline(DictVectorizer(sparse=False), LinearRegression()),
        'random_forest': make_pipeline(DictVectorizer(sparse=False), RandomForestRegressor(
            n_estimators=100, max_depth=12, min_samples_leaf=2, random_state=42, n_jobs=1)),
    }
    for estimator in estimators.values():
        estimator.fit(x(train), y(train))
    def predict(name, rows):
        if name == 'last_price':
            values = [amount(r['current_price_kzt']) for r in rows]
        elif name == 'historical_median':
            values = [amount(r['prior_median_kzt'] or r['current_price_kzt']) for r in rows]
        else:
            values = estimators[name].predict(x(rows))
        pred, clipped = bounded(values)
        return dict(metrics(y(rows), pred), clipped_predictions=clipped), pred
    validation = {name: predict(name, splits['validation'])[0] for name in MODELS}
    selected = min(MODELS, key=lambda n: (validation[n]['mae_kzt'], MODELS.index(n)))
    test, predictions = predict(selected, splits['test'])
    # Predeclared baseline on the untouched test partition is a reference, not a selection rule.
    reference, _ = predict('last_price', splits['test'])
    return {'validation': validation, 'selected_model': selected, 'test_selected': test,
            'test_last_price_reference': reference, 'sklearn_version': sklearn.__version__,
            'random_state': 42, 'selection_rule': 'Lowest validation MAE; ties follow fixed model order.',
            'training_policy': 'Train only; no refit on validation or test.'}, predictions


def evaluate(input_dir, output_dir, *, synthetic=False):
    output_dir = Path(output_dir)
    if output_dir.exists():
        raise FileExistsError('Evaluation output already exists')
    manifest, splits = load_features(input_dir)
    counts = {p: len(splits[p]) for p in PARTS}
    sufficient = (manifest['status'] == 'experimental_split_available'
                  and manifest['collection_days'] >= 30 and sum(counts.values()) >= 100
                  and all(counts.values()))
    result = dict(format_version=1, status='evaluated' if sufficient else 'insufficient_data',
                  dataset_id=manifest['dataset_id'], synthetic=synthetic,
                  input_manifest_sha256=sha(Path(input_dir)/'feature_manifest.json'),
                  split_counts=counts, production_ready=False,
                  note='Rolling next-observed-offer evaluation; not a fixed-horizon or same-ticket forecast. Synthetic metrics are not evidence of real-world accuracy. The 30-day/100-pair gate is provisional.')
    predictions = []
    if sufficient:
        details, predictions = evaluate_models(splits)
        result.update(details)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.evaluation-', dir=output_dir.parent))
    try:
        if sufficient:
            path = temp/'test_predictions.csv'
            with path.open('w', encoding='utf-8', newline='') as f:
                w = csv.writer(f, lineterminator='\n')
                w.writerow(['feature_identity','target_identity','actual_kzt','predicted_kzt'])
                for row, prediction in zip(splits['test'], predictions):
                    w.writerow([row['feature_identity'], row['target_identity'], row[TARGET], prediction])
            result['prediction_file'] = {'rows': len(predictions), 'sha256': sha(path)}
        (temp/'evaluation_report.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n', encoding='utf-8')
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


def synthetic_demo(output_dir):
    from tools.dataset_export import export_dataset
    start = datetime(2026, 10, 1, 9)
    routes = [dict(id=i+1, origin_iata=a, destination_iata=b, is_active=True)
              for i,(a,b) in enumerate([('ALA','NQZ'),('NQZ','ALA'),('ALA','SCO'),('NQZ','CIT')])]
    rows = []
    for route in routes:
        for d in range(36):
            at = start+timedelta(days=d)
            dep = date(2026, 11, 20)
            i = len(rows)+1
            value = Decimal(19000+route['id']*3500+d*230+(d%7)*700)
            rows.append(dict(id=i, route_id=route['id'], departure_date=dep, collected_at=at,
                source_found_at=at, is_fresh=True, days_before_departure=(dep-at.date()).days,
                currency='KZT', observation_key=f'{i:064x}', airline_code='KC', flight_number='1',
                transfers=0, price_kzt=value, provider='travelpayouts', is_demo=False,
                is_cached=True, seen_count=1, last_seen_at=at, collection_run_id=None,
                flight_departure_at=None))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        export_dataset(routes=routes, snapshots=rows, schema='current', as_of=start+timedelta(days=36),
                       dataset_id='synthetic-ml-demo', output_dir=folder/'export')
        prepare(folder/'export', folder/'features')
        return evaluate(folder/'features', output_dir, synthetic=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--input-dir', type=Path)
    source.add_argument('--synthetic-demo', action='store_true')
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = synthetic_demo(args.output_dir) if args.synthetic_demo else evaluate(args.input_dir, args.output_dir)
    except ImportError:
        print('ML dependencies missing: install requirements-ml.txt.', file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, csv.Error):
        print('Evaluation failed: check feature integrity, temporal split and output path.', file=sys.stderr)
        return 2
    print(json.dumps(result, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
