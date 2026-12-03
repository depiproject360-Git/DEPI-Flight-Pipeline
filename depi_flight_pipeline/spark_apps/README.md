# Spark applications

The existing batch/streaming/mart applications are documented in
[the flight component](../README.md), [streaming](../docs/kafka_streaming.md)
and [analytics](../docs/analytics_integration.md).

`build_payment_scale_dataset.py` adds an independent synthetic payment lifecycle
workload. It needs the existing Spark 3.5.1/Hadoop/Hive stack and no additional
pip dependency. Inputs are `--rows`, `--partitions`, `--run-id`; it generates
synthetic data with Spark SQL expressions (no personal/card data). Launch it with
`scripts/run_payment_big_data.ps1` as documented in
[Payment Big Data](../docs/payment_big_data.md). That guide records output paths,
readback validation, actual million-row evidence and Power BI import steps.

`build_booking_mart.py` now parses additive payment fields from raw event JSON,
validates the optional payment contract and preserves old events without those
fields. `fact_booking.payment_state` is the transaction state; static
`dim_payment.payment_status` remains reference data. Confirmed/Paid Card and Cash
transactions count as simulated collections; Pending/Failed/refund states do not.
Existing reference seed totals remain unchanged. Run the existing analytics
refresh and PostgreSQL publication validation as described in the component guide.

## International workload

`build_global_dataset.py` validates international Bronze/Silver/Gold and publishes bounded BI CSVs. Run `scripts/run_global_big_data.ps1`; see [contracts](../docs/global_bookings.md).
