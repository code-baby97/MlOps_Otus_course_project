import logging
import os
import subprocess
import sys
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import boto3
import pandas as pd
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

log = logging.getLogger(__name__)

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

S3_BUCKET = os.getenv("S3_BUCKET", "telco-churn-data")
S3_ENDPOINT = os.getenv("S3_ENDPOINT", "https://storage.yandexcloud.net")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
PROCESSED_KEY = "processed/telco_churn_processed.csv"

FEATURES_DIR = Path(__file__).parent.parent / "data" / "features"
REPO_DIR = Path(__file__).parent


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name="ru-central1",
    )


def read_processed_dataset() -> pd.DataFrame:
    log.info("чтение предобработанного датасета из s3-бакета")
    s3 = get_s3_client()
    obj = s3.get_object(Bucket=S3_BUCKET, Key=PROCESSED_KEY)
    df = pd.read_csv(StringIO(obj["Body"].read().decode("utf-8")))
    log.info(f"датасет загружен: {df.shape[0]} строк, {df.shape[1]} колонок")
    return df


def force_numeric_binary_columns(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    binary_map = {
        "Yes": 1,
        "No": 0,
        "Male": 1,
        "Female": 0,
        "No internet service": 0,
        "No phone service": 0,
        True: 1,
        False: 0,
    }

    for col in df.columns:
        if df[col].dtype == "object":
            df[col] = df[col].replace(binary_map)

    int_cols = [
        "SeniorCitizen",
        "Partner",
        "Dependents",
        "PhoneService",
        "PaperlessBilling",
        "OnlineSecurity",
        "OnlineBackup",
        "DeviceProtection",
        "TechSupport",
        "StreamingTV",
        "StreamingMovies",
    ]

    float_cols = [
        "tenure",
        "MonthlyCharges",
        "TotalCharges",
    ]

    for col in int_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype("int64")

    for col in float_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0.0).astype("float32")

    ohe_prefixes = (
        "gender_",
        "MultipleLines_",
        "InternetService_",
        "Contract_",
        "PaymentMethod_",
    )

    for col in df.columns:
        if col.startswith(ohe_prefixes):
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype("int64")

    return df


def log_object_columns(df: pd.DataFrame, title: str) -> None:
    obj_cols = df.select_dtypes(include=["object"]).columns.tolist()
    if obj_cols:
        log.warning(f"{title}: найдены object-колонки: {obj_cols}")
        for col in obj_cols:
            sample = df[col].dropna().unique()[:10]
            log.warning(f"  {col}: sample={sample}")
    else:
        log.info(f"{title}: object-колонки отсутствуют")


def prepare_feature_dataframes(df: pd.DataFrame) -> None:
    FEATURES_DIR.mkdir(parents=True, exist_ok=True)

    df = df.copy()
    log_object_columns(df, "до фиксации типов")
    df = force_numeric_binary_columns(df)
    log_object_columns(df, "после фиксации типов")


    if "customer_id" in df.columns:
        pass
    elif "customerID" in df.columns:
        df = df.rename(columns={"customerID": "customer_id"})
    else:

        df["customer_id"] = [f"customer_{i:04d}" for i in range(len(df))]

    df["event_timestamp"] = pd.Timestamp.now(tz="UTC").floor("s")


    demo_cols = ["customer_id", "event_timestamp", "SeniorCitizen", "Partner", "Dependents"]
    gender_cols = [c for c in df.columns if c.startswith("gender_")]
    demo_cols += gender_cols
    demo_df = df[[c for c in demo_cols if c in df.columns]].copy()
    for col in demo_df.columns:
        if col not in ["customer_id", "event_timestamp"]:
            demo_df[col] = pd.to_numeric(demo_df[col], errors="coerce").fillna(0).astype("int64")
    demo_df.to_parquet(FEATURES_DIR / "demographics.parquet", index=False)
    log.info(f"demographics.parquet сохранён: {demo_df.shape[1]} колонок")


    service_cols = [
        "customer_id", "event_timestamp", "tenure",
        "PhoneService", "OnlineSecurity", "OnlineBackup",
        "DeviceProtection", "TechSupport", "StreamingTV", "StreamingMovies",
    ]
    ohe_service_cols = [
        c for c in df.columns
        if c.startswith("MultipleLines_") or c.startswith("InternetService_")
    ]
    service_cols += ohe_service_cols
    svc_df = df[[c for c in service_cols if c in df.columns]].copy()
    for col in svc_df.columns:
        if col in ["customer_id", "event_timestamp"]:
            continue
        if col == "tenure":
            svc_df[col] = pd.to_numeric(svc_df[col], errors="coerce").fillna(0.0).astype("float32")
        else:
            svc_df[col] = pd.to_numeric(svc_df[col], errors="coerce").fillna(0).astype("int64")
    svc_df.to_parquet(FEATURES_DIR / "services.parquet", index=False)
    log.info(f"services.parquet сохранён: {svc_df.shape[1]} колонок")


    billing_cols = [
        "customer_id", "event_timestamp",
        "PaperlessBilling", "MonthlyCharges", "TotalCharges",
    ]
    ohe_billing_cols = [
        c for c in df.columns
        if c.startswith("Contract_") or c.startswith("PaymentMethod_")
    ]
    billing_cols += ohe_billing_cols
    bill_df = df[[c for c in billing_cols if c in df.columns]].copy()
    for col in bill_df.columns:
        if col in ["customer_id", "event_timestamp"]:
            continue
        if col in ["MonthlyCharges", "TotalCharges"]:
            bill_df[col] = pd.to_numeric(bill_df[col], errors="coerce").fillna(0.0).astype("float32")
        else:
            bill_df[col] = pd.to_numeric(bill_df[col], errors="coerce").fillna(0).astype("int64")
    bill_df.to_parquet(FEATURES_DIR / "billing.parquet", index=False)
    log.info(f"billing.parquet сохранён: {bill_df.shape[1]} колонок")


def feast_apply() -> None:
    log.info("запуск feast apply")
    result = subprocess.run(
        ["feast", "apply"],
        cwd=str(REPO_DIR),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        log.error(f"feast apply завершился с ошибкой:\n{result.stderr}")
        sys.exit(1)
    log.info(f"feast apply успешно:\n{result.stdout}")


def feast_materialize() -> None:
    log.info("запуск feast materialize")
    start = "2020-01-01T00:00:00"
    end = datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    result = subprocess.run(
        ["feast", "materialize", start, end],
        cwd=str(REPO_DIR),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        log.error(f"feast materialize завершился с ошибкой:\n{result.stderr}")
        sys.exit(1)
    log.info(f"feast materialize успешно:\n{result.stdout}")


def main() -> None:
    log.info("инициализация Feature Store")
    df = read_processed_dataset()
    prepare_feature_dataframes(df)
    feast_apply()
    feast_materialize()
    log.info("Feature Store успешно инициализирован")


if __name__ == "__main__":
    main()



