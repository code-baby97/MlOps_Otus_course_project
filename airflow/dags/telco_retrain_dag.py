from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.python import BranchPythonOperator
from airflow.task.trigger_rule import TriggerRule



ENV = {
    "MLFLOW_TRACKING_URI": os.environ.get("MLFLOW_TRACKING_URI", ""),
    "S3_ENDPOINT": os.environ.get("S3_ENDPOINT", "https://storage.yandexcloud.net"),
    "AWS_ACCESS_KEY_ID": os.environ.get("AWS_ACCESS_KEY_ID", ""),
    "AWS_SECRET_ACCESS_KEY": os.environ.get("AWS_SECRET_ACCESS_KEY", ""),
    "EXPERIMENT_NAME": os.environ.get("EXPERIMENT_NAME", "telco_churn_classification"),
    "MIN_METRIC_DELTA": os.environ.get("MIN_METRIC_DELTA", "0.005"),
    "NAMESPACE": os.environ.get("NAMESPACE", "telco-churn"),
    "APP_NAME": os.environ.get("APP_NAME", "churn-serving"),
    "IMAGE_REPO": os.environ.get(
        "IMAGE_REPO",
        "cr.yandex/<REGISTRY_ID>/telco-churn-serving",
    ),

    "IMAGE_TAG": os.environ.get("IMAGE_TAG", "latest"),
    "MLFLOW_S3_IGNORE_TLS": os.environ.get("MLFLOW_S3_IGNORE_TLS", "true"),
}


PROJECT_DIR = os.environ.get("PROJECT_DIR", "/opt/airflow/dags/dags")

default_args = {
    "owner": "mlops",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(hours=2),
}


def branch_on_exit_code(**context) -> str:

    try:
        with open("/tmp/promote_exit_code") as f:
            code = int(f.read().strip())
    except Exception as e:
        print(f"[branch_on_exit_code] не удалось прочитать /tmp/promote_exit_code: {e}")
        code = 1

    print(f"[branch_on_exit_code] promote_champion.py exit code = {code}")

    if code == 0:
        return "rolling_update"
    else:
        return "skip_update"


with DAG(
    dag_id="telco_retrain_weekly",
    description="Еженедельное переобучение Telco Churn и раскатка чемпиона в K8s",
    default_args=default_args,

    schedule="0 2 * * 0",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["telco", "retrain", "mlflow", "k8s"],
) as dag:

    retrain_and_promote = BashOperator(
        task_id="retrain_and_promote",
        bash_command=(
            f"cd {PROJECT_DIR} && "
            "python training/promote_champion.py; "
            "echo $? > /tmp/promote_exit_code"
        ),
        env=ENV,
    )

    branch = BranchPythonOperator(
        task_id="check_if_should_rollout",
        python_callable=branch_on_exit_code,
    )

    rolling_update = BashOperator(
        task_id="rolling_update",
        bash_command=(
            f"cd {PROJECT_DIR} && "
            "bash k8s/rollout.sh ${IMAGE_TAG}"
        ),
        env=ENV,
    )

    skip_update = BashOperator(
        task_id="skip_update",
        bash_command='echo "rolling update пропущен: новая модель не стала чемпионом или произошла ошибка"',
    )

    notify_done = BashOperator(
        task_id="notify_done",
        bash_command='echo "DAG telco_retrain_weekly завершён: $(date)"',
        trigger_rule=TriggerRule.NONE_FAILED_MIN_ONE_SUCCESS,
    )

    retrain_and_promote >> branch >> [rolling_update, skip_update] >> notify_done

