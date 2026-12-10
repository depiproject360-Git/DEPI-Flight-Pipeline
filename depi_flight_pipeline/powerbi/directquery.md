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
