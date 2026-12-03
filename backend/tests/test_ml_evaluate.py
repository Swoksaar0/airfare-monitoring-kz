import csv
from pathlib import Path
import tempfile
import unittest
import json
import importlib.util

from test_data_quality_audit import NOW, ROUTES, legacy
from tools.dataset_export import export_dataset
from tools.ml_features import prepare, sha, FIELDS
from tools.ml_evaluate import bounded, evaluate, load_features, metrics, synthetic_demo, vector


class MLEvaluationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def empty(self):
        export_dataset(routes=ROUTES, snapshots=[legacy()], schema='legacy', as_of=NOW,
                       dataset_id='fixture', output_dir=self.root/'export')
        prepare(self.root/'export', self.root/'features')
        return self.root/'features'

    def test_metrics(self):
        r = metrics([100., 200.], [110., 180.])
        self.assertEqual(r['mae_kzt'], 15)
        self.assertAlmostEqual(r['rmse_kzt'], 250**.5)
        self.assertEqual(r['mean_error_kzt'], -5)
        self.assertEqual(r['mape_pct'], 10)

    def test_price_bounds(self):
        self.assertEqual(bounded([-1, 30, 10000001]), ([.01, 30, 10000000], 2))
        with self.assertRaises(ValueError):
            bounded([float('nan')])

    def test_empty_no_model_fit(self):
        from unittest.mock import patch
        folder = self.empty()
        with patch('tools.ml_evaluate.evaluate_models', side_effect=AssertionError('Must not fit')):
            report = evaluate(folder, self.root/'eval')
        self.assertEqual(report['status'], 'insufficient_data')
        self.assertNotIn('validation', report)
        self.assertFalse((self.root/'eval'/'test_predictions.csv').exists())
        with self.assertRaises(FileExistsError):
            evaluate(folder, self.root/'eval')

    def test_checksum_rejected(self):
        folder = self.empty()
        with (folder/'test.csv').open('a') as f:
            f.write('invalid\n')
        with self.assertRaises(ValueError):
            load_features(folder)

    def test_manifest_feature_whitelist(self):
        folder = self.empty()
        path = folder/'feature_manifest.json'
        data = json.loads(path.read_text())
        data['feature_columns'].append('next_price_kzt')
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            load_features(folder)

    def test_cross_boundary_rejected_even_with_updated_checksum(self):
        folder = self.empty()
        path = folder/'feature_manifest.json'
        data = json.loads(path.read_text())
        data['cutoffs'] = {'validation_start_utc_date':'2026-12-02','test_start_utc_date':'2026-12-03'}
        row = dict.fromkeys(FIELDS, '')
        row.update(dataset_id='fixture', departure_date='2026-12-13',
                   feature_at_utc='2026-12-01T10:00:00Z', feature_source_at_utc='2026-12-01T09:00:00Z',
                   feature_identity='a'*64, target_at_utc='2026-12-02T10:00:00Z',
                   target_source_at_utc='2026-12-02T09:00:00Z', target_identity='b'*64,
                   target_gap_hours='24', origin_iata='ALA', destination_iata='NQZ', provider='travelpayouts',
                   transfers='0', days_before_departure='12', departure_weekday='6', departure_month='12',
                   collection_weekday='1', current_price_kzt='20000', prior_count='0', next_price_kzt='21000')
        self.assertNotIn('next_price_kzt', vector(row))
        self.assertNotIn('target_gap_hours', vector(row))
        for name in ('examples','train'):
            p = folder/(name+'.csv')
            with p.open('w', encoding='utf-8', newline='') as f:
                w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); w.writerow(row)
            data['files'][p.name] = {'rows':1,'sha256':sha(p)}
        data['examples'] = 1
        data['split_counts']['train'] = 1
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'Split differs'):
            load_features(folder)

    @unittest.skipUnless(importlib.util.find_spec('sklearn'), 'Optional ML dependencies not installed')
    def test_synthetic_end_to_end(self):
        out = self.root/'synthetic'
        report = synthetic_demo(out)
        self.assertEqual(report['status'], 'evaluated')
        self.assertTrue(report['synthetic'])
        self.assertFalse(report['production_ready'])
        self.assertEqual(report['split_counts'], dict(train=80, validation=24, test=28))
        self.assertEqual(len(report['validation']), 4)
        self.assertEqual(report['selected_model'], min(report['validation'], key=lambda n: report['validation'][n]['mae_kzt']))
        self.assertEqual(report['test_selected']['n'], 28)
        self.assertEqual(report['prediction_file']['sha256'], sha(out/'test_predictions.csv'))
        self.assertEqual(report['prediction_file']['rows'], 28)
        again = synthetic_demo(self.root/'again')
        self.assertEqual(report, again)
