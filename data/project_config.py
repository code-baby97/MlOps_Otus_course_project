from dataclasses import dataclass, field
from typing import Dict, List


# dataset
DATASET_FILENAME = "WA_Fn-UseC_-Telco-Customer-Churn.csv"
TARGET_COLUMN = "Churn"
ID_COLUMN = "customerID"

# feature groups
DEMOGRAPHIC_FEATURES: List[str] = [
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
]

SERVICE_FEATURES: List[str] = [
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
]

BILLING_FEATURES: List[str] = [
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
]

NUMERIC_FEATURES: List[str] = ["tenure", "MonthlyCharges", "TotalCharges"]

CATEGORICAL_FEATURES: List[str] = [
    "gender",
    "Partner",
    "Dependents",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
]

BINARY_FEATURES: List[str] = [
    "gender",
    "Partner",
    "Dependents",
    "PhoneService",
    "PaperlessBilling",
]

ALL_FEATURES: List[str] = DEMOGRAPHIC_FEATURES + SERVICE_FEATURES + BILLING_FEATURES


# metrics
@dataclass
class MetricThresholds:
    roc_auc_target: float = 0.85
    roc_auc_baseline: float = 0.83
    f1_target: float = 0.70
    recall_target: float = 0.80
    precision_target: float = 0.65
    gini_target: float = 0.70

    auc_degradation_threshold: float = 0.03

    psi_warning: float = 0.10
    psi_critical: float = 0.20

    ab_test_significance_level: float = 0.05


METRIC_THRESHOLDS = MetricThresholds()


# candidate modules

MODEL_CANDIDATES: Dict[str, dict] = {
    "LogisticRegression": {
        "class": "sklearn.linear_model.LogisticRegression",
        "params": {
            "C": 1.0,
            "class_weight": "balanced",
            "max_iter": 1000,
            "random_state": 42,
        },
        "role": "baseline",
    },
    "RandomForest": {
        "class": "sklearn.ensemble.RandomForestClassifier",
        "params": {
            "n_estimators": 200,
            "max_depth": 10,
            "class_weight": "balanced",
            "random_state": 42,
            "n_jobs": -1,
        },
        "role": "candidate",
    },
    "XGBoost": {
        "class": "xgboost.XGBClassifier",
        "params": {
            "n_estimators": 300,
            "max_depth": 6,
            "learning_rate": 0.05,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "scale_pos_weight": 3,
            "random_state": 42,
            "eval_metric": "auc",
            "use_label_encoder": False,
        },
        "role": "candidate",
    },
    "LightGBM": {
        "class": "lightgbm.LGBMClassifier",
        "params": {
            "n_estimators": 300,
            "max_depth": 6,
            "learning_rate": 0.05,
            "is_unbalance": True,
            "random_state": 42,
            "n_jobs": -1,
            "verbose": -1,
        },
        "role": "candidate",
    },
}


# s3 config
@dataclass
class S3Config:
    """Пути в S3-хранилище."""
    bucket: str = "telco-churn-data"
    raw_prefix: str = "raw/"
    processed_prefix: str = "processed/"
    models_prefix: str = "models/"
    predictions_prefix: str = "predictions/"

    @property
    def raw_path(self) -> str:
        return f"s3://{self.bucket}/{self.raw_prefix}"

    @property
    def processed_path(self) -> str:
        return f"s3://{self.bucket}/{self.processed_prefix}"

    @property
    def models_path(self) -> str:
        return f"s3://{self.bucket}/{self.models_prefix}"


S3_CONFIG = S3Config()


# mlflow config
MLFLOW_EXPERIMENT_NAME = "telco-churn"
MLFLOW_MODEL_NAME = "telco-churn-model"
MLFLOW_CHAMPION_ALIAS = "champion"
MLFLOW_CANDIDATE_ALIAS = "candidate"

MLFLOW_TAGS = {
    "project": "telco-churn-mlops",
    "dataset": "Telco Customer Churn",
    "task": "binary_classification",
}


# kuber configs
SERVING_CONFIG = {
    "api_port": 8080,
    "health_endpoint": "/health",
    "predict_endpoint": "/predict",
    "metrics_endpoint": "/metrics",
    "min_replicas": 4,
    "max_replicas": 6,
    "cpu_target_utilization": 70,
    "cpu_alert_threshold": 80,
    "latency_p99_threshold_ms": 500,
}


if __name__ == "__main__":
    print("конфигурация проекта")
    print(f"название датасета: {DATASET_FILENAME}")
    print(f"целевая переменная: {TARGET_COLUMN}")
    print(f"кол-во признаков: {len(ALL_FEATURES)}")
    print(f"  - демографические: {len(DEMOGRAPHIC_FEATURES)}")
    print(f"  - сервисные: {len(SERVICE_FEATURES)}")
    print(f"  - биллинговые: {len(BILLING_FEATURES)}")
    print(f"целевые метрики:")
    print(f"  - ROC-AUC target: {METRIC_THRESHOLDS.roc_auc_target}")
    print(f"  - f1 target: {METRIC_THRESHOLDS.f1_target}")
    print(f"  - recall target: {METRIC_THRESHOLDS.recall_target}")
    print(f"модели-кандидаты: {list(MODEL_CANDIDATES.keys())}")
    print(f"s3 bucket: {S3_CONFIG.bucket}")
    print(f"  - raw: {S3_CONFIG.raw_path}")
    print(f"  - processed: {S3_CONFIG.processed_path}")
    