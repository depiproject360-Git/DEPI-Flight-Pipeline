"""Operate the saved Azure demo connection; configuration and credentials stay local."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time


COMPONENT = Path(__file__).resolve().parents[2]
REPOSITORY = COMPONENT.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("status", "start", "stop"), nargs="?", default="status")
    args = parser.parse_args()
    config = json.loads((COMPONENT / "outputs/azure_demo_connection.json").read_text())
    env = dict(os.environ, AZURE_CONFIG_DIR=str(REPOSITORY / ".local-validation/azure_config"),
               AZURE_CORE_COLLECT_TELEMETRY="no")
    common = ["--subscription", config["subscription_id"], "--resource-group", config["resource_group"], "--name", config["vm_name"]]

    def az(*command, capture=False):
        result = subprocess.run([sys.executable, "-m", "azure.cli", *command, *common], env=env,
                                check=True, capture_output=capture, text=True)
        return result.stdout.strip() if capture else None

    def remote(command):
        import paramiko
        client = paramiko.SSHClient()
        client.load_host_keys(str(REPOSITORY / config["known_hosts"]))
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        for attempt in range(24):
            try:
                client.connect(config["host"], username=config["operator"],
                               key_filename=str(REPOSITORY / config["private_key"]),
                               look_for_keys=False, allow_agent=False, timeout=10)
                break
            except (paramiko.BadHostKeyException, paramiko.AuthenticationException):
                raise
            except (OSError, paramiko.SSHException):
                if attempt == 23:
                    raise
                time.sleep(5)
        try:
            client.get_transport().set_keepalive(30)
            channel = client.get_transport().open_session()
            channel.set_combine_stderr(True)
            channel.exec_command(command)
            while True:
                data = channel.recv(16384)
                if not data:
                    break
                sys.stdout.buffer.write(data)
                sys.stdout.buffer.flush()
            result = channel.recv_exit_status()
            if result:
                raise RuntimeError(f"Remote command failed with exit code {result}")
        finally:
            client.close()
    if args.action == "stop":
        state = az("vm", "get-instance-view", "--query", "instanceView.statuses[?starts_with(code, 'PowerState/')].code", "-o", "tsv", capture=True)
        if state == "PowerState/running":
            try:
                remote("cd /home/rahhaladmin/rahhal && bash deployment/azure/compose_demo.sh stop --timeout 60")
            except Exception as error:
                print("Graceful container stop could not be confirmed; deallocating to stop compute billing.", file=sys.stderr)
                print(type(error).__name__, file=sys.stderr)
        az("vm", "deallocate")
    elif args.action == "start":
        az("vm", "start")
        remote("cd /home/rahhaladmin/rahhal && bash deployment/azure/start_demo.sh")
        print("Portal: https://" + config["host"])
        print("Open the local demo_access.txt for its demo login; automatic deallocation guard remains enabled.")
    az("vm", "get-instance-view", "--query", "instanceView.statuses[?starts_with(code, 'PowerState/')].code", "-o", "tsv")


if __name__ == "__main__":
    main()
