# Flight analytics Power BI report

For the additive local/Azure PostgreSQL DirectQuery candidate, prerequisites,
gateway requirements and verification, see [DirectQuery setup](directquery.md).
The existing saved and published reports below remain Import until a candidate
is validated and published.

For the Egyptian Arabic walkthrough of all four pages, metrics, filters and a
defense presentation script, see [شرح التقرير](report_explanation_eg.md).

## International synthetic bookings (3 December 2026)

The additive `global_gold` table and **Global Bookings - Synthetic** page import
`AnalyticsFolder & "global_powerbi/global_gold.csv"`. The latest validated run
contains 5,000,000 bookings across 104 routes and 20 origin countries, served as
3,120 weighted aggregate rows. Measures sum bookings, collections and completed
refunds; the cancellation rate is weighted by bookings. Scenario currency is EGP.
This dataset is separate from operational portal totals and the older scale page.
See [generation and evidence](../docs/global_bookings.md).

Reopen `FlightAnalytics.pbip` after the definition update, then Refresh and Save.
The ten new page definitions passed their official Microsoft JSON schemas.
On 4 December, the open Desktop model's AnalyticsFolder binding and twelve DAX
results matched the current exports: 50,865 operational bookings and the separate
5,000,000-booking global run. The Global Bookings page rendered 5M bookings,
8.0% cancellations, collections/refunds, monthly and destination charts and trace
rows. See [live-model evidence](../docs/powerbi_refresh_validation_20261204.json)
and the [repeatable read-only check](../scripts/README.md#verify-the-latest-power-bi-import).
The verifier is read-only. The refreshed Desktop project was subsequently saved
on 4 December after user approval; the application confirmed its saved state.

## Big Data scale page (29 November 2026)

The existing report now includes **Big Data - Synthetic Scale**, importing
`AnalyticsFolder & "scale_powerbi/scale_gold.csv"`. The `scale_gold` table is
intentionally unrelated to the operational fact table: its weighted measures
sum Gold booking counts, rather than counting aggregate rows. Total fares
include all statuses and are not collected revenue.

`scripts/run_big_data.ps1` now publishes this file automatically after the
persisted Bronze/Silver/Gold checks pass. The publisher reads HDFS Gold, limits
serving to 10,000 groups, reconciles bookings/cancellations/fares against the
PASS run evidence, and atomically replaces one complete CSV snapshot. The
validated million-booking run published 56 groups, 100,000 cancellations and
250,000,000 EGP total synthetic fares. Refresh Desktop after publishing.
This remains an import snapshot; no gateway or cloud publication is configured.

The additive `add_scale_page.py` installer preserves existing pages and model
tables. Do not run the original bootstrap builder over the saved TMDL model.
The original operational measures and scale measures describe different datasets.

Verified in Power BI Desktop on 29 November 2026: all nine tables refreshed;
the new page rendered 1M bookings, 100K cancelled, 10.0% cancellations and
250.00M EGP total fares for `scale_v03_20261129c`. The date chart, status chart
and aggregate trace table rendered, and the PBIP was saved. All 29 PBIR JSON
definitions passed the official Microsoft schemas. The publisher completed
against the existing HDFS Gold on Spark with exit code zero. The eleven
reference/weather/scale contract tests and two serving gate tests passed.

Prepared for the DEPI flight team. Run the analytics DAG successfully before
opening `FlightAnalytics.pbip` in Power BI Desktop. This component is independent
of the sales Power BI example at the repository root.

The PBIP project contains a Desktop-saved TMDL semantic model and a PBIR
report definition, with four pages, ten business tables, eight operational
relationships (destination airport inactive) and operational/weighted scale measures. Data is imported from the actual Spark
mart CSV outputs. `AnalyticsFolder` is the model's Power Query path parameter.
No cloud account or gateway is required for local file refresh.

The saved project can be reopened directly; do not regenerate it. Power BI
Desktop saved it in TMDL format on 25 November 2026. The original initial-project
generator below produces TMSL and now refuses to overwrite a saved TMDL project:

```powershell
.\.venv\Scripts\python.exe depi_flight_pipeline/powerbi/build_powerbi_project.py
```

The builder uses only Python's standard library. It is an initial bootstrap
tool; keep the saved report/model definitions for normal use. On another
computer, edit the `AnalyticsFolder` parameter in Power BI Desktop to that
computer's `depi_flight_pipeline/outputs/analytics/` folder (trailing slash).

## Refresh

From the flight component root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\refresh_flight_analytics.ps1
```

After PASS, open the PBIP and click **Refresh** in Power BI. CSV import is a
snapshot, not DirectQuery or live streaming. Do not refresh the report while a
mart build is replacing export files. Published scheduled refresh would need an
appropriately configured local gateway, credentials and access policy; this task
does not publish the report.

## Metric definitions

- Bookings: latest row per source and booking ID. Batch IDs and Kafka IDs have
  separate namespaces. Status updates are ordered by Kafka timestamp, partition,
  offset, then event ID; the current topic has one partition.
- Cancellation rate: cancelled bookings / all selected bookings, not cancelled
  flights / flights.
- Collected EGP: fare of Confirmed bookings assigned to the synthetic Card/Paid
  payment reference. No currency conversion, real receipts or refund lifecycle
  is claimed; unknown legacy fares are not invented.
- Weather coverage: selected bookings matched to airport/date daily external
  weather / selected bookings. Legacy US events can lack a weather match.
- On time booking rate: bookings on Completed flights with actual departure
  within 15 minutes of scheduled departure / eligible bookings. This is booking
  weighted and must not be presented as a distinct-flight OTP metric.
- Mean departure delay: the signed departure delay of those Completed flight
  bookings with known timestamps. Missing/in-progress flights are excluded.

Weather is daily Open-Meteo ERA5 reanalysis, not an observation at the instant of
departure and not proof of a causal relationship with delay. Data sources retain
synthetic passenger/booking attributes. See `measures.dax` and the mart manifest.

See [Microsoft PBIR documentation](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-report)
and [model definitions](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-dataset).

## Verification on 23 November 2026

The saved Spark/PostgreSQL snapshot contained 973 bookings, of which 180 had
complete details and external weather matches. All six DAG tasks passed.
All 20 PBIR definition files passed the official Microsoft JSON schemas, and
the installed Microsoft Analysis Services TOM deserializer parsed the semantic
model with eight tables and eight relationships. Power BI Desktop subsequently opened `FlightAnalytics.pbip`, refreshed all eight
CSV tables successfully and rendered both report pages. The overview displayed
973 bookings, 20.3% cancellations, 36,900 EGP collected synthetic fares and 18.5%
weather coverage. Selecting `batch` in the source slicer reconciled to four
bookings, 25.0% cancellations, 4,700 EGP and 100.0% weather coverage. Clearing
the slicer restored the full snapshot. The weather/quality page displayed the
external weather grid, booking trace, 18.5% complete details, 100.0% eligible
on-time booking rate and 5.9 minutes mean departure delay. The project was saved
in its existing TMSL format after inspection.

This verifies local Desktop refresh, page rendering and the tested source
filter for snapshot `20261123T092833412228Z`; cloud refresh/publication and
Talend Studio execution were not tested. At the inspected fit-to-page zoom,
the long average-delay card title leaves its category label partly clipped;
the value is visible. Large legacy booking IDs appear in scientific notation
in the trace table. These presentation limitations remain for report polish.
