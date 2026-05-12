import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

import mlflow
import mlflow.sklearn
from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")


os.environ["MLFLOW_S3_ENDPOINT_URL"] = os.getenv(
    "S3_ENDPOINT", "https://storage.yandexcloud.net"
)
os.environ["AWS_ACCESS_KEY_ID"] = os.getenv("AWS_ACCESS_KEY_ID", "")
os.environ["AWS_SECRET_ACCESS_KEY"] = os.getenv("AWS_SECRET_ACCESS_KEY", "")
os.environ["MLFLOW_S3_IGNORE_TLS"] = "true"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

log = logging.getLogger(__name__)

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENT_NAME = os.getenv("EXPERIMENT_NAME", "telco_churn_classification")


@dataclass
class ModelInfo:
    model: object
    model_name: str
    model_version: str
    run_id: str
    feature_names: list = field(default_factory=list)


def load_champion_model() -> ModelInfo:
    """Загрузить champion-модель из MLflow по тегу model_status=champion."""

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    client = mlflow.tracking.MlflowClient()

    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        raise RuntimeError(f"mlflow experiment '{EXPERIMENT_NAME}' not found")

    runs = client.search_runs(
        experiment_ids=[experiment.experiment_id],
        filter_string="tags.model_status = 'champion'",
        order_by=["start_time DESC"],
        max_results=1,
    )

    if not runs:
        raise RuntimeError(
            "champion model not found. "
            "run training/train.py and training/validate.py first."
        )

    run = runs[0]
    run_id = run.info.run_id
    model_name = run.data.params.get("model_name", "unknown")
    version = run.data.tags.get("mlflow.runName", run_id[:8])

    model_uri = f"runs:/{run_id}/model"
    log.info(f"загрузка champion-модели: {model_uri}")
    model = mlflow.sklearn.load_model(model_uri)
    log.info(f"модель загружена: {model_name} (run_id={run_id})")


    feature_names_path = Path(__file__).parent.parent / "training" / "feature_names.txt"
    if feature_names_path.exists():
        feature_names = feature_names_path.read_text(encoding="utf-8").splitlines()
    else:
        feature_names = list(getattr(model, "feature_names_in_", []))

    return ModelInfo(
        model=model,
        model_name=model_name,
        model_version=version,
        run_id=run_id,
        feature_names=feature_names,
    )



