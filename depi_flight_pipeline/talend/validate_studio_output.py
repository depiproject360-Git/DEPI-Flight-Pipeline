"""Read back a Studio run and reconcile every prepared row with the seed input."""
import csv
from decimal import Decimal
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
        return reader.fieldnames, rows


def validate():
    output = ROOT / "outputs/studio_validation"
    fields, expected = read_rows(ROOT / "data/booking.csv")
    actual_fields, actual = read_rows(output / "booking_prepared.csv")
    if actual_fields != fields:
        raise ValueError("Prepared columns differ from booking.csv")
    for row in expected:
        for column in row:
            row[column] = row[column].strip()
        row["fare_amount"] = format(Decimal(row["fare_amount"]), ".2f")
        row["currency"] = row["currency"].upper()
    if sorted(actual, key=lambda r: r["booking_id"]) != sorted(expected, key=lambda r: r["booking_id"]):
        raise ValueError("Prepared bookings differ from the normalized seed rows")
    if len(actual) != 4 or len({row["booking_id"] for row in actual}) != 4:
        raise ValueError("Expected four unique seed bookings")
    audit = json.loads((output / "reference_etl_audit.json").read_text(encoding="utf-8"))
    if audit.get("accepted") != 4 or audit.get("rejected") != 0:
        raise ValueError("ETL audit does not reconcile")
    print("PASS: four prepared seed bookings reconcile; accepted=4, rejected=0")
    print("Retain the Studio console and Build Job logs separately as execution evidence.")


if __name__ == "__main__":
    validate()
