import csv
from datetime import timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from test_data_quality_audit import NOW, DEP, ROUTES, current, legacy
from tools.dataset_export import export_dataset
from tools.ml_features import FEATURES, examples, load_export, prepare, split_examples


class MLFeatureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.input = Path(tmp.name)/'export'
        self.output = Path(tmp.name)/'features'

    def quote(self, i, day, amount, **kwargs):
        at = NOW-timedelta(days=12-day)
        return current(i, collected_at=at, source_found_at=at, last_seen_at=at,
                       days_before_departure=(DEP-at.date()).days,
                       price_kzt=Decimal(amount), **kwargs)

    def export(self, rows, schema='current'):
        return export_dataset(routes=ROUTES, snapshots=rows, schema=schema,
                              as_of=NOW, dataset_id='fixture', output_dir=self.input)

    def read(self, name):
        with (self.output/name).open(newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def test_empty_verified_export(self):
        self.export([legacy()], 'legacy')
        result = prepare(self.input, self.output)
        self.assertEqual(result['status'], 'insufficient_data')
        self.assertEqual(result['examples'], 0)
        self.assertEqual(result['split_counts'], dict(train=0, validation=0, test=0))
        for name in result['files']:
            self.assertEqual(self.read(name), [])

    def test_lags_and_target(self):
        self.export([self.quote(i+1, i, p) for i,p in enumerate(['10000','12000','15000','14000'])])
        prepare(self.input, self.output)
        a,b,c = self.read('examples.csv')
        self.assertEqual(a['previous_price_kzt'], '')
        self.assertEqual(b['price_change_kzt'], '2000.00')
        self.assertEqual(Decimal(b['price_change_pct']), Decimal(20))
        self.assertEqual(c['prior_median_kzt'], '11000.00')
        self.assertEqual(c['prior_count'], '2')
        self.assertEqual(c['next_price_kzt'], '14000.00')
        self.assertEqual(c['target_gap_hours'], '24.0')

    def test_series_isolation(self):
        self.export([self.quote(1,0,'10000'), self.quote(2,1,'12000',provider='other'),
                     self.quote(3,2,'15000'), self.quote(4,3,'18000',transfers=1)])
        prepare(self.input,self.output)
        rows=self.read('examples.csv')
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['next_price_kzt'],'15000.00')
        self.assertEqual(rows[0]['target_gap_hours'],'48.0')

    def test_simultaneous_and_nonadvancing_source(self):
        first = self.quote(1,0,'10000')
        self.export([first,self.quote(2,0,'9000'),self.quote(3,1,'13000'),self.quote(4,2,'14000')])
        m, rows=load_export(self.input)
        # A distinct offer with the same older source time is not a new source event.
        rows[2]['source_found_at_utc']=rows[0]['source_found_at_utc']
        result,_,excluded=examples(m,rows)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['current_price_kzt'],Decimal('9000'))
        self.assertEqual(result[0]['next_price_kzt'],Decimal('14000'))
        self.assertEqual(excluded['nonadvancing_source'],1)
        self.assertEqual(excluded['simultaneous_other_offers'],1)

    def test_split_discards_crossing_labels(self):
        self.export([self.quote(i+1,i,str(10000+i)) for i in range(10)])
        result=prepare(self.input,self.output)
        self.assertEqual(result['split_counts'],dict(train=5,validation=1,test=1))
        self.assertEqual(result['dropped_cross_boundary'],2)
        for name in ('train','validation','test'):
            rows=self.read(name+'.csv')
            self.assertTrue(all(r['feature_at_utc']<r['target_at_utc'] for r in rows))
        self.assertLess(max(r['target_at_utc'] for r in self.read('train.csv')),
                        min(r['feature_at_utc'] for r in self.read('validation.csv')))
        self.assertLess(max(r['target_at_utc'] for r in self.read('validation.csv')),
                        min(r['feature_at_utc'] for r in self.read('test.csv')))

    def test_future_and_export_metadata_not_features(self):
        self.export([self.quote(i+1,i,str(10000+i)) for i in range(4)])
        m, rows=load_export(self.input)
        baseline,_,_=examples(m,rows)
        rows[-1]['price_kzt']='90000.00'
        rows[0]['seen_count_as_of_export']='99999'
        rows[0]['last_seen_at_utc_as_of_export']='2099-01-01T00:00:00Z'
        changed,_,_=examples(m,rows)
        self.assertEqual([{k:r[k] for k in FEATURES} for r in baseline],
                         [{k:r[k] for k in FEATURES} for r in changed])
        self.assertNotEqual(baseline[-1]['next_price_kzt'],changed[-1]['next_price_kzt'])
        self.assertFalse(any(k.startswith('target') or 'as_of_export' in k for k in FEATURES))

    def test_invalid_candidate(self):
        self.export([self.quote(1,0,'10000')])
        m,rows=load_export(self.input)
        rows[0]['source_found_at_utc']='2099-01-01T00:00:00Z'
        with self.assertRaises(ValueError):
            examples(m,rows)

    def test_checksum_and_no_overwrite(self):
        self.export([self.quote(1,0,'10000')])
        result=prepare(self.input,self.output)
        for name,info in result['files'].items():
            self.assertEqual(hashlib.sha256((self.output/name).read_bytes()).hexdigest(),info['sha256'])
        with self.assertRaises(FileExistsError):
            prepare(self.input,self.output)
        with (self.input/'observations.csv').open('a') as f:
            f.write('bad\n')
        with self.assertRaises(ValueError):
            prepare(self.input,self.output.parent/'other')

    def test_insufficient_days(self):
        self.export([self.quote(1,0,'10000'),self.quote(2,1,'12000')])
        result=prepare(self.input,self.output)
        self.assertEqual(result['examples'],1)
        self.assertEqual(result['dropped_cross_boundary'],1)
        self.assertIsNone(result['cutoffs'])
        self.assertFalse(result['ml_ready'])
