import argparse
import logging
import os
import sys
from pathlib import Path
import boto3
import pandas as pd
from dotenv import load_dotenv
from io import StringIO
from sklearn.preprocessing import MinMaxScaler


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)


load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


S3_BUCKET          = os.getenv("S3_BUCKET", "telco-churn-data")
S3_ENDPOINT        = os.getenv("S3_ENDPOINT", "https://storage.yandexcloud.net")
AWS_ACCESS_KEY_ID  = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY     = os.getenv("AWS_SECRET_ACCESS_KEY")

RAW_KEY            = "raw/WA_Fn-UseC_-Telco-Customer-Churn.csv"
PROCESSED_KEY      = "processed/telco_churn_processed.csv"

NUMERIC_COLS       = ["tenure", "MonthlyCharges", "TotalCharges"]
TARGET_COL         = "Churn"
DROP_COLS          = ["customerID"]


BINARY_YES_NO_COLS = [
    "Partner", "Dependents", "PhoneService", "PaperlessBilling",
    "OnlineSecurity", "OnlineBackup", "DeviceProtection",
    "TechSupport", "StreamingTV", "StreamingMovies", "SeniorCitizen",
]


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name="ru-central1",
    )


def read_csv_from_s3(bucket: str, key: str) -> pd.DataFrame:
    log.info(f"чтение датасета из s3-бакета по пути s3://{bucket}/{key}")
    s3 = get_s3_client()
    obj = s3.get_object(Bucket=bucket, Key=key)
    body = obj["Body"].read().decode("utf-8")
    df = pd.read_csv(StringIO(body))
    log.info(f"датасет загружен: {df.shape[0]} строк, {df.shape[1]} колонок")
    return df


def write_csv_to_s3(df: pd.DataFrame, bucket: str, key: str) -> None:
    log.info(f"датасет сохранен в s3-бакет по пути s3://{bucket}/{key}")
    s3 = get_s3_client()
    buffer = StringIO()
    df.to_csv(buffer, index=False)
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=buffer.getvalue().encode("utf-8"),
        ContentType="text/csv",
    )
    log.info(f"датасет сохранён: {df.shape[0]} строк, {df.shape[1]} колонок")


def drop_unused_columns(df: pd.DataFrame) -> pd.DataFrame:
    # удалить id
    cols_to_drop = [c for c in DROP_COLS if c in df.columns]
    df = df.drop(columns=cols_to_drop)
    log.info(f"   удалены столбцы: {cols_to_drop}")
    return df


def fix_total_charges(df: pd.DataFrame) -> pd.DataFrame:
    # nan в TotalCharges
    before = df["TotalCharges"].isna().sum()
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    after = df["TotalCharges"].isna().sum()
    if after > 0:
        df.loc[df["tenure"] == 0, "TotalCharges"] = 0.0
        df["TotalCharges"] = df["TotalCharges"].fillna(0.0)
    log.info(f"   TotalCharges: исправлено {after - before} пустых значений")
    return df


def fix_senior_citizen(df: pd.DataFrame) -> pd.DataFrame:
    # SeniorCitizen to str
    if df["SeniorCitizen"].dtype != object:
        df["SeniorCitizen"] = df["SeniorCitizen"].map({0: "No", 1: "Yes"})
        log.info("  SeniorCitizen: 0/1 → No/Yes")
    return df


def encode_target(df: pd.DataFrame) -> pd.DataFrame:
    # кодирование Churn
    df[TARGET_COL] = df[TARGET_COL].map({"Yes": 1, "No": 0})
    log.info(f"   Churn закодирована бинарно, распределение:\n{df[TARGET_COL].value_counts().to_dict()}")
    return df


def encode_binary_columns(df: pd.DataFrame) -> pd.DataFrame:
    # кодирование в бинарные фичи
    for col in BINARY_YES_NO_COLS:
        if col in df.columns:
            df[col] = df[col].map({"Yes": 1, "No": 0, "No phone service": 0, "No internet service": 0})
    log.info(f"   бинарные колонки закодированы: {BINARY_YES_NO_COLS}")
    return df


def encode_categorical_columns(df: pd.DataFrame) -> pd.DataFrame:
    # One-Hot Encoding для категориальных принаков
    cat_cols = [
        "gender", "MultipleLines", "InternetService",
        "Contract", "PaymentMethod",
    ]
    cat_cols_present = [c for c in cat_cols if c in df.columns]
    df = pd.get_dummies(df, columns=cat_cols_present, drop_first=False)
    log.info(f"   One-Hot Encoding применен к: {cat_cols_present}")
    log.info(f"   размерность датасета после OHE: {df.shape}")
    return df


def normalize_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    # MinMax для числовых фичей
    cols_to_scale = [c for c in NUMERIC_COLS if c in df.columns]
    scaler = MinMaxScaler()
    df[cols_to_scale] = scaler.fit_transform(df[cols_to_scale])
    log.info(f"   MinMax-нормализация применена к: {cols_to_scale}")
    return df


def validate_result(df: pd.DataFrame) -> None:
    # валидация
    assert df.isnull().sum().sum() == 0, "в датасете есть пропуски"
    assert TARGET_COL in df.columns, f"таргет '{TARGET_COL}' отсутствует"
    assert df[TARGET_COL].isin([0, 1]).all(), "таргет содержит значения помимо 0 и 1"
    assert len(df) > 0, "датасет пустой"
    log.info(f"   валидация пройдена успешно, {df.shape[0]} строк, {df.shape[1]} колонок")


def run_pipeline(input_path: str = None) -> pd.DataFrame:
    log.info("запуск предобработки датасета Telco Customer Churn")

    if input_path and input_path.startswith("s3://"):
        parts = input_path.replace("s3://", "").split("/", 1)
        bucket, key = parts[0], parts[1]
        df = read_csv_from_s3(bucket, key)
    else:
        df = read_csv_from_s3(S3_BUCKET, RAW_KEY)

    log.info(f"исходное распределение таргета Churn: {df['Churn'].value_counts().to_dict()}")

    steps = [
        (1, drop_unused_columns),
        (2, fix_total_charges),
        (3, fix_senior_citizen),
        (4, encode_target),
        (5, encode_binary_columns),
        (6, encode_categorical_columns),
        (7, normalize_numeric_columns),
    ]

    for step_name, step_fn in steps:
        log.info(f"запуск шага предобработки № {step_name}")
        df = step_fn(df)

    log.info("валидация полученного датасета")
    validate_result(df)

    # сохранение
    write_csv_to_s3(df, S3_BUCKET, PROCESSED_KEY)

    log.info(f"предобработка завершена")
    log.info(f"результат сохранен в s3-бакет по пути s3://{S3_BUCKET}/{PROCESSED_KEY}")

    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="предобработка датасета Telco Customer Churn")
    parser.add_argument(
        "--input",
        type=str,
        default=None,
        help="путь к датасету (локальный или s3-бакет)"
             "по-умолчанию берется из .env (S3_BUCKET + raw/...)",
    )
    args = parser.parse_args()

    try:
        run_pipeline(input_path=args.input)
    except Exception as e:
        log.error(f"предобработка завершилась с ошибкой: {e}")
        sys.exit(1)

