"""Generate independent cloud-demo credentials on the destination Linux VM."""
import argparse
import base64
import os
from pathlib import Path
import re
import secrets
import subprocess


def configure(host, folder):
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]*\.cloudapp\.azure\.com", host):
        raise ValueError("Expected the VM's public Azure cloudapp.azure.com DNS name")
    env_file = folder / "azure.env"
    access_file = folder / "demo_access.txt"
    if env_file.exists() or access_file.exists():
        raise FileExistsError("Existing credentials preserved; do not regenerate on restart")
    password = secrets.token_urlsafe(32)
    hashed = subprocess.run(
        ["docker", "run", "--rm", "-i", "caddy:2.10.2-alpine", "caddy", "hash-password"],
        input=password + "\n", text=True, capture_output=True, check=True,
    ).stdout.strip()
    if not hashed.startswith("$2"):
        raise ValueError("Caddy did not return a bcrypt password hash")
    values = {
        "DEMO_HOST": host,
        "DEMO_PASSWORD_HASH": "'" + hashed + "'",  # Compose single quotes preserve dollars.
        "DEMO_DB_PASSWORD": secrets.token_hex(32),
        "DEMO_CASHIER_KEY": secrets.token_urlsafe(32),
        "DEMO_WEBHOOK_SECRET": secrets.token_urlsafe(32),
        "DEMO_FERNET_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        "DEMO_AIRFLOW_SECRET": secrets.token_hex(32),
        "DEMO_ADMIN_PASSWORD": secrets.token_hex(24),
    }
    folder.mkdir(parents=True, exist_ok=True)
    # O_EXCL prevents an accidental overwrite; restrictive mode applies at creation.
    with os.fdopen(os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
        stream.write("".join(f"{key}={value}\n" for key, value in values.items()))
    with os.fdopen(os.open(access_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
        stream.write(f"Portal: https://{host}\nUsername: demo\nPassword: {password}\n")
        stream.write(f"Airflow username: demo\nAirflow password: {values['DEMO_ADMIN_PASSWORD']}\n")
        stream.write(f"Sandbox cashier key: {values['DEMO_CASHIER_KEY']}\n")
    print("Created azure.env and demo_access.txt with mode 600; passwords were not logged.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    args = parser.parse_args()
    configure(args.host, Path(__file__).resolve().parent)
