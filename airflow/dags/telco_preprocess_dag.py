from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator, BranchPythonOperator
from airflow.operators.bash import BashOperator
from airflow.operators.empty import EmptyOperator
from airflow.utils.trigger_rule import TriggerRule
import boto3
import logging
import os
import sys


log = logging.getLogger(__name__)


PROJECT_ROOT  = "/opt/airflow/project"
SRC_DIR       = f"{PROJECT_ROOT}/src"
S3_BUCKET     = os.getenv("S3_BUCKET", "telco-churn-data")
S3_ENDPOINT   = os.getenv("S3_ENDPOINT", "https://storage.yandexcloud.net")
RAW_KEY       = "raw/WA_Fn-UseC_-Telco-Customer-Churn.csv"

DEFAULT_ARGS = {
    "owner":            "mlops",
    "depends_on_past":  False,
    "retries":          2,
    "retry_delay":      timedelta(minutes=5),
    "email_on_failure": False,
    "email_on_retry":   False,
}


def check_raw_file_exists(**context):

    s3 = boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        region_name="ru-central1",
    )
    try:
        s3.head_object(Bucket=S3_BUCKET, Key=RAW_KEY)
        log.info(f"файл найден по пути s3://{S3_BUCKET}/{RAW_KEY}")
        return "run_preprocess"
    except Exception as e:
        log.error(f"файл не найден по пути s3://{S3_BUCKET}/{RAW_KEY}, ошибка: {e}")
        return "notify_file_missing"


def run_preprocess(**context):

    sys.path.insert(0, SRC_DIR)
    from preprocess import run_pipeline
    run_pipeline()
    log.info("предобработка датасета завершена")


with DAG(
    dag_id="telco_preprocess_daily",
    description="конвейер предобработки данных Telco Churn",
    schedule="@daily",
    start_date=datetime(2025, 1, 1),
    catchup=False,
    default_args=DEFAULT_ARGS,
    tags=["telco", "preprocessing", "mlops"],
) as dag:

    check_raw_file = BranchPythonOperator(
        task_id="check_raw_file_in_s3",
        python_callable=check_raw_file_exists,
    )

    notify_file_missing = EmptyOperator(
        task_id="notify_file_missing",
    )

    preprocess_task = PythonOperator(
        task_id="run_preprocess",
        python_callable=run_preprocess,
    )

    notify_success = BashOperator(
        task_id="notify_success",
        bash_command=(
            'echo "[SUCCESS] предобработка завершена'
            'датасет готов: s3://{{ var.value.s3_bucket }}/processed/"'
        ),
    )

    notify_failure = BashOperator(
        task_id="notify_failure",
        bash_command='echo "[FAILURE] конвейер предобработки завершился с ошибкой"',
        trigger_rule=TriggerRule.ONE_FAILED,
    )

    check_raw_file >> [preprocess_task, notify_file_missing]
    preprocess_task >> notify_success
    preprocess_task >> notify_failure

