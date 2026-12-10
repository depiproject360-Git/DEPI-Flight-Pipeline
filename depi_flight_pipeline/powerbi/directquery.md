# PostgreSQL DirectQuery setup

The existing saved local and published Azure reports use Import snapshots.
`prepare_directquery.py` creates a separate candidate PBIP, preserving the saved
model, measures, visuals and relationships. Python 3.12 standard library is the
only generator dependency. Input is the saved `FlightAnalytics` PBIP directory,
including its TMDL model. Output must be a new directory outside that source.

## Local Desktop

From the repository root:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/powerbi/prepare_directquery.py --server localhost:5432 --output depi_flight_pipeline/outputs/powerbi_directquery_local
```

The Docker stack binds PostgreSQL to loopback port 5432. Start the existing stack
and complete a successful analytics DAG first. Open the generated
`FlightAnalytics.pbip`, enter PostgreSQL credentials in Desktop's data source
settings, then validate the report. Prefer a dedicated read-only database login;
do not embed credentials in model parameters or commit them.

The eight operational tables navigate directly to `flight_analytics.analytics`
using `PostgreSQL.Database`; no CSV transformation runs on those queries.
`scale_gold` and `global_gold` remain unrelated benchmark imports from the
existing `AnalyticsFolder`. Their data does not become real time.

## Existing Azure VM

The VM has the same database privately on loopback. For Desktop, use the existing
operator SSH configuration to keep a tunnel open:

```powershell
ssh -N -L 15432:127.0.0.1:5432 rahhal-azure
.\.venv\Scripts\python.exe depi_flight_pipeline/powerbi/prepare_directquery.py --server localhost:15432 --https-host YOUR_VM_DNS_HOST --output depi_flight_pipeline/outputs/powerbi_directquery_azure
```

Run the generator in a second terminal. HTTPS benchmark imports use the existing
Basic credentials stored in Desktop, separately from PostgreSQL credentials.
No PostgreSQL public firewall rule is needed. Do not expose port 5432 publicly.

For Power BI Service, install **standard mode on-premises data gateway** on an
always-on Windows machine that can reach this private database. A Desktop SSH
tunnel alone is not a Service connection. If the gateway uses a tunnel, it must
be maintained on the gateway host independently of the interactive Desktop session.
Configure the gateway PostgreSQL data source with exactly the same server and
database strings as the model, a read-only login and the required encryption
settings. Configure the HTTPS benchmark source and its credentials too, enabling
cloud source use through the gateway if required by the composite model setup.
Publish as a separate report initially and bind its semantic model to the gateway.
The Windows host, gateway, private connection and Azure VM must remain available
while viewers query the report. This is not configured by the generator.

### Current Windows gateway host

Dependencies: Windows OpenSSH client (`ssh.exe`), Windows PowerShell 5.1,
ScheduledTasks module, the existing operator SSH key/pinned host configuration,
and the Microsoft standard gateway installed with administrator privileges.
The tunnel uses the currently signed-in operator's account; the gateway retains
its normal Windows service identity.

`deployment/azure/run_gateway_tunnel.ps1` supervises the private connection on
`127.0.0.1:15432`, retries every 15 seconds after SSH exits, and checks the pinned
host key. It reads the ignored `outputs/azure_demo_connection.json` and uses an
operator-owned key at `.local-validation/azure_access/gateway_rsa` (repository
root), accessible only to that Windows account. Prepare that restricted key copy
from the existing operator key; do not change or commit the original key.

From a PowerShell terminal at the repository root, register and start the task:

```powershell
powershell.exe -NoProfile -File depi_flight_pipeline/deployment/azure/install_gateway_tunnel.ps1
Get-ScheduledTask -TaskName 'DEPI Power BI Azure Database Tunnel'
```

The installer refuses to replace an existing task. The task runs as the current
interactive Windows account with limited privileges and starts at sign-in.
It does not run before sign-in or after sign-out; keep the account signed in
and the PC awake while using this demo gateway. Locking the screen is fine.
To stop and remove this specific task:

```powershell
powershell.exe -NoProfile -File depi_flight_pipeline/deployment/azure/install_gateway_tunnel.ps1 -Remove
```

The existing Docker PostgreSQL endpoint currently reports no native TLS support.
The remote hop is encrypted by SSH. For this **loopback-only** gateway source,
configure the connector's database encryption option accordingly; do not apply
that setting to a direct network database connection. Match the semantic model's
server string `localhost:15432` and database `flight_analytics` exactly.

On 10 December 2026 the task was registered on the selected Windows machine and
a PostgreSQL protocol handshake succeeded through the loopback tunnel. This
establishes transport only, not database login or Power BI query validation.
A separate read-only SQL query on Azure returned 11,772 bookings and 2,770
cancellations on that date. These values describe the inspected mart snapshot,
not a successfully queried or refreshed Power BI report.

Microsoft standard gateway version 3000.342.5 was installed on this Windows host
on 10 December 2026. Its installer had a valid Microsoft Corporation signature,
completed with exit code `0x0` without a restart, and `PBIEgwService` was Running.
Account sign-in, gateway registration and semantic model binding remain separate
required steps; service readiness alone does not establish cloud connectivity.

## Freshness and verification

DirectQuery queries the latest **committed analytics mart**, not the booking
portal's transaction tables. The existing DAG is daily locally and its cloud
scheduler is disabled for the on-demand demo. A new booking therefore still
requires a successful DAG publication before operational visuals can see it.
Continuous booking-to-mart updates require a separately implemented and validated
streaming or microbatch serving path; changing the Power BI partition mode alone
does not implement that path.

In Desktop, enable Automatic page refresh on operational pages (for example
30 seconds for a demo after measuring query load). This generator does not set
the report's page refresh properties. In Service, shared capacity has a minimum
automatic page refresh interval of 30 minutes. Faster Service refresh requires
appropriate dedicated capacity and administrator settings; no paid capacity or
trial is created here.

1. Open the candidate in Desktop and confirm no TMDL/model loading errors.
2. Verify all operational tables have DirectQuery storage mode; benchmark tables
   retain Import. Check query folding and all four pages, including date slicers
   and auto date hierarchies retained from the saved model. If Desktop rejects
   an auto date hierarchy in this composite model, replace that visual's hierarchy
   with explicit date fields and validate before publication.
3. Reconcile `[Bookings]`, cancellations and collected fares against the same
   committed `analytics.fact_booking` snapshot using a read-only database query.
4. Create a synthetic booking, run the analytics DAG, verify its successful
   publication and reconcile again. Refresh visuals without an Import model reload.
5. Repeat through the published candidate with the gateway online. Check refresh
   timing on an active page; benchmark refresh remains a separate Import operation.

Generation success and `directquery_manifest.json` establish file preparation
only. They do not establish Desktop compatibility, live query execution, Service
publication, gateway setup or end-to-end real time operation.

Microsoft references:
[PostgreSQL connector](https://learn.microsoft.com/en-us/power-query/connectors/postgresql),
[automatic page refresh](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-automatic-page-refresh).
