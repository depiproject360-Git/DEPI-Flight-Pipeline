"""Reproducible fictional international schedules over attributed airport references."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import io
import json
import math
from pathlib import Path
from urllib.request import urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
# Explicit IANA timezones: these are reference locations, not flight schedules.
AIRPORTS = {
 'LHR':('United Kingdom','Europe/London','Europe'), 'CDG':('France','Europe/Paris','Europe'),
 'FRA':('Germany','Europe/Berlin','Europe'), 'AMS':('Netherlands','Europe/Amsterdam','Europe'),
 'MAD':('Spain','Europe/Madrid','Europe'), 'FCO':('Italy','Europe/Rome','Europe'),
 'ZRH':('Switzerland','Europe/Zurich','Europe'), 'VIE':('Austria','Europe/Vienna','Europe'),
 'IST':('Turkey','Europe/Istanbul','Europe'), 'JFK':('United States','America/New_York','North America'),
 'LAX':('United States','America/Los_Angeles','North America'), 'ORD':('United States','America/Chicago','North America'),
 'MIA':('United States','America/New_York','North America'), 'SFO':('United States','America/Los_Angeles','North America'),
 'ATL':('United States','America/New_York','North America'), 'YYZ':('Canada','America/Toronto','North America'),
 'YVR':('Canada','America/Vancouver','North America'), 'MEX':('Mexico','America/Mexico_City','North America'),
 'GRU':('Brazil','America/Sao_Paulo','South America'), 'EZE':('Argentina','America/Argentina/Buenos_Aires','South America'),
 'DXB':('United Arab Emirates','Asia/Dubai','Asia'), 'DEL':('India','Asia/Kolkata','Asia'),
 'HND':('Japan','Asia/Tokyo','Asia'), 'SIN':('Singapore','Asia/Singapore','Asia'),
 'SYD':('Australia','Australia/Sydney','Oceania'), 'JNB':('South Africa','Africa/Johannesburg','Africa'),
}


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


def distance(a, b):
    lat1, lat2 = map(math.radians, (float(a['latitude']), float(b['latitude'])))
    dlat = lat2-lat1
    dlon = math.radians(float(b['longitude'])-float(a['longitude']))
    return round(6371 * 2 * math.asin(min(1, math.sqrt(math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2))))


def build(airports):
    flights, fares = [], []
    for index, origin in enumerate(airports):
        for offset in (1, 5, 11, 17):
            dest = airports[(index+offset) % len(airports)]
            km = distance(origin, dest)
            minutes = max(65, round(50 + km / 850 * 60))
            fid = 2001 + len(flights)
            departure = datetime(2026, 11, 1 + index % 4, 7 + offset % 13, 15,
                                 tzinfo=ZoneInfo(origin['timezone']))
            arrival = (departure.astimezone(timezone.utc)+timedelta(minutes=minutes)).astimezone(ZoneInfo(dest['timezone']))
            delay = (index*7+offset*3) % 76 - 8
            actual = departure+timedelta(minutes=delay)
            flights.append(dict(flight_id=fid, flight_number=f'RH{fid}', carrier_name='Rahhal Global Demo',
                carrier_code='RH', aircraft_type='Synthetic widebody' if km>5000 else 'Synthetic narrowbody',
                origin_airport_code=origin['airport_code'], destination_airport_code=dest['airport_code'],
                scheduled_departure_time=departure.strftime('%Y-%m-%d %H:%M:%S'),
                actual_departure_time=actual.strftime('%Y-%m-%d %H:%M:%S'),
                scheduled_arrival_time=arrival.strftime('%Y-%m-%d %H:%M:%S'),
                actual_arrival_time=(arrival+timedelta(minutes=max(-5,delay-4))).strftime('%Y-%m-%d %H:%M:%S'),
                flight_status='Completed'))
            economy = round((4500+km*2.1)/100)*100
            fares.append(dict(flight_id=fid, economy_egp=economy, business_egp=round(economy*2.6/100)*100,
                distance_km=km, duration_minutes=minutes, data_mode='synthetic_international'))
    return flights, fares


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch-airports', action='store_true')
    args=parser.parse_args()
    data=ROOT/'data'
    if args.fetch_airports:
        url='https://raw.githubusercontent.com/datasets/airport-codes/main/archive/data.csv'
        with urlopen(url, timeout=90) as response:
            raw=response.read()
        rows=list(csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))))
        selected={r['iata_code']:r for r in rows if r.get('iata_code') in AIRPORTS and r.get('type')=='large_airport'}
        if set(selected)!=set(AIRPORTS):
            raise ValueError('Airport source is missing selected codes: '+str(set(AIRPORTS)-set(selected)))
        airports=[]
        for code, (country, zone, region) in AIRPORTS.items():
            r=selected[code]
            airports.append(dict(airport_code=code,airport_name=r['name'],city=r['municipality'],country=country,
                latitude=r['latitude_deg'],longitude=r['longitude_deg'],timezone=zone,region=region))
        write(data/'global_airports.csv',airports)
        (data/'global_airport_provenance.json').write_text(json.dumps(dict(source=url,
            source_sha256=hashlib.sha256(raw).hexdigest(),fetched_at=datetime.now(timezone.utc).isoformat(),
            attribution='OurAirports via datasets/airport-codes; airport references only. Schedules and fares are fictional.',
            license='Public domain airport reference data',timezones='Explicit IANA mapping maintained in build_global_catalog.py'),indent=2),encoding='utf-8')
    airports=read(data/'global_airports.csv')
    flights,fares=build(airports)
    write(data/'international_flight.csv',flights); write(data/'international_fares.csv',fares)
    old=read(data/'airport_reference.csv')
    all_airports={r['airport_code']:dict(r,timezone=r.get('timezone') or ('Africa/Cairo' if r['country']=='Egypt' else
        {'LAX':'America/Los_Angeles','SFO':'America/Los_Angeles','SEA':'America/Los_Angeles','ORD':'America/Chicago','DFW':'America/Chicago'}.get(r['airport_code'],'America/New_York')),
        region=r.get('region') or ('Africa' if r['country']=='Egypt' else 'North America')) for r in old}
    all_airports.update({r['airport_code']:r for r in airports})
    write(data/'airport_reference.csv',list(all_airports.values()))
    passengers=[dict(passenger_id=6000+i,first_name=f'DemoTraveler{i:04d}',last_name='Synthetic',gender='F' if i%2 else 'M',
        age=18+(i*13)%63,nationality=airports[i%len(airports)]['country'],loyalty_status=('Standard','Silver','Gold')[i%3],has_complaints='false') for i in range(1000)]
    write(data/'international_passenger.csv',passengers)
    bookings=[]
    for i in range(1000):
        f=flights[i%len(flights)];fare=fares[i%len(fares)]
        bookings.append(dict(booking_id=100001+i,passenger_id=6000+i,flight_id=f['flight_id'],
            ticket_id=9002 if i%5==0 else 9001,payment_id=1,
            booking_timestamp=(datetime(2026,10,1,tzinfo=timezone.utc)+timedelta(minutes=i*17)).isoformat().replace('+00:00','Z'),
            booking_status='Confirmed' if i%100<82 else 'Cancelled' if i%100<90 else 'Pending',
            fare_amount=f"{fare['business_egp'] if i%5==0 else fare['economy_egp']:.2f}",currency='EGP'))
    write(data/'international_booking.csv',bookings)
    print(json.dumps(dict(airports=len(airports),countries=len({r['country'] for r in airports}),
                         flights=len(flights),passengers=len(passengers),data_mode='synthetic_international')))


if __name__=='__main__': main()
