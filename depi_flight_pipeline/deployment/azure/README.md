# Azure student-credit demo deployment

For the PostgreSQL DirectQuery candidate and the Windows gateway required to
connect Power BI Service to this private VM database, see
[DirectQuery setup](../../powerbi/directquery.md). The generator prepares files;
it does not change the currently published Import report.

Maintained for the DEPI flight team. This is an on-demand, single-VM demonstration
of the existing Docker stack, not a highly available production deployment.
The public HTTPS portal and complete seven-task analytics DAG were verified on
Azure on 7 December 2026. See the validation record below for the tested scope;
this does not establish production readiness. Power BI Service publication and
on-demand refresh were subsequently verified on 8 December, as recorded below.
The three demo-facing credentials were rotated afterwards; update saved Power BI
source credentials before its next refresh.

## Remote editing and Power BI cloud preparation

The existing VM project is `/home/rahhaladmin/rahhal`. Install Microsoft's
Remote - SSH extension and connect using the operator's `rahhal-azure` SSH host.
The operator configuration uses a dedicated private key and pinned host key;
the NSG SSH rule now allows any source IP at the operator's explicit request.
SSH still requires the existing private key and pinned host key.
Open with `code --new-window --remote ssh-remote+rahhal-azure /home/rahhaladmin/rahhal`.
This edits the VM copy; local files remain available and are not synchronized
automatically. Docker services require their normal restart/rebuild after edits.

From the repository root on the configured Windows operator machine, double-click
`start srvr.cmd` to start the Azure VM and services, then open the portal.
Double-click `shutdown srvr.cmd` to stop containers and deallocate the VM.
Both launchers use the existing isolated Azure CLI, saved sign-in and ignored
connection configuration through `control_demo.ps1`; no secrets are embedded.
Keep the launchers in the repository root. They wait and display any failure.
Deallocation stops VM compute billing; retained disks and other resources can
still consume credit. The automatic deallocation guard remains enabled.
On 8 December 2026 the underlying start command completed with all services
ready and the VM running. Authenticated portal `/` and `/api/health` returned
HTTP 200 after recreating the portal container to restore its internal database
DNS connection. The new shutdown launcher delegates to the previously verified
stop/deallocate control; it was not executed during this repair so the demo stays
available. The changed files passed `git diff --check`.

Create an independent cloud report, preserving the original saved PBIP:

```powershell
python deployment/azure/prepare_powerbi_cloud.py --host YOUR_DNS_HOST --output outputs/powerbi_azure
```

Run this from the component directory. Python 3 standard library is sufficient.
The helper copies the existing report/model definitions and changes ten CSV
imports to `Web.Contents` using a fixed HTTPS base and `RelativePath`.
It refuses to overwrite an existing output directory.

On the VM, `python3 deployment/azure/stage_powerbi_exports.py` stages only the
eight operational star-schema CSVs and the two separately labelled benchmark
CSVs into `outputs/powerbi_cloud`. Both benchmark exports must already exist in
their `outputs/analytics/scale_powerbi` and `global_powerbi` directories.
The HTTPS gateway serves this read-only directory at `/analytics/` behind its
existing Basic authentication. No passwords are stored in the Power BI model.
The authenticated `/analytics/` root returns HTTP 200 so Power BI Service can
test its base URL credentials; CSV files remain protected by the same login.
The cloud refresh helper restages these files after successful DAG runs when
both benchmark files are available. Each CSV is replaced atomically; refresh
Power BI only after a completed DAG/staging operation, not during staging.

Open the generated PBIP in Power BI Desktop, supply Basic credentials for its
HTTPS data source, refresh, and publish to the signed-in account's workspace.
In Power BI Service configure the same Web source credentials before refresh.
Keep refresh on demand while the VM is stopped outside demonstrations.
FlightAnalytics was published to My workspace and its on-demand Service refresh
completed on 8 December 2026, from 11:53:44 to 11:53:50 Cairo time. The report
shows 1,075 operational bookings across four report pages, with benchmark data
labelled separately. No Power BI paid license or trial is provisioned.

Published report: https://app.fabric.microsoft.com/groups/me/reports/bb96598a-51a1-4f0e-8bb6-c3f849f31478

For subsequent updates, start the VM, complete the analytics DAG/staging, then
select Refresh now on the FlightAnalytics semantic model in My workspace.
Check Refresh history for Completed before presenting the updated report.
The imported report remains viewable when the VM is stopped; source refresh
requires the VM and its HTTPS gateway to be running.

