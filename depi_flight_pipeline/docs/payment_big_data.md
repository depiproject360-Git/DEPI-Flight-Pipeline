# Payment Big Data: reproducible local benchmark

The online booking/payment database handles transactions; Spark/HDFS handles
large analytical datasets. A million records are not inserted through the
100-seat local flight inventory. The two paths have separate responsibilities.

## Run

Dependencies: the existing Docker Compose Spark 3.5.1 master/worker, HDFS,
Hive metastore and Airflow scheduler image. No new Python packages are needed.
From the flight component root:

```powershell
.\scripts\run_payment_big_data.ps1 -Rows 1000000 -Partitions 8 -RunId payments_demo_01
```

Always choose a fresh run ID. Existing HDFS data/evidence is never overwritten.
The script accepts 1–1,000,000,000 rows and 1–512 partitions; accepted parameters
are not a claim that all those volumes have been tested on this machine.

Input is deterministic **synthetic** payment lifecycle data generated with Spark
SQL/range, not Python loops, customer data or bank records. Each booking has an
initial Pending event and an outcome. Of each 10 bookings: 7 end Paid, 1 Failed,
1 Expired and 1 Refunded (with Paid -> RefundPending -> Refunded history).
Card/Cash alternate. Prices are 1500/3200 EGP stored as integer piastres.
Every twentieth initial event is repeated deliberately.

- **Bronze:** partitioned Parquet raw events, including deliberate duplicates.
- **Silver:** one latest event per booking using event_version; duplicates cannot
  multiply bookings or amounts. This synthetic version ordering differs from
  operational Kafka timestamp/partition/offset ordering.
- **Gold:** date/method/state aggregates for reporting; only the bounded Gold
  result is collected by the driver. Detailed rows remain in HDFS.
- Hive external tables use database `payment_scale`, with run-specific names.
- Readback checks reconcile event/unique-event counts, unique bookings, states,
  collected/refunded amounts and aggregate totals before producing PASS evidence.

Outputs:

```text
HDFS /user/hive/warehouse/payment_scale_runs/<run_id>/{bronze,silver,gold}
outputs/analytics/payment_scale_runs/<run_id>/validation.json
outputs/analytics/payment_powerbi/payment_gold.csv
```

The report is generated only after reconciliation. The CSV is published by atomic
file replacement after success, tagged with its run_id and synthetic_scale mode.
Generated Parquet/CSV files stay outside Git.

## Power BI payment page

The existing report's booking collected-amount metric receives updated payment
semantics after a mart refresh. The new scale CSV is a **separate import**; it
has not automatically been added to the existing PBIP visuals.

In Power BI Desktop, Get Data -> Text/CSV ->
`outputs/analytics/payment_powerbi/payment_gold.csv`. Use `event_date` as Date,
`bookings`/`amount_minor` as Whole Number. Create a page named **Payment Scale —
Synthetic**. Suggested measures (table renamed to `payment_gold`):

```dax
Payment Bookings = SUM(payment_gold[bookings])
Simulated Collected EGP =
    CALCULATE(SUM(payment_gold[amount_minor]), payment_gold[payment_state] = "Paid") / 100
Simulated Refunded EGP =
    CALCULATE(SUM(payment_gold[amount_minor]), payment_gold[payment_state] = "Refunded") / 100
```

Use cards for bookings/collected/refunded, a payment_state bar chart, an
`event_date` trend, and payment_method/run_id slicers. Keep synthetic scale figures
separate from operational booking totals. The Refunded figure is completed
refund principal, not a second subtraction from the already-net latest-Paid
collection measure. Failed/Expired amounts are not collected revenue.

## Scale interpretation

This is distributed Spark execution against HDFS on one local Docker host, with
partitioned columnar storage and bounded reporting output. It demonstrates data
engineering patterns and a measured workload, not terabyte capacity, bank
settlement, production HA or Kafka/API throughput. Larger runs need appropriate
worker memory/cores, partition sizing, retention, compaction, monitoring and
capacity measurement. Operational mart CSV exports still deliberately cap each
table at 100,000 rows; this scale path aggregates before exporting.

See [booking/payment setup and transaction security](../booking_portal/README.md).

## Measured result — 1 December 2026

[Saved validation evidence](payment_scale_validation_20261201.json), run
`payments_20261201_v2`: **PASS** for 1,000,000 bookings, 2,250,000 Bronze rows
(2,200,000 unique events + 50,000 deliberate repeats), 1,000,000 unique Silver
bookings and 70 Gold groups. Final states: 700,000 Paid; 100,000 each Failed,
Expired and Refunded. Collected principal: 1,305,000,000 simulated EGP; completed
refund principal: 235,000,000 simulated EGP. No actual money moved.

Readback reconciled all expected totals. Spark used 8 partitions, one executor
core / 512 MiB on the local worker. Elapsed application time was 143.45 seconds;
HDFS stored 50,795,776 compressed bytes across 87 files. These figures describe
this workload and environment, not a production throughput guarantee.
The initial `payments_20261201_v1` attempt failed at Hive registration because
its database location defaulted to a local path; its artifacts were preserved.
The successful v2 explicitly uses HDFS for the Hive database location.
