"""Acknowledged synthetic Kafka bookings. PRODUCER_COUNT=0 runs continuously."""
import json
import csv
import os
import random
import signal
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from kafka import KafkaProducer

REFERENCE_DIR = Path(os.environ.get('FLIGHT_REFERENCE_DIR', '/opt/airflow/reference'))


def reference_rows(name):
    with (REFERENCE_DIR / f'{name}.csv').open(encoding='utf-8-sig', newline='') as source:
        result = list(csv.DictReader(source))
    extra = {'flight': 'international_flight', 'passenger': 'international_passenger'}.get(name)
    if extra and (REFERENCE_DIR / f'{extra}.csv').exists():
        with (REFERENCE_DIR / f'{extra}.csv').open(encoding='utf-8-sig', newline='') as source:
            result.extend(csv.DictReader(source))
    return result


def generate_flight_booking(booking_id, run_id):
    flight = random.choice(reference_rows('flight'))
    passenger = random.choice(reference_rows('passenger'))
    ticket = random.choice(reference_rows('ticket'))
    airport = next(r for r in reference_rows('airport_reference') if r['airport_code']==flight['origin_airport_code'])
    departure = datetime.fromisoformat(flight['scheduled_departure_time']).replace(
        tzinfo=ZoneInfo(airport.get('timezone') or 'Africa/Cairo')).astimezone(timezone.utc)
    fare = random.choice([1500.0, 1800.0, 2200.0, 3200.0])
    if (REFERENCE_DIR / 'international_fares.csv').exists():
        international = next((r for r in reference_rows('international_fares') if r['flight_id']==flight['flight_id']), None)
        if international:
            fare = float(international['business_egp'] if ticket['ticket_id']=='9002' else international['economy_egp'])
    return {
        "event_id": uuid.uuid4().hex, "run_id": run_id, "booking_id": booking_id,
        "passenger_id": int(passenger['passenger_id']),
        "first_name": passenger['first_name'], "last_name": passenger['last_name'],
        "gender": passenger['gender'], "age": int(passenger['age']),
        "flight_number": flight['flight_number'], "carrier_name": flight['carrier_name'],
        "origin_airport_code": flight['origin_airport_code'],
        "destination_airport_code": flight['destination_airport_code'],
        "scheduled_departure": departure.strftime("%Y-%m-%dT%H:%M:%S.%fZ"),
        "flight_status": random.choice(["Booked", "Confirmed", "Pending", "Cancelled"]),
        "flight_id": int(flight['flight_id']), "ticket_id": int(ticket['ticket_id']),
        "payment_id": random.choice([1, 2, 3]),
        "fare_amount": fare, "currency": "EGP",
        "booking_timestamp": datetime.now(timezone.utc).isoformat(),
        "contract_version": 2,
    }


def main():
    broker = os.environ.get("KAFKA_BROKER", "kafka:9092")
    topic = os.environ.get("KAFKA_TOPIC", "flight_bookings")
    count = int(os.environ.get("PRODUCER_COUNT", "0"))
    interval = float(os.environ.get("PRODUCER_INTERVAL_SECONDS", "5"))
    run_id = os.environ.get("PRODUCER_RUN_ID") or uuid.uuid4().hex
    if count < 0 or interval < 0:
        raise ValueError("Count and interval must be non-negative")
    stopping = False

    def stop(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"Connecting to {broker}, topic={topic}, run_id={run_id}", flush=True)
    producer = KafkaProducer(
        bootstrap_servers=broker.split(","), acks="all", retries=3, enable_idempotence=True,
        max_in_flight_requests_per_connection=1,
        value_serializer=lambda value: json.dumps(value).encode("utf-8"),
        key_serializer=lambda value: value.encode("utf-8"),
    )
    sent = 0
    try:
        while not stopping and (count == 0 or sent < count):
            event = generate_flight_booking(time.time_ns() // 1000, run_id)
            metadata = producer.send(topic, key=event["event_id"], value=event).get(timeout=30)
            sent += 1
            Path("/tmp/producer_status.json").write_text(
                json.dumps({"updated_at": time.time(), "sent": sent, "run_id": run_id}), encoding="utf-8"
            )
            print(f"ACK run_id={run_id} event_id={event['event_id']} partition={metadata.partition} offset={metadata.offset} sent={sent}", flush=True)
            if interval and not stopping and (count == 0 or sent < count):
                time.sleep(interval)
        producer.flush(timeout=30)
    finally:
        producer.close(timeout=10)
    print(f"Finished: acknowledged={sent} run_id={run_id}", flush=True)


if __name__ == "__main__":
    main()