On 7 December 2026 all ten HTTPS CSV requests succeeded with authentication and
returned 401 without it. Operational `fact_booking` contained 1,075 rows;
the separate scale/global benchmark exports contained 56/3,120 aggregate rows.

## Resources and spending

Use a **new, dedicated resource group and fresh Docker volumes**. Never use these
credentials against the saved local PostgreSQL volume. Keep the existing Azure
PostgreSQL, Synapse workspace and Storage account unchanged.

Demo sizing: Ubuntu 22.04 x64, B4as_v2 with 4 vCPUs, 16 GiB RAM and a 128 GiB
Standard SSD OS disk. B-series CPU credits can limit sustained processing speed.
Actual SKU, region, quota, remaining student credit and
current total price must be checked before creation. No paid subscription upgrade,
Marketplace add-on, reservation or credit-card setup is part of this workflow.
Install the four-hour stop guard below and manually **Stop (deallocate)** after
each demo. The guard is a fallback, not a spending cap. Disks and the public
IP can continue to incur charges after deallocation; deleting them also removes
their saved state and requires a separate deliberate decision.

Only ports 80/443 are public. Restrict SSH/22 to the operator's current public
IPv4 /32. Do not expose PostgreSQL, Kafka, Hadoop, Spark, Hive or Airflow ports.
The portal is protected by HTTPS plus a shared demonstration login. This login
is an outer demo gate, not per-customer authorization. Use synthetic data only.

`main.bicep` describes the dedicated VM, VNet, NSG, static public IP and a system
identity with a custom role containing only VM read/deallocate actions, assigned
only on this VM. It uses SSH public-key authentication and creates no managed
PostgreSQL/Synapse resources. It provisions infrastructure only; Docker, the stop
guard and the reviewed bundle must still be installed. Compile and run Azure deployment
validation/what-if with the actual parameters before creation. Use `operatorIpv4`
without `/32`; the template appends that restriction. Never pass a private SSH key.
The optional native DevTestLab shutdown schedule is disabled by default: Belgium
Central does not support it, and a schedule hosted in another region is rejected.

## Dependencies and preparation

