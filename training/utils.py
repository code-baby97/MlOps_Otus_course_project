import logging
import os
from io import StringIO
from pathlib import Path
import boto3
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sklearn.metrics import (
    roc_auc_score,
    f1_score,
    precision_score,
    recall_score,
    confusion_matrix,
)

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


log = logging.getLogger(__name__)


S3_BUCKET         = os.getenv("S3_BUCKET", "telco-churn-data")
S3_ENDPOINT       = os.getenv("S3_ENDPOINT", "https://storage.yandexcloud.net")
AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_KEY    = os.getenv("AWS_SECRET_ACCESS_KEY")
PROCESSED_KEY     = "processed/telco_churn_processed.csv"


def get_s3_client():
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT,
        aws_access_key_id=AWS_ACCESS_KEY_ID,
        aws_secret_access_key=AWS_SECRET_KEY,
        region_name="ru-central1",
    )


def load_dataset() -> pd.DataFrame:
    log.info("загрузка датасета из s3-бакета")
    s3 = get_s3_client()
    obj = s3.get_object(Bucket=S3_BUCKET, Key=PROCESSED_KEY)
    df = pd.read_csv(StringIO(obj["Body"].read().decode("utf-8")))
    log.info(f"датасет загружен: {df.shape[0]} строк, {df.shape[1]} колонок")
    return df


def prepare_X_y(df: pd.DataFrame):
    target_col = "Churn"
    drop_cols = [c for c in ["customerID", "customer_id"] if c in df.columns]

    X = df.drop(columns=[target_col] + drop_cols, errors="ignore")
    y = df[target_col].astype(int)

    X = X.apply(pd.to_numeric, errors="coerce").fillna(0)

    features_path = Path(__file__).parent / "feature_names.txt"
    features_path.write_text("\n".join(X.columns))

    log.info(f"x: {X.shape}, y: {y.shape}, target rate: {y.mean():.2%}")
    return X, y


def compute_metrics(y_true, y_pred, y_prob) -> dict:
    auc = roc_auc_score(y_true, y_prob)
    gini = 2 * auc - 1
    f1 = f1_score(y_true, y_pred, zero_division=0)
    f1_weighted = f1_score(y_true, y_pred, average="weighted", zero_division=0)
    precision = precision_score(y_true, y_pred, zero_division=0)
    recall = recall_score(y_true, y_pred, zero_division=0)
    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = cm.ravel()

    return {
        "roc_auc":      round(auc, 4),
        "gini":         round(gini, 4),
        "f1":           round(f1, 4),
        "f1_weighted":  round(f1_weighted, 4),
        "precision":    round(precision, 4),
        "recall":       round(recall, 4),
        "tn":           int(tn),
        "fp":           int(fp),
        "fn":           int(fn),
        "tp":           int(tp),
    }


def bootstrap_auc_test(
    model_a,
    model_b,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    n_bootstrap: int = 1000,
    seed: int = 42,
) -> dict:

    rng = np.random.RandomState(seed)
    n = len(y_test)
    auc_diffs = []

    prob_a = model_a.predict_proba(X_test)[:, 1]
    prob_b = model_b.predict_proba(X_test)[:, 1]

    for _ in range(n_bootstrap):
        idx = rng.choice(n, size=n, replace=True)
        yt = y_test.iloc[idx]
        if yt.nunique() < 2:
            continue
        auc_a = roc_auc_score(yt, prob_a[idx])
        auc_b = roc_auc_score(yt, prob_b[idx])
        auc_diffs.append(auc_b - auc_a)

    auc_diffs = np.array(auc_diffs)
    observed_diff = (
        roc_auc_score(y_test, prob_b) - roc_auc_score(y_test, prob_a)
    )
    p_value = float(np.mean(auc_diffs <= 0))

    return {
        "observed_diff": round(observed_diff, 4),
        "p_value":       round(p_value, 4),
        "n_bootstrap":   n_bootstrap,
        "auc_candidate": round(roc_auc_score(y_test, prob_b), 4),
        "auc_champion":  round(roc_auc_score(y_test, prob_a), 4),
    }


