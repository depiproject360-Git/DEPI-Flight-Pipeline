"""Validate international routes, local clocks and deterministic lifecycle counts."""
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import unittest
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result)
    return result


catalog=module('global_catalog',ROOT/'scripts/build_global_catalog.py')
scale=module('global_scale',ROOT/'spark_apps/build_global_dataset.py')


class GlobalContractTests(unittest.TestCase):
    def test_routes_have_foreign_keys_and_correct_cross_timezone_duration(self):
        airports={r['airport_code']:r for r in catalog.read(ROOT/'data/global_airports.csv')}
        flights=catalog.read(ROOT/'data/international_flight.csv')
        fares={r['flight_id']:r for r in catalog.read(ROOT/'data/international_fares.csv')}
        self.assertEqual(len(flights),104)
        self.assertEqual(len({r['country'] for r in airports.values()}),20)
        self.assertEqual(len({r['flight_id'] for r in flights}),len(flights))
        for f in flights:
            a,b=airports[f['origin_airport_code']],airports[f['destination_airport_code']]
            self.assertNotEqual(a['airport_code'],b['airport_code'])
            self.assertNotIn('Egypt',(a['country'],b['country']))
            dep=datetime.fromisoformat(f['scheduled_departure_time']).replace(tzinfo=ZoneInfo(a['timezone'])).astimezone(timezone.utc)
            arr=datetime.fromisoformat(f['scheduled_arrival_time']).replace(tzinfo=ZoneInfo(b['timezone'])).astimezone(timezone.utc)
            self.assertEqual((arr-dep).total_seconds()/60,int(fares[f['flight_id']]['duration_minutes']))
            self.assertGreater(int(fares[f['flight_id']]['business_egp']),int(fares[f['flight_id']]['economy_egp']))

    def test_lifecycle_counts_for_partial_cycles_and_five_million(self):
        for n in (1,19,82,99,100,111,10003):
            e=scale.expected_counts(n)
            cancelled=sum(82<=i%100<90 for i in range(n))
            self.assertEqual(e['cancelled'],cancelled)
            self.assertEqual(e['bronze_events'],2*n+2*cancelled+len(range(0,n,20)))
        e=scale.expected_counts(5000000)
        self.assertEqual((e['confirmed'],e['cancelled'],e['bronze_events']),(4100000,400000,11050000))
        with self.assertRaises(ValueError): scale.expected_counts(0)


if __name__=='__main__':unittest.main()