Operator: Azure CLI signed into the student subscription, OpenSSH/scp and Python
3.12. VM: Docker Engine with Compose **2.22+**, Python 3, curl, sudo and outbound
HTTPS to official image/package registries, the weather source and ACME.
Install Docker following its [official Ubuntu guide](https://docs.docker.com/engine/install/ubuntu/).
Add the dedicated operator to the Docker group only if intended; Docker access is
equivalent to root. Reconnect after changing group membership.

On a fresh dedicated Ubuntu VM the supplied `bootstrap_vm.sh` installs those
Docker packages from the official Docker apt repository, grants Docker access to
the named sudo operator and creates 4 GiB swap if none exists. Review it before
running `sudo bash deployment/azure/bootstrap_vm.sh rahhaladmin`, then reconnect.

The source package reads tracked runtime sources from the working tree, so saved
edits are included. It also includes the real Studio-exported job JAR and its
runtime library JARs from `outputs/talend_build`. It omits `.env`, local databases,
logs, backups, analytical exports, desktop settings and unrelated repository
components. Review `deployment_manifest.json` and the selected synthetic CSVs
before uploading; this selection is not a general confidential-content scanner.

From the repository root:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/deployment/azure/prepare_bundle.py --output .local-validation/rahhal_azure_demo.tar.gz
```

The output path must not already exist. The archive contains component-relative
paths, LF-normalized text, and a manifest of SHA-256 hashes. Transfer only this
reviewed bundle using scp to the dedicated VM and extract to `~/rahhal`.
No local `.env` or operational history needs to be transferred.

## Destination setup

Configure an Azure public DNS label on the VM's public IP. Use its actual FQDN
in place of the example; ports 80/443 must reach this VM for Caddy certificate
issuance. On the VM, from the extracted component root:

```bash
python3 deployment/azure/configure_demo.py rahhal-example.westeurope.cloudapp.azure.com
bash deployment/azure/start_demo.sh
```

Configuration creates independent random database, Airflow and sandbox secrets.
`azure.env` and `demo_access.txt` are created with Linux mode 600 and excluded
from Git. Keep both on the VM across restarts; do not paste their contents in
chat or logs. The password hash is generated by the pinned Caddy image.
Never run `docker compose config` without `--quiet` on a credentialed stack.

The startup helper uses the original Compose file plus the cloud override;
it does not change the local stack. It builds images, starts services, waits for
health checks and uploads synthetic reference CSVs. It does **not** trigger or
validate the DAG. A fresh database creates a `demo` Airflow user; re-running the
initializer resets that user's password to the same generated value.

Open `https://<VM-FQDN>` and use the demo login stored in `demo_access.txt`.
Airflow remains private. From Windows use a tunnel (replace the placeholders):

```powershell
ssh -i <private-key-path> -N -L 18080:127.0.0.1:8080 <operator>@<VM-FQDN>
```

Open `http://localhost:18080`, sign in as `demo` using the generated Airflow
password, then trigger `hdfs_to_hive_batch_pipeline`. Check every task succeeds.
Talend executes its exported Java job inside Airflow. Talend Studio and Power BI
Desktop are authoring applications and are not hosted by this Linux VM.
The Power BI report uses exported CSV snapshots. Its separate cloud clone was
published and refreshed in Power BI Service as documented above; the deployment
bundle itself does not publish reports or configure Power BI accounts.

## Automatic deallocation guard

Install before a long demo. The VM identity's only assignment must be the
template's read/deallocate role scoped to this VM. Set `VM_ID` to the actual
`main.bicep` VM ID output, then run from the component root:

```bash
sudo install -m 755 deployment/azure/stop_guard.py /usr/local/sbin/rahhal_demo_stop.py
printf '{"vm_id":"%s"}\n' "$VM_ID" | sudo tee /etc/rahhal_demo_stop.json >/dev/null
printf '*/5 * * * * root /usr/bin/python3 /usr/local/sbin/rahhal_demo_stop.py >> /var/log/rahhal_demo_stop.log 2>&1\n' | sudo tee /etc/cron.d/rahhal-demo-stop >/dev/null
sudo chmod 644 /etc/cron.d/rahhal-demo-stop /etc/rahhal_demo_stop.json
sudo python3 /usr/local/sbin/rahhal_demo_stop.py --check
sudo python3 /usr/local/sbin/rahhal_demo_stop.py --check-access
```

The root cron job checks every five minutes and requests Azure deallocation after
four hours of Linux uptime or during 21:00–21:04 UTC. The uptime resets on a VM
boot, not on restarting Docker. The guard obtains a short-lived managed-identity
token from IMDS without storing it. `--check` is read-only; `--check-access` verifies
authenticated read access without stopping the VM. Check the root-owned files,
cron service and `/var/log/rahhal_demo_stop.log` if shutdown fails. Identity role
assignment can take time to propagate. A hung VM, broken cron or failed ARM request
can prevent the guard from running; always verify deallocation after a session.

Use `bash deployment/azure/compose_demo.sh <arguments>` for cloud Compose commands;
it selects the two files, cloud project and ignored credential file consistently.

## Validation and stop/resume

1. Verify HTTPS works, unauthenticated portal requests return 401, and the demo
   login permits access. Check the public IP does not accept database/admin ports.
2. Create a synthetic booking, verify the PostgreSQL row and Kafka outbox delivery,
   then run the DAG and check persisted Hive and PostgreSQL analytics readbacks
   using the [existing component checks](../../README.md#run-the-pipeline).
   Adapt commands to the two-file Compose invocation in `start_demo.sh`.
3. After demo, run `docker compose` with the same project/files/env arguments and
   `stop` on the VM. Then deallocate it from Azure and verify the power state.
   Do not use `down -v`.
4. Start the VM next time, then rerun `start_demo.sh` with the same credentials.
   Check all services, the DAG and readbacks again. Saved volumes are not a backup.

CLI deallocation (substitute the dedicated group and VM, with the intended
subscription selected):

```powershell
az vm deallocate --resource-group <demo-group> --name <demo-vm>
az vm get-instance-view --resource-group <demo-group> --name <demo-vm> --query "instanceView.statuses[?starts_with(code, 'PowerState/')].code" -o tsv
```

See [Azure billing states](https://learn.microsoft.com/azure/virtual-machines/states-billing).
No Azure resources are created by these source preparation scripts.

## Saved Windows controls

On the prepared operator computer, the Azure CLI and Paramiko live in the ignored
`.local-validation/azure_cli` Python environment. Its separate account cache is
`.local-validation/azure_config`. The ignored
`outputs/azure_demo_connection.json` selects subscription, group, VM, hostname
and local SSH paths; it contains no password. Keep the dedicated private key and
the trusted host-key file. The host key was obtained through authenticated Azure
Run Command, not accepted blindly on first SSH contact.

From the repository root in Windows PowerShell:

```powershell
.\depi_flight_pipeline\deployment\azure\control_demo.ps1 -Action status
.\depi_flight_pipeline\deployment\azure\control_demo.ps1 -Action start
.\depi_flight_pipeline\deployment\azure\control_demo.ps1 -Action stop
```

`start` starts the VM, waits for SSH and runs the saved cloud startup helper.
`stop` first attempts a graceful container stop, requests Azure deallocation and
reads back the power state. It still deallocates if graceful stopping fails. Neither command
deletes volumes or resources. The local demo login is saved separately under
`.local-validation/azure_access/demo_access.txt`; do not upload it to Git.
On a new operator machine, install Azure CLI/Paramiko in an isolated environment,
sign into the intended subscription, and configure the local connection/key paths
before using these controls. They do not rebuild Power BI or refresh analytics.

The public HTTPS validator can be run on the operator computer with standard
library Python. It requires the private local access file and never prints its
passwords. `--exercise-bookings` creates two synthetic sandbox bookings, marks one
card payment as simulated paid, collects and cancels the cash booking, and waits
for real Kafka acknowledgements. No real payment provider is involved:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/deployment/azure/validate_demo.py --access-file .local-validation/azure_access/demo_access.txt --output .local-validation/azure_https_validation.json --exercise-bookings
```

After a successful cloud DAG, run the existing
`booking_portal/validate_analytics.py` inside the cloud portal container with the
validator's confirmed/cancelled booking IDs. This reconciles their persisted
PostgreSQL analytics rows and completes the HTTP-to-analytics check.

Cloud Airflow disables automatic scheduled DAG creation for this on-demand demo.
Trigger and monitor a refresh on the VM with
`bash deployment/azure/refresh_analytics.sh full` (or `incremental`). The helper
unpauses the DAG, triggers a real scheduler-driven run, reads task/run states from
PostgreSQL and pauses the DAG again after success. Opening the portal or starting
the VM does not refresh the analytics snapshot.

## Validation record — 7 December 2026

The deployed demo uses `Standard_B4as_v2` in Belgium Central. The subscription's
spending limit was verified as On; no paid upgrade was requested. The public
retail compute quote was USD 0.173/hour, excluding disk, public IP, transactions
and bandwidth. Prices and student-credit availability must be rechecked before
future provisioning; remaining credit could not be read through the queried API.

- Five isolated packaging, credential, Host-boundary and stop-threshold tests passed.
- Thirteen portal integration tests passed inside the cloud container using a
  separate temporary database; no live booking tables were truncated.
- Public HTTPS, frontend assets, the 108-flight catalog, unauthenticated 401,
  Secure session cookie and two synthetic
  sandbox payment/cancellation flows passed, including real Kafka acknowledgements.
- All seven tasks succeeded in `azure_demo_20261207T161821Z_13990`.
  Committed snapshot: `20261207T161914221409Z`, with 1,075 latest booking rows.
- Independent PostgreSQL readback reconciled confirmed booking
  `8000000000000000` and cancelled booking `8000000000000001`, including fare,
  collection and payment state. This verifies HTTP → outbox → Kafka → HDFS/Hive
  → Spark → PostgreSQL, with actual Talend and weather tasks.
- Independent Hive readback verified six bundled tables at four rows each,
  plus 104 international flights and 1,000 international passengers.
- Only public ports 80/443 were reachable in the operator-side check; PostgreSQL,
  Airflow, portal backend, Kafka, HDFS, Hive, Spark, Caddy admin and Docker TCP
  ports were unreachable publicly.
- Managed-identity read access and the installed root cron stop guard were checked;
  the four-hour automatic trigger has not been waited out. Manual deallocation
  reached `PowerState/deallocated`, then the saved start control restored
  `PowerState/running` and healthy services. Public HTTPS/frontend/catalog,
  operational booking states, analytical payment reconciliation and all eight
  Hive tables passed again after resume. Cron and identity access remained active.

Power BI Desktop and Service refresh were subsequently verified as documented
above. Five-million-row scale benchmarking on Azure, multi-user production
security and backup restoration remain outside this validation.
