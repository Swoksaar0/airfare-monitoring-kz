from datetime import date, datetime, timedelta
from decimal import Decimal
import unittest
from sqlalchemy import Boolean, Column, Date, DateTime, Integer, MetaData, Numeric, String, Table, create_engine, text

from tools.data_quality_audit import RUNS, analyze, guarded_url, price, read_dataset


NOW = datetime(2026, 12, 3, 12)
DEP = date(2026, 12, 13)
ROUTES = [{'id': 1, 'origin_iata': 'ALA', 'destination_iata': 'NQZ', 'is_active': True}]


def current(i=1, **updates):
    collected = NOW - timedelta(days=1)
    row = dict(id=i, route_id=1, departure_date=DEP, collected_at=collected,
               source_found_at=collected, is_fresh=True, days_before_departure=11,
               currency='KZT', observation_key=f'{i:064x}', airline_code='KC',
               flight_number='1', transfers=0, price_kzt=Decimal('20000.00'),
               provider='travelpayouts', is_demo=False, is_cached=True, seen_count=1,
               last_seen_at=collected, collection_run_id=None, flight_departure_at=None)
    row.update(updates)
    return row


def legacy(i=1, **updates):
    row = current(i)
    for key in ('price_kzt', 'provider', 'is_demo', 'is_cached', 'seen_count',
                'last_seen_at', 'collection_run_id', 'flight_departure_at'):
        del row[key]
    row.update(price_minor_units=2000000, source='travelpayouts',
               source_found_at=None, source_time_status='unknown', is_fresh=False)
    row.update(updates)
    return row


def daily(i=1, **updates):
    row = dict(id=i, route_id=1, departure_date=DEP, checked_at=NOW-timedelta(days=1),
               snapshot_id=1, outcome='stored', is_fresh=False, origin='collector', http_status=None)
    row.update(updates)
    return row


