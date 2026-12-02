from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime

def test_function():
    print("🎉 Airflow is working correctly!")

with DAG(
    dag_id="test_airflow_dag",
    start_date=datetime(2024, 1, 1),
    schedule_interval=None,
    catchup=False
):
    test_task = PythonOperator(
        task_id="print_test",
        python_callable=test_function
    )
