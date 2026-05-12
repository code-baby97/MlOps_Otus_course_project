import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)


os.environ.setdefault("MLFLOW_S3_ENDPOINT_URL", os.getenv("S3_ENDPOINT", "https://storage.yandexcloud.net"))
os.environ.setdefault("AWS_ACCESS_KEY_ID", os.getenv("AWS_ACCESS_KEY_ID", ""))
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", os.getenv("AWS_SECRET_ACCESS_KEY", ""))
os.environ.setdefault("MLFLOW_S3_IGNORE_TLS", "true")

import mlflow
from mlflow.tracking import MlflowClient

sys.path.insert(0, str(PROJECT_ROOT / "training"))
from train import run_training


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENT_NAME = os.getenv("EXPERIMENT_NAME", "telco_churn_classification")
MIN_METRIC_DELTA = float(os.getenv("MIN_METRIC_DELTA", "0.005"))


def get_champion_auc(client: MlflowClient) -> tuple[float | None, str | None]:

    for mv in client.search_model_versions(""):
        aliases = mv.aliases or []
        if "champion" in aliases:
            run = client.get_run(mv.run_id)
            auc = run.data.metrics.get("roc_auc")
            return auc, mv.run_id
    return None, None


def promote_champion(client: MlflowClient, best: dict) -> bool:

    champ_auc, champ_run = get_champion_auc(client)
    new_auc = best.get("roc_auc")
    model_name = best.get("model_name")
    run_id = best.get("run_id")

    if new_auc is None or model_name is None or run_id is None:
        log.error("в best не хватает полей (roc_auc / model_name / run_id) – пропускаем промоут")
        return False

    model_key = f"telco_churn_{model_name.lower()}"

    log.info("champion ROC-AUC : %s (run: %s)", champ_auc, champ_run)
    log.info("candidate ROC-AUC: %.4f (model: %s)", new_auc, model_key)


    if champ_auc is None or new_auc >= champ_auc + MIN_METRIC_DELTA:
        versions = client.search_model_versions(f"name = '{model_key}'")
        versions = sorted(versions, key=lambda v: int(v.version), reverse=True)
        if not versions:
            log.error("нет версий модели %s в registry – нечего промоутить", model_key)
            return False

        latest_version = versions[0].version
        client.set_registered_model_alias(model_key, "champion", latest_version)
        client.set_tag(run_id, "model_status", "champion")
        log.info("promoted %s v%s → @champion", model_key, latest_version)
        return True

    log.info(
        "candidate (%.4f) не превышает champion (%.4f) + delta (%.4f) – промоут пропущен.",
        new_auc,
        champ_auc,
        MIN_METRIC_DELTA,
    )
    return False


def main() -> None:

    #   0 – чемпион обновлён (rolling update можно делать)
    #   2 – модель не лучше/нечего промоутить (rolling update пропускаем)
    #   1 – фатальная ошибка
    try:
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        client = MlflowClient()

        log.info("запуск переобучения (experiment=%s, tracking_uri=%s)", EXPERIMENT_NAME, MLFLOW_TRACKING_URI)
        results, best = run_training(experiment_name=EXPERIMENT_NAME)

        if not results:
            log.error("обучение не дало ни одного успешного результата – rolling update пропущен")
            sys.exit(2)

        log.info("проверка метрик и промоут чемпиона")
        promoted = promote_champion(client, best)

        sys.exit(0 if promoted else 2)

    except Exception as e:
        log.exception("фатальная ошибка в процессе переобучения/промоута: %s", e)
        sys.exit(1)


if __name__ == "__main__":
    main()



