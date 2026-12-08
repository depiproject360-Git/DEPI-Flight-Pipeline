"""Verify public HTTPS and optionally create two synthetic sandbox bookings."""
import argparse
import base64
import http.cookiejar
import json
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen
import uuid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--access-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--exercise-bookings", action="store_true")
    args = parser.parse_args()
    values = dict(line.split(": ", 1) for line in args.access_file.read_text().splitlines() if ": " in line)
    base = values["Portal"]
    if not base.startswith("https://"):
        raise ValueError("HTTPS is required")
    try:
        urlopen(base + "/api/health", timeout=30)
    except HTTPError as error:
        if error.code != 401:
            raise
    else:
        raise AssertionError("Unauthenticated access was not rejected")
    basic = base64.b64encode((values["Username"] + ":" + values["Password"]).encode()).decode()
    cookies = http.cookiejar.CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookies))
    session = {}

    def call(path, body=None):
        headers = {"Authorization": "Basic " + basic}
        data = None
        if body is not None:
            headers.update({"Content-Type": "application/json", "X-Portal-Request": "1",
                            "X-CSRF-Token": session["csrf_token"], "Idempotency-Key": str(uuid.uuid4()),
                            "Origin": base})
            data = json.dumps(body).encode()
        with opener.open(Request(base + path, data=data, headers=headers), timeout=30) as response:
            result = json.load(response)
        if "csrf_token" in result:
            session.update(result)
        return result

    health = call("/api/health")
    if health != {"database": "ready", "kafka_connected": True}:
        raise AssertionError("Database or Kafka is not ready")
    call("/api/session")
    if not any(cookie.secure for cookie in cookies):
        raise AssertionError("The portal session cookie is not marked Secure")
    for asset in ("/", "/app.js", "/i18n.js", "/style.css"):
        with opener.open(Request(base + asset, headers={"Authorization": "Basic " + basic}), timeout=30) as response:
            if not response.read():
                raise AssertionError("A frontend asset is empty")
    catalog = call("/api/catalog")
    if not catalog.get("flight") or not catalog.get("passenger"):
        raise AssertionError("The frontend reference catalog is empty")
    result = {"https": "PASS", "unauthenticated_access": "401", "secure_cookie": "PASS", "health": health}
    result.update({"frontend_assets": "PASS", "catalog_flights": len(catalog["flight"])})
    if args.exercise_bookings:
        body = dict(flight_id=1004, passenger_id=5001, ticket_id=9001, payment_id=1)
        card = call("/api/bookings", body)["booking"]
        payment = call("/api/bookings/" + card["booking_id"] + "/checkout", {})
        if call("/api/payments/" + payment["payment_id"] + "/simulate", {"outcome": "Paid"})["result"] != "Paid":
            raise AssertionError("Sandbox card simulation failed")
        cash = call("/api/bookings", dict(body, payment_id=2))["booking"]
        call("/api/cashier/login", {"key": values["Sandbox cashier key"]})
        call("/api/cashier/bookings/" + cash["booking_id"] + "/collect",
             {"amount_minor": 150000, "receipt_reference": "AZURE_SMOKE_" + uuid.uuid4().hex})
        call("/api/bookings/" + cash["booking_id"] + "/cancel", {})
        for _ in range(40):
            rows = call("/api/bookings")["bookings"]
            selected = {row["booking_id"]: row for row in rows if row["booking_id"] in (card["booking_id"], cash["booking_id"])}
            if len(selected) == 2 and all(row["published"] for row in selected.values()):
                break
            time.sleep(1)
        else:
            raise AssertionError("Kafka ACK deadline exceeded")
        if selected[card["booking_id"]]["status"] != "Confirmed" or selected[cash["booking_id"]]["status"] != "Cancelled":
            raise AssertionError("Unexpected booking states")
        result.update({"sandbox_http_to_kafka": "PASS", "confirmed": card["booking_id"], "cancelled": cash["booking_id"]})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
