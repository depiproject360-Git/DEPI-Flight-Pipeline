"""Validate weather coverage and failure handling without making test API calls."""
import importlib.util
import json
import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

PROJECT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('weather_ingestion',PROJECT/'scripts/fetch_airport_weather.py')
weather=importlib.util.module_from_spec(spec);spec.loader.exec_module(weather)


class WeatherContractTests(TestCase):
    def payload(self,missing=False):
        return {'daily_units':{'precipitation_sum':'mm','wind_speed_10m_max':'km/h'},
                'daily':{'time':['2026-11-01','2026-11-02','2026-11-03','2026-11-04'],
                         'temperature_2m_mean':[None if missing else 25]*4,
                         'precipitation_sum':[0]*4,'wind_speed_10m_max':[10]*4,'weather_code':[1]*4}}

    def test_complete_airport_date_grid_and_provenance(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(weather,'request_json',return_value=self.payload()) as request:
            rows=weather.fetch(PROJECT/'data',Path(directory))
            self.assertEqual(len(rows),16);self.assertEqual(request.call_count,4)
            self.assertEqual(len({(r['airport_code'],r['calendar_date']) for r in rows}),16)
            self.assertTrue((Path(directory)/'weather_provenance.json').exists())

    def test_null_weather_fails_without_export(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(weather,'request_json',return_value=self.payload(True)):
            with self.assertRaises(ValueError):weather.fetch(PROJECT/'data',Path(directory))
            self.assertFalse((Path(directory)/'weather_external.csv').exists())

    def test_replay_preserves_acquisition_time_without_network(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory)/'source', Path(directory)/'target'
            with patch.object(weather,'request_json',return_value=self.payload()):
                weather.fetch(PROJECT/'data',source)
            provenance = source/'weather_provenance.json'
            original = json.loads(provenance.read_text())
            with patch.object(weather,'request_json',side_effect=AssertionError('Unexpected network')):
                rows = weather.fetch(PROJECT/'data',target,provenance)
            self.assertEqual(len(rows),16)
            self.assertEqual(rows[0]['fetched_at'],original['fetched_at'])
            original['requests'][0]['request_url'] += '&changed=true'
            provenance.write_text(json.dumps(original))
            with self.assertRaises(KeyError):
                weather.fetch(PROJECT/'data',Path(directory)/'invalid',provenance)
            self.assertFalse((Path(directory)/'invalid/weather_external.csv').exists())

    def test_incorrect_units_rejected(self):
        payload=self.payload();payload['daily_units']['wind_speed_10m_max']='mph'
        with tempfile.TemporaryDirectory() as directory, patch.object(weather,'request_json',return_value=payload):
            with self.assertRaises(ValueError):weather.fetch(PROJECT/'data',Path(directory))


if __name__=='__main__':main()
