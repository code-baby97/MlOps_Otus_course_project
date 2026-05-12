import logging
import os
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import boto3
import pandas as pd
from dotenv import load_dotenv
from feast import FeatureStore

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
REPO_DIR = Path(__file__).parent


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name="ru-central1",
    )


def get_training_dataset() -> pd.DataFrame:

    log.info("получение датасета для обучения из Feature Store")

    s3 = get_s3_client()
    obj = s3.get_object(Bucket=S3_BUCKET, Key=PROCESSED_KEY)
    df = pd.read_csv(StringIO(obj["Body"].read().decode("utf-8")))

    if "customer_id" in df.columns:
        pass
    elif "customerID" in df.columns:
        df = df.rename(columns={"customerID": "customer_id"})
    else:
        df["customer_id"] = [f"customer_{i:04d}" for i in range(len(df))]

    df["event_timestamp"] = datetime.now(tz=timezone.utc)

    store = FeatureStore(repo_path=str(REPO_DIR))
    entity_df = df[["customer_id", "event_timestamp"]].copy()

    feature_vector = store.get_historical_features(
        entity_df=entity_df,
        features=[
            "customer_demographics_fv:SeniorCitizen",
            "customer_demographics_fv:Partner",
            "customer_demographics_fv:Dependents",
            "customer_demographics_fv:gender_Male",
            "customer_demographics_fv:gender_Female",
            "account_services_fv:tenure",
            "account_services_fv:PhoneService",
            "account_services_fv:OnlineSecurity",
            "account_services_fv:OnlineBackup",
            "account_services_fv:DeviceProtection",
            "account_services_fv:TechSupport",
            "account_services_fv:StreamingTV",
            "account_services_fv:StreamingMovies",
            "account_services_fv:MultipleLines_No",
            "account_services_fv:MultipleLines_Yes",
            "account_services_fv:MultipleLines_No phone service",
            "account_services_fv:InternetService_DSL",
            "account_services_fv:InternetService_Fiber optic",
            "account_services_fv:InternetService_No",
            "billing_fv:PaperlessBilling",
            "billing_fv:MonthlyCharges",
            "billing_fv:TotalCharges",
            "billing_fv:Contract_Month-to-month",
            "billing_fv:Contract_One year",
            "billing_fv:Contract_Two year",
            "billing_fv:PaymentMethod_Bank transfer (automatic)",
            "billing_fv:PaymentMethod_Credit card (automatic)",
            "billing_fv:PaymentMethod_Electronic check",
            "billing_fv:PaymentMethod_Mailed check",
        ],
    ).to_df()


    feature_vector = feature_vector.merge(
        df[["customer_id", "Churn"]],
        on="customer_id",
        how="left",
    )

    feature_vector = feature_vector.drop(
        columns=["customer_id", "event_timestamp"],
        errors="ignore",
    )

    log.info(
        f"датасет для обучения: {feature_vector.shape[0]} строк, "
        f"{feature_vector.shape[1]} колонок"
    )
    log.info(f"распределение таргета Churn: {feature_vector['Churn'].value_counts().to_dict()}")

    return feature_vector


if __name__ == "__main__":
    df = get_training_dataset()
    print(df.head())
    print(f"формат: {df.shape}")
    print(f"колонки: {df.columns.tolist()}")


