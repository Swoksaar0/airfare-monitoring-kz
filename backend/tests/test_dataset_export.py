import csv
import hashlib
from pathlib import Path
import tempfile
import unittest
from datetime import timedelta
from test_data_quality_audit import NOW, ROUTES, current, legacy, daily
from tools.dataset_export import export_dataset


class DatasetExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / 'export'

    def export(self, rows, schema='current', **kwargs):
        return export_dataset(routes=ROUTES, snapshots=rows, schema=schema, as_of=NOW, dataset_id='test', output_dir=self.out, **kwargs)

    def rows(self, name='observations.csv'):
        with (self.out / name).open(encoding='utf-8', newline='') as f:
            return list(csv.DictReader(f))

    def test_current(self):
        self.assertEqual(self.export([current()])['counts']['verified_candidates'], 1)
        self.assertEqual(self.rows()[0]['price_kzt'], '20000.00')

    def test_legacy(self):
        result = self.export([legacy()], schema='legacy', daily=[daily()])
        self.assertEqual(result['counts'], dict(observations=1, verified_candidates=0, daily_checks=1))
        self.assertEqual(self.rows()[0]['price_kzt'], '20000.00')
        self.assertEqual(self.rows('daily_history.csv')[0]['snapshot_id'], '1')

    def test_unknown(self):
        self.export([current(source_found_at=None, is_fresh=False)])
        self.assertEqual(self.rows()[0]['verified_exclusion_reason'], 'unknown')
        self.assertEqual(self.rows('verified_observations.csv'), [])

    def test_replay(self):
        self.export([current(), current(2, collected_at=NOW, last_seen_at=NOW, days_before_departure=10)])
        self.assertEqual(len(self.rows('verified_observations.csv')), 1)

    def test_demo(self):
        self.assertEqual(self.export([current(is_demo=True)])['counts']['observations'], 0)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.export([current(price_kzt=-1)])
        self.assertFalse(self.out.exists())

    def test_no_overwrite(self):
        self.export([current()])
        with self.assertRaises(FileExistsError):
            self.export([current()])

    def test_checksums(self):
        for name, info in self.export([current()])['files'].items():
            self.assertEqual(hashlib.sha256((self.out/name).read_bytes()).hexdigest(), info['sha256'])

    def test_serpapi(self):
        self.export([current(provider='serpapi_google_flights', is_cached=False)])
        self.assertEqual(self.rows('verified_observations.csv'), [])

    def test_stale(self):
        self.export([current(source_found_at=NOW-timedelta(days=5), is_fresh=False)])
        self.assertEqual(self.rows()[0]['verified_exclusion_reason'], 'stale_at_collection')
