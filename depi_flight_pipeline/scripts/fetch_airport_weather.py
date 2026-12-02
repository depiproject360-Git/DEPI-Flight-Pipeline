"""Fetch attributed daily reanalysis weather for the reference flight dates.

Python standard library only. Fail closed: no fabricated offline fallback.
"""
import argparse
import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DAILY = ('temperature_2m_mean', 'precipitation_sum', 'wind_speed_10m_max', 'weather_code')


def request_json(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'DEPI-Flight-Educational/1.0'}), timeout=60) as response:
                return json.load(response)
        except (OSError, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch(data_dir, output, replay_provenance=None):
    saved = None
    if replay_provenance:
        saved = json.loads(Path(replay_provenance).read_text(encoding='utf-8'))
        datetime.fromisoformat(saved['fetched_at'])
        responses = {item['request_url']: item['response'] for item in saved['requests']}
        if len(responses) != len(saved['requests']):
            raise ValueError('Duplicate weather provenance URLs')
    with (data_dir / 'flight.csv').open(encoding='utf-8-sig', newline='') as stream:
        flights = list(csv.DictReader(stream))
    with (data_dir / 'airport.csv').open(encoding='utf-8-sig', newline='') as stream:
        airports = list(csv.DictReader(stream))
    dates = sorted({row['scheduled_departure_time'][:10] for row in flights})
    records, provenance = [], []
    fetched_at = saved['fetched_at'] if saved else datetime.now(timezone.utc).isoformat()
    for airport in airports:
        query = dict(latitude=airport['latitude'], longitude=airport['longitude'],
                     start_date=dates[0], end_date=dates[-1], daily=','.join(DAILY),
                     timezone='Africa/Cairo', wind_speed_unit='kmh', models='era5')
        url = 'https://archive-api.open-meteo.com/v1/archive?' + urlencode(query)
        # Explicit replay only: missing/mismatched URLs fail without fallback.
        payload = responses[url] if saved else request_json(url)
        daily = payload['daily']
        units = payload['daily_units']
        if units.get('precipitation_sum') != 'mm' or units.get('wind_speed_10m_max') != 'km/h':
            raise ValueError(f'Unexpected weather units: {units}')
        for i, date in enumerate(daily['time']):
            if date not in dates:
                continue
            values = [daily[field][i] for field in DAILY]
            if any(value is None for value in values):
                raise ValueError(f'Missing external weather: {airport["airport_code"]} {date}')
            records.append(dict(airport_code=airport['airport_code'], calendar_date=date,
                                temperature_c=values[0], precipitation_mm=values[1],
                                wind_speed_kph=values[2], weather_code=int(values[3]),
                                weather_source='Open-Meteo ERA5 daily reanalysis', fetched_at=fetched_at))
        provenance.append(dict(airport_code=airport['airport_code'], request_url=url,
                               response=payload))
    expected = len(airports) * len(dates)
    if len(records) != expected or len({(r['airport_code'], r['calendar_date']) for r in records}) != expected:
        raise ValueError(f'Weather coverage mismatch: {len(records)} != {expected}')
    output.mkdir(parents=True, exist_ok=True)
    target = output / 'weather_external.csv'
    staging = output / 'weather_external.csv.tmp'
    with staging.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader(); writer.writerows(records)
    os.replace(staging, target)
    (output / 'weather_provenance.json').write_text(json.dumps(dict(
        fetched_at=fetched_at, attribution='Weather data by Open-Meteo and ERA5 / Copernicus',
        documentation='https://open-meteo.com/en/docs/historical-weather-api',
        processing_mode='recorded_response_replay' if saved else 'live_request',
        processed_at=datetime.now(timezone.utc).isoformat(),
        rows=len(records), requests=provenance), indent=2), encoding='utf-8')
    mode = 'Replayed recorded' if saved else 'Fetched'
    print(f'{mode} {len(records)} real daily weather records -> {target}; original fetched_at={fetched_at}', flush=True)
    return records


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', type=Path, default=Path('/opt/airflow/reference'))
    parser.add_argument('--output-dir', type=Path, default=Path('/opt/airflow/exports'))
    parser.add_argument('--replay-provenance', type=Path, default=os.environ.get('WEATHER_REPLAY_PROVENANCE') or None)
    args = parser.parse_args()
    fetch(args.data_dir, args.output_dir, args.replay_provenance)
