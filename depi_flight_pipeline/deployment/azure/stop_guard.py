"""Root cron guard: deallocate this demo VM after four hours or at 21:00 UTC."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen


def should_stop(uptime_seconds, now):
    return uptime_seconds >= 4 * 60 * 60 or (now.hour == 21 and now.minute < 5)


def token():
    url = "http://169.254.169.254/metadata/identity/oauth2/token?api-version=2018-02-01&resource=https%3A%2F%2Fmanagement.azure.com%2F"
    with urlopen(Request(url, headers={"Metadata": "true"}), timeout=15) as response:
        return json.load(response)["access_token"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--check-access", action="store_true")
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    uptime = float(Path("/proc/uptime").read_text().split()[0])
    if args.check:
        print(json.dumps({"guard": "armed", "uptime_seconds": round(uptime), "max_uptime_seconds": 14400,
                          "daily_stop_utc": "21:00", "would_stop": should_stop(uptime, now)}))
        return
    if not args.check_access and not should_stop(uptime, now):
        return
    resource_id = json.loads(Path("/etc/rahhal_demo_stop.json").read_text())["vm_id"]
    if not re.fullmatch(r"/subscriptions/[0-9a-f-]+/resourceGroups/[A-Za-z0-9_-]+/providers/Microsoft.Compute/virtualMachines/[A-Za-z0-9_-]+", resource_id):
        raise ValueError("Invalid configured demo VM resource ID")
    suffix = "" if args.check_access else "/deallocate"
    request = Request("https://management.azure.com" + resource_id + suffix + "?api-version=2024-07-01",
                      method="GET" if args.check_access else "POST",
                      headers={"Authorization": "Bearer " + token()})
    with urlopen(request, timeout=60) as response:
        print(json.dumps({"time_utc": now.isoformat(), "action": "access_verified" if args.check_access else "deallocate_requested",
                          "status": response.status}))


if __name__ == "__main__":
    main()
