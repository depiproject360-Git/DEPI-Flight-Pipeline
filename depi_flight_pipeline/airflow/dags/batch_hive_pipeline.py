from datetime import datetime, timedelta

from airflow import DAG
from airflow.models.param import Param
from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.operators.bash import BashOperator

DEFAULT_ARGS = {
    "owner": "depi",
    "depends_on_past": False,
    "email_on_failure": False,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="hdfs_to_hive_batch_pipeline",
    default_args=DEFAULT_ARGS,
    description="Load flight data, enrich with external weather, build the booking star and publish analytics.",
    start_date=datetime(2025, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    params={'load_mode': Param('full', enum=['full', 'incremental'])},
    tags=["depi", "flights", "batch"],
) as dag:
    load_flight_tables = SparkSubmitOperator(
        task_id="load_flight_tables",
        application="/opt/airflow/spark_apps/batch_process_hive.py",
        conn_id="spark_default",
        name="depi-flight-batch-load",
        verbose=True,
        deploy_mode="client",
        conf={
            "spark.driver.host": "airflow-scheduler",
            "spark.driver.bindAddress": "0.0.0.0",
            "spark.cores.max": "1",
            "spark.hadoop.fs.defaultFS": "hdfs://namenode:9000",
            "spark.hadoop.hive.metastore.uris": "thrift://hive-metastore:9083",
            "spark.sql.hive.metastore.version": "3.1.3",
            "spark.sql.hive.metastore.jars": "path",
            "spark.sql.hive.metastore.jars.path": "file:///opt/hive-client/*.jar",
            "spark.sql.warehouse.dir": "hdfs://namenode:9000/user/hive/warehouse",
            "spark.executorEnv.HADOOP_CONF_DIR": "/opt/spark/conf/hadoop",
        },
    )

    register_streamed_bookings = SparkSubmitOperator(
        task_id="register_streamed_bookings",
        application="/opt/airflow/spark_apps/register_booking_events.py",
        conn_id="spark_default",
        name="depi-register-booking-events",
        application_args=['--mode', '{{ params.load_mode }}'],
        deploy_mode="client",
        conf=dict(load_flight_tables.conf),
    )

    fetch_airport_weather = BashOperator(
        task_id='fetch_airport_weather',
        bash_command='python /opt/airflow/scripts/fetch_airport_weather.py',
    )
    prepare_booking_reference = BashOperator(
        task_id='prepare_booking_reference',
        # Trailing space prevents BashOperator treating the command as a Jinja .sh template.
        bash_command='bash /opt/airflow/scripts/run_talend_reference.sh ',
    )
    build_booking_mart = SparkSubmitOperator(
        task_id='build_booking_mart',
        application='/opt/airflow/spark_apps/build_booking_mart.py',
        conn_id='spark_default', name='depi-booking-star-schema',
        deploy_mode='client', conf=dict(load_flight_tables.conf),
        application_args=['--mode', '{{ params.load_mode }}'],
    )
    read_committed_checkpoint = BashOperator(
        task_id='read_committed_checkpoint',
        bash_command='python /opt/airflow/scripts/load_analytics_postgres.py --export-state',
    )
    publish_analytics = BashOperator(
        task_id='publish_analytics',
        bash_command='python /opt/airflow/scripts/load_analytics_postgres.py',
    )
    load_flight_tables >> register_streamed_bookings >> fetch_airport_weather >> prepare_booking_reference >> read_committed_checkpoint >> build_booking_mart >> publish_analytics
