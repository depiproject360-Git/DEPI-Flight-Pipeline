# DEPI Flight Pipeline — Rahhal

Public source snapshot of the DEPI flight booking and data engineering project.
Read [the complete project guide](depi_flight_pipeline/README.md) and
[the Arabic team handbook](depi_flight_pipeline/docs/team_handbook_ar.md).

Includes the HTML booking/payment sandbox, Docker Compose, Kafka, Spark, HDFS,
Hive, Airflow DAG, Talend job/import files, Power BI project, synthetic CSVs,
tests, documentation and presentation files.

The international extension supplies 104 synthetic routes across 20 countries,
including Europe and the Americas. A persisted Spark/HDFS run reconciled
5,000,000 bookings and 11,050,000 lifecycle events. Detailed generated data is
kept locally; the repository includes the generator, validation evidence and
the Power BI Gold model. See [international data and reproduction](depi_flight_pipeline/docs/global_bookings.md).

This repository is publicly readable and downloadable. Public access does not
grant permission to push changes. The source repository is separate from the
on-demand Azure deployment. The protected booking portal runs on an Azure VM,
and FlightAnalytics is published in Power BI Service. See the
[Azure operating guide](depi_flight_pipeline/deployment/azure/README.md).

## Architecture and Azure operation

The current [architecture documentation](depi_flight_pipeline/docs/architecture/README.md)
covers all six team responsibilities, system/data flows, deployment, security,
validation and operating procedures. Use `start srvr.cmd` and `shutdown srvr.cmd`
on the configured operator computer to start services or deallocate the VM.
These launchers require private local connection settings and an authenticated
Azure CLI; a fresh clone must follow the deployment guide first.

## Setup

Start with [prerequisites and full setup](depi_flight_pipeline/README.md).
Docker Desktop with Linux containers, the documented images and a Talend Studio
standalone export are required for a fresh full installation. Generated Docker
volumes, databases, analytics caches, secrets, installed applications and the
private Studio workspace are deliberately excluded. Create sandbox secrets using
the [portal setup](depi_flight_pipeline/booking_portal/README.md).

For Python validation on Windows, create `.venv` with `py -3.12 -m venv .venv`.
Flight contract tests use the standard library and Java as documented in
[tests](depi_flight_pipeline/tests/README.md); container dependencies are installed
by the Dockerfiles. Do not install Airflow into the Windows Python environment.

For an already configured installation, double-click `open_rahhal_project.cmd`.
See [desktop launcher setup](depi_flight_pipeline/scripts/README.md) for local
paths. A fresh clone must supply its own Talend/JDK/workspace paths and build
the export first. Power BI needs its `AnalyticsFolder` parameter set to the
new machine's analytics export folder and a separate Desktop Refresh.

Automatic publication mirrors saved source files from the owner's checkout;
it does not publish runtime data. See [publication behavior](depi_flight_pipeline/scripts/README.md#public-github-synchronization).
