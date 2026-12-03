# International synthetic bookings

Rahhal adds 104 fictional international route patterns over 26 airports in 20
countries, plus four original Egyptian flights. Europe and the Americas are
represented alongside Asia, Africa and Oceania. The 1,000 additional profiles
are named DemoTraveler / Synthetic. There are no genuine reservations, personal
records, live fares or bank charges. Some long-haul routes are hypothetical.

Airport codes, names and coordinates are attributed to OurAirports through
[datasets/airport-codes](https://github.com/datasets/airport-codes). The checked-in
`data/global_airport_provenance.json` records URL, acquisition time and SHA256.
IANA timezones are explicitly mapped; airport geography is separate from the
fictional schedules and prices.

## Catalog

From the repository root, with Python 3.12 (Windows needs the timezone package):

```powershell
.\.venv\Scripts\python.exe -m pip install -r depi_flight_pipeline/scripts/requirements-global.txt
.\.venv\Scripts\python.exe depi_flight_pipeline/scripts/build_global_catalog.py
```

This rebuilds international flight/fare/passenger/booking CSVs from the checked-in
airport subset, preserving the original Egyptian seeds. Only explicit
`--fetch-airports` reacquires airport geography. The portal filters departure
airport, destination and destination country, displays origin-local clocks,
prices routes server-side in scenario EGP and retains its v2 event/payment API.
No live currency conversion or ticket issuance is connected. The Kafka producer
also reads international references and their own fare/timezone.

## Talend and operational mart

The existing Studio export validates both the original four bookings and 1,000
international bookings in separate runs. The global run uses a temporary merged
reference directory; prepared rows/audit are compared with input before separate
publication. No new export is needed for the generalized transformation.

Airflow loads international flight/passenger Hive tables. The mart merges
dimensions and adds `international_reference` booking keys. Original reconciliation
remains four bookings / 7,600 EGP fares / 4,700 EGP simulated collection. Global
reference totals are independently reconciled against their CSV. Travel dates
use the departure airport's local timezone rather than universal Cairo time.
External weather still covers Egyptian samples; international weather is Unknown,
not fabricated or copied from Egypt. Consequently weather-coverage cards can fall.

Run `scripts/load_data_to_hdfs.ps1`, then `scripts/refresh_flight_analytics.ps1`,
then Refresh Power BI after PASS.

## Distributed workload

From the component root with the existing Spark 3.5.1/Hadoop/Hive stack:

```powershell
.\scripts\run_global_big_data.ps1 -Rows 5000000 -Partitions 16 -RunId global_demo_01
```

Use a fresh ID for every attempt. Five million bookings imply 11,050,000 Bronze
rows including 250,000 deliberate repeats. Final states are 82% Confirmed/Paid,
8% Cancelled/Refunded, 5% Pending, 3% Failed and 2% Expired. Refunds have explicit
Pending -> Paid -> RefundPending -> Refunded histories. Distributions are scenario
assumptions, not observations from an airline.

Deterministic hashes model hub-weighted demand, six travel months, 1–180 day
booking leads, cabin mix (80/15/5), channels (65/25/10), fare variation and delays.
Passenger keys are synthetic. Flight IDs are reusable route patterns rather than
millions of distinct departures. Spark SQL expressions avoid Python UDFs.

- Bronze: lifecycle Parquet with flight IDs; geography is rejoined after deduplication.
- Silver: one latest event-version per booking, with international route metadata.
- Gold: month/route/country/status aggregates, limited to 10,000 serving groups.
- HDFS: `/user/hive/warehouse/global_booking_runs/<run_id>/`.
- Hive: `global_bookings.{bronze,silver,gold}_<run_id>`.
- Evidence: `outputs/analytics/global_runs/<run_id>/validation.json`.
- Power BI input: `outputs/analytics/global_powerbi/global_gold.csv`.

Readback reconciles events/unique events, bookings/unique bookings, all statuses,
route coverage and exact integer-piastre fare/paid/refund totals. Only bounded Gold
is collected and atomically published after validation; detailed data stays on
HDFS and out of Git. The generator does not flood portal inventory or Kafka.
The separate operational mart retains its 100,000-row export limit.

`powerbi/add_global_page.py` adds isolated `global_gold` and **Global Bookings -
Synthetic** definitions without rebuilding existing pages. Weighted measures sum
Gold bookings and monetary aggregates; other datasets remain separate to avoid
double counting. Reopen the PBIP after definition changes, then Refresh and Save.
Already-open Desktop sessions do not automatically reload edited files.

## Validation and boundaries

Run `python -m unittest discover -s depi_flight_pipeline/tests -v`; the portal
integration command is in its README. New checks cover route foreign keys,
cross-timezone duration, partial-cycle totals, international pricing and payment.
The original smoke run `global_smoke_20261202` passed stored readback for 10,000
bookings, 22,100 events, 104 routes, 20 origin countries and 1,507 Gold groups.

A large run is complete only when its own validation evidence says PASS. The
first five-million attempt was interrupted by a full Windows C drive / Docker
failure; its partial HDFS artifacts are preserved. Data-layout changes reduce
temporary shuffle storage, and recovery uses a new run ID.

The replacement `global_5m_v2_20261202` completed with PASS: 5,000,000 distinct
bookings, 11,050,000 Bronze events, 10,800,000 unique lifecycle events, 104 routes,
20 origin countries and 3,120 Gold groups. Persisted outputs occupy 470,931,761
bytes across 201 files. Exact status and money totals are recorded in
[scale validation evidence](global_scale_validation_20261203.json).

The disk incident also affected streaming files. Damaged files and the final
checkpoint tail were quarantined under `/recovery/disk_full_20261202`; no zeroed
data was certified by replacing checksums. Replay from Kafka offset 47,973
through 48,066 was independently read back: all 94 offsets appeared exactly once
and were valid. HDFS fsck reported HEALTHY for the active stream, checkpoint and
reference input paths. Quarantined forensic and failed-run artifacts remain
outside the production input paths.

The full operational DAG subsequently passed on 3 December, including the
Studio-exported Talend job, Spark star validation and PostgreSQL publication.
Snapshot `20261203T120622856568Z` contains 49,067 operational bookings. Its 1,000
international reference bookings reconcile independently to 27,362,700 EGP total
fares, 80 cancellations and 22,102,100 EGP simulated collections in PostgreSQL.
See [operational readback](global_operational_validation_20261203.json).
These operational totals and the five-million scale dataset are separate.

This is synthetic distributed processing on one Docker host, not evidence of
live airline/bank integration, production HA, Kafka/API throughput, multi-machine
speedup or terabyte capacity.