class DataQualityAuditTests(unittest.TestCase):
    def report(self, rows, **kwargs):
        return analyze(ROUTES, rows, schema='current', as_of=NOW, **kwargs)

    def test_verified_and_unknown_separate_from_sightings_and_demo(self):
        report = self.report([current(seen_count=10), current(2, source_found_at=None, is_fresh=False),
                              current(3, is_demo=True, seen_count=100)])
        s = report['snapshots']
        self.assertEqual((s['physical_rows'], s['market_rows'], s['demo_rows'], s['reported_sightings']), (3, 2, 1, 11))
        self.assertEqual(s['historically_verified_valid_rows'], 1)
        self.assertEqual(s['current_eligible_valid_rows'], 1)
        self.assertEqual(report['ml_coverage_proxy']['observed_snapshot_days']['distinct_series_days'], 1)

    def test_invalid_freshness_money_key_and_orphan(self):
        report = self.report([current(source_found_at=None, price_kzt='NaN', route_id=999),
                              current(2, observation_key='bad', transfers=True, seen_count=0)])
        self.assertEqual(report['status'], 'fail')
        for k in ('fresh_flag_without_valid_source', 'invalid_price_for_current_contract',
                  'orphan_snapshot_route', 'invalid_observation_key', 'invalid_transfers', 'invalid_seen_count'):
            self.assertEqual(report['errors'][k], 1)

    def test_replayed_source_days_do_not_increase_verified_coverage(self):
        first = current()
        second = current(2, collected_at=NOW, last_seen_at=NOW, days_before_departure=10)
        report = self.report([first, second])
        self.assertEqual(report['warnings']['repeated_known_source_identity'], 1)
        self.assertEqual(report['ml_coverage_proxy']['verified_source_days']['adjacent_observed_day_pairs'], 0)
        self.assertEqual(report['ml_coverage_proxy']['observed_snapshot_days']['consecutive_calendar_day_pairs'], 1)

    def test_stale_source_and_expired_current_are_distinguished(self):
        old = NOW - timedelta(days=5)
        report = self.report([current(collected_at=old, source_found_at=old, last_seen_at=old, days_before_departure=15),
                              current(2, source_found_at=old, is_fresh=False)])
        self.assertEqual(report['snapshots']['historically_verified_valid_rows'], 1)
        self.assertEqual(report['snapshots']['current_eligible_valid_rows'], 0)
        self.assertEqual(report['snapshots']['source_time_categories']['stale_at_collection'], 1)

    def test_legacy_units_and_backfill_not_independent_observations(self):
        report = analyze(ROUTES, [legacy()], schema='legacy', as_of=NOW, daily=[
            daily(origin='backfill'), daily(2, checked_at=NOW, outcome='duplicate')])
        self.assertEqual(report['status'], 'pass_with_warnings')
        self.assertEqual(report['snapshots']['price_stats']['median_kzt'], '20000')
        self.assertEqual(report['daily_observations']['observed_check_coverage_including_backfill']['consecutive_calendar_day_pairs'], 1)
        self.assertEqual(report['daily_observations']['observed_check_coverage_collector_only']['consecutive_calendar_day_pairs'], 0)
        self.assertEqual(report['ml_coverage_proxy']['verified_source_days']['series'], 0)
        self.assertIsNone(price(legacy(price_minor_units='0.1'), 'legacy'))

    def test_legacy_orphan_and_context_mismatch(self):
        report = analyze(ROUTES, [legacy()], schema='legacy', as_of=NOW, daily=[
            daily(snapshot_id=999), daily(2, departure_date=DEP+timedelta(days=1)), daily(3, outcome='error')])
        self.assertEqual(report['errors']['orphan_daily_snapshot'], 1)
        self.assertEqual(report['errors']['daily_snapshot_context_mismatch'], 1)
        self.assertEqual(report['errors']['daily_outcome_reference_mismatch'], 1)

    def test_current_run_reference_and_duplicate_keys(self):
        report = self.report([current(collection_run_id=123), current(2, observation_key=current()['observation_key'])], runs=[])
        self.assertEqual(report['errors']['orphan_collection_run'], 1)
        self.assertEqual(report['errors']['duplicate_persisted_keys'], 1)

    def test_connection_guard(self):
        good = 'postgresql+psycopg2://postgres@127.0.0.1:5432/airfare_quality_audit_123'
        self.assertEqual(guarded_url(good).database, 'airfare_quality_audit_123')
        for bad in (good.replace('127.0.0.1', 'neon.example'), good.replace('airfare_quality_audit_123', 'kz_flights'),
                    good+'?host=neon.example', 'sqlite:///file.db'):
            with self.assertRaises(ValueError):
                guarded_url(bad)

    def test_reflected_current_and_legacy_schemas(self):
        for schema in ('current', 'legacy'):
            with self.subTest(schema=schema):
                engine = create_engine('sqlite:///:memory:')
                with engine.begin() as conn:
                    conn.execute(text("ATTACH DATABASE ':memory:' AS public"))
                    def create(name, row, empty=False):
                        def kind(key, value):
                            if key.endswith('_at'):
                                return DateTime()
                            if key == 'departure_date':
                                return Date()
                            if key.startswith('is_'):
                                return Boolean()
                            if key == 'price_kzt':
                                return Numeric(12, 2)
                            if type(value) is int:
                                return Integer()
                            return String()
                        table = Table(name, MetaData(), *(Column(k, kind(k, v)) for k, v in row.items()), schema='public')
                        table.create(conn)
                        if not empty:
                            conn.execute(table.insert(), row)
                    create('routes', ROUTES[0])
                    if schema == 'current':
                        create('price_snapshots', current())
                        create('collection_runs', dict.fromkeys(RUNS), empty=True)
                    else:
                        create('price_snapshots', legacy())
                        create('daily_observations', daily())
                    report = read_dataset(conn, NOW, 48)
                    self.assertEqual(report['schema'], schema)
                    self.assertEqual(report['snapshots']['valid_market_rows'], 1)
                engine.dispose()

    def test_unknown_schema_rejected(self):
        engine = create_engine('sqlite:///:memory:')
        with engine.connect() as conn:
            conn.execute(text("ATTACH DATABASE ':memory:' AS public"))
            conn.execute(text('CREATE TABLE public.price_snapshots (id INTEGER)'))
            with self.assertRaises(ValueError):
                read_dataset(conn, NOW, 48)
        engine.dispose()


if __name__ == '__main__':
    unittest.main()
