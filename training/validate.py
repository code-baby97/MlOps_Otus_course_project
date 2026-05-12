import logging
import os
import sys
from pathlib import Path
import mlflow
import mlflow.sklearn
import pandas as pd
from dotenv import load_dotenv
from sklearn.model_selection import train_test_split

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")
sys.path.insert(0, str(Path(__file__).parent))
from utils import load_dataset, prepare_X_y, bootstrap_auc_test


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)


MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENT_NAME     = "telco_churn_classification"
P_VALUE_THRESHOLD   = 0.05
RANDOM_STATE        = 42
TEST_SIZE           = 0.2


def get_runs_by_tag(client, experiment_id: str, tag_key: str, tag_value: str):
    runs = client.search_runs(
        experiment_ids=[experiment_id],
        filter_string=f"tags.{tag_key} = '{tag_value}'",
        order_by=["start_time DESC"],
    )
    return runs


def load_model_from_run(run_id: str):
    model_uri = f"runs:/{run_id}/model"
    model = mlflow.sklearn.load_model(model_uri)
    log.info(f"модель загружена: {model_uri}")
    return model


def run_ab_validation():
    log.info("A/B валидация")

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    client = mlflow.tracking.MlflowClient()

    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        log.error(f"эксперимент '{EXPERIMENT_NAME}' не найден")
        sys.exit(1)

    exp_id = experiment.experiment_id

    candidate_runs = get_runs_by_tag(client, exp_id, "model_status", "candidate")
    if not candidate_runs:
        log.error("не найден ни один run с тегом model_status=candidate")
        sys.exit(1)

    candidate_run = candidate_runs[0]
    candidate_run_id = candidate_run.info.run_id
    candidate_auc = candidate_run.data.metrics.get("roc_auc", 0)
    log.info(f"candidate: run_id={candidate_run_id}, auc={candidate_auc:.4f}")

    champion_runs = get_runs_by_tag(client, exp_id, "model_status", "champion")

    if not champion_runs:
        log.info("champion не найден - candidate автоматически становится champion.")
        client.set_tag(candidate_run_id, "model_status", "champion")
        log.info(f"@champion установлен: run_id={candidate_run_id}")
        return

    champion_run = champion_runs[0]
    champion_run_id = champion_run.info.run_id
    champion_auc = champion_run.data.metrics.get("roc_auc", 0)
    log.info(f"champion: run_id={champion_run_id}, auc={champion_auc:.4f}")


    df = load_dataset()
    X, y = prepare_X_y(df)
    _, X_test, _, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=RANDOM_STATE
    )


    champion_model  = load_model_from_run(champion_run_id)
    candidate_model = load_model_from_run(candidate_run_id)


    log.info("запуск A/B теста")
    ab_result = bootstrap_auc_test(
        model_a=champion_model,
        model_b=candidate_model,
        X_test=X_test,
        y_test=y_test,
        n_bootstrap=1000,
    )

    log.info(f"auc Champion:  {ab_result['auc_champion']:.4f}")
    log.info(f"auc Candidate: {ab_result['auc_candidate']:.4f}")
    log.info(f"Разница auc:   {ab_result['observed_diff']:+.4f}")
    log.info(f"p-value:       {ab_result['p_value']:.4f}")


    with mlflow.start_run(run_name="AB_test_result", experiment_id=exp_id):
        mlflow.log_param("candidate_run_id", candidate_run_id)
        mlflow.log_param("champion_run_id",  champion_run_id)
        for k, v in ab_result.items():
            mlflow.log_metric(k, v)


    if ab_result["observed_diff"] > 0 and ab_result["p_value"] < P_VALUE_THRESHOLD:
        log.info("candidate статистически лучше champion - продвигается @champion.")
        client.set_tag(champion_run_id,   "model_status", "retired")
        client.set_tag(candidate_run_id,  "model_status", "champion")
        log.info(f"новый @champion: run_id={candidate_run_id}")
    else:
        log.info("candidate статистически не лучше champion - текущий champion остается")
        client.set_tag(candidate_run_id, "model_status", "rejected")
        log.info(f"@champion остается: run_id={champion_run_id}")


if __name__ == "__main__":
    run_ab_validation()


