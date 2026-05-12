import argparse
import logging
import os
import sys
import tempfile
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

os.environ["MLFLOW_S3_ENDPOINT_URL"]       = os.getenv("S3_ENDPOINT", "https://storage.yandexcloud.net")
os.environ["AWS_ACCESS_KEY_ID"]             = os.getenv("AWS_ACCESS_KEY_ID", "")
os.environ["AWS_SECRET_ACCESS_KEY"]         = os.getenv("AWS_SECRET_ACCESS_KEY", "")
os.environ["MLFLOW_S3_IGNORE_TLS"]          = "true"

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from xgboost import XGBClassifier

sys.path.insert(0, str(Path(__file__).parent))
from utils import load_dataset, prepare_X_y, compute_metrics


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)


MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENT_NAME     = "telco_churn_classification"
RANDOM_STATE        = 42
TEST_SIZE           = 0.2
CV_FOLDS            = 5


MODEL_CONFIGS = {
    "LogisticRegression": {
        "model": LogisticRegression(
            max_iter=1000,
            class_weight="balanced",
            C=1.0,
            solver="lbfgs",
            random_state=RANDOM_STATE,
        ),
        "params": {
            "C": 1.0,
            "max_iter": 1000,
            "class_weight": "balanced",
            "solver": "lbfgs",
        },
    },
    "RandomForest": {
        "model": RandomForestClassifier(
            n_estimators=200,
            max_depth=10,
            class_weight="balanced",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        "params": {
            "n_estimators": 200,
            "max_depth": 10,
            "class_weight": "balanced",
        },
    },
    "GradientBoosting": {
        "model": GradientBoostingClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            random_state=RANDOM_STATE,
        ),
        "params": {
            "n_estimators": 200,
            "max_depth": 4,
            "learning_rate": 0.05,
            "subsample": 0.8,
        },
    },
    "XGBoost": {
        "model": XGBClassifier(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.8,
            scale_pos_weight=2.7,
            use_label_encoder=False,
            eval_metric="auc",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),
        "params": {
            "n_estimators": 200,
            "max_depth": 4,
            "learning_rate": 0.05,
            "scale_pos_weight": 2.7,
        },
    }
}


def plot_confusion_matrix(cm, path: str):
    fig, ax = plt.subplots(figsize=(5, 4))
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    plt.colorbar(im, ax=ax)
    ax.set(
        xticks=[0, 1],
        yticks=[0, 1],
        xticklabels=["No churn", "Churn"],
        yticklabels=["No churn", "Churn"],
        xlabel="Predicted",
        ylabel="Actual",
        title="Confusion Matrix",
    )
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(cm[i, j]),
                    ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black")
    plt.tight_layout()
    plt.savefig(path, dpi=100)
    plt.close()


def plot_roc_curve(y_true, y_prob, model_name: str, auc: float, path: str):
    from sklearn.metrics import roc_curve
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.plot(fpr, tpr, label=f"{model_name} (AUC={auc:.3f})", lw=2)
    ax.plot([0, 1], [0, 1], "k--", lw=1)
    ax.set(xlabel="False Positive Rate", ylabel="True Positive Rate", title="ROC Curve")
    ax.legend()
    plt.tight_layout()
    plt.savefig(path, dpi=100)
    plt.close()


def plot_feature_importance(model, feature_names: list, path: str):
    if not hasattr(model, "feature_importances_"):
        return

    importance = model.feature_importances_
    indices = np.argsort(importance)[::-1][:20]
    top_names = [feature_names[i] for i in indices]
    top_vals = importance[indices]

    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(range(len(top_names)), top_vals[::-1], color="steelblue")
    ax.set_yticks(range(len(top_names)))
    ax.set_yticklabels(top_names[::-1], fontsize=9)
    ax.set_xlabel("Importance")
    ax.set_title("Top-20 Feature Importance")
    plt.tight_layout()
    plt.savefig(path, dpi=100)
    plt.close()


def train_and_log(
    model_name: str,
    config: dict,
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    seed: int = RANDOM_STATE,
) -> tuple:

    model = config["model"]
    params = config["params"]

    with mlflow.start_run(run_name=model_name) as run:
        log.info(f"обучение модели: {model_name}")

        mlflow.log_param("model_name", model_name)
        mlflow.log_param("random_seed", seed)
        mlflow.log_param("test_size", TEST_SIZE)
        mlflow.log_param("cv_folds", CV_FOLDS)
        mlflow.log_param("train_samples", len(X_train))
        mlflow.log_param("test_samples", len(X_test))
        mlflow.log_param("features_count", X_train.shape[1])
        for k, v in params.items():
            mlflow.log_param(k, v)

        cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=seed)
        cv_scores = cross_val_score(
            model, X_train, y_train, cv=cv, scoring="roc_auc", n_jobs=-1
        )
        mlflow.log_metric("cv_roc_auc_mean", round(cv_scores.mean(), 4))
        mlflow.log_metric("cv_roc_auc_std",  round(cv_scores.std(), 4))
        log.info(f"   cv AUC: {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")

        model.fit(X_train, y_train)

        y_pred = model.predict(X_test)
        y_prob = model.predict_proba(X_test)[:, 1]
        metrics = compute_metrics(y_test, y_pred, y_prob)

        for k, v in metrics.items():
            mlflow.log_metric(k, v)

        log.info(f"auc={metrics['roc_auc']}, f1={metrics['f1']}, "
                 f"precision={metrics['precision']}, recall={metrics['recall']}")

        with tempfile.TemporaryDirectory() as tmpdir:
            cm = np.array([
                [metrics["tn"], metrics["fp"]],
                [metrics["fn"], metrics["tp"]]
            ])
            cm_path = f"{tmpdir}/confusion_matrix.png"
            roc_path = f"{tmpdir}/roc_curve.png"
            fi_path  = f"{tmpdir}/feature_importance.png"

            plot_confusion_matrix(cm, cm_path)
            plot_roc_curve(y_test, y_prob, model_name, metrics["roc_auc"], roc_path)
            plot_feature_importance(model, list(X_train.columns), fi_path)

            mlflow.log_artifact(cm_path, artifact_path="plots")
            mlflow.log_artifact(roc_path, artifact_path="plots")
            if Path(fi_path).exists():
                mlflow.log_artifact(fi_path, artifact_path="plots")

        mlflow.sklearn.log_model(
            model,
            artifact_path="model",
            registered_model_name=f"telco_churn_{model_name.lower()}",
        )

        run_id = run.info.run_id
        log.info(f"  run id: {run_id}")

        return run_id, metrics["roc_auc"], model


def run_training(experiment_name: str = EXPERIMENT_NAME, seed: int = RANDOM_STATE):
    log.info("запуск обучения моделей")

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    mlflow.set_experiment(experiment_name)
    log.info(f"MLflow URI: {MLFLOW_TRACKING_URI}")
    log.info(f"название эксперимента: {experiment_name}")

    df = load_dataset()
    X, y = prepare_X_y(df)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, stratify=y, random_state=seed
    )
    log.info(f"train: {X_train.shape}, test: {X_test.shape}")
    log.info(f"Churn rate train: {y_train.mean():.2%}, test: {y_test.mean():.2%}")

    results = []
    for model_name, config in MODEL_CONFIGS.items():
        try:
            run_id, auc, model = train_and_log(
                model_name, config, X_train, X_test, y_train, y_test, seed
            )
            results.append({
                "model_name": model_name,
                "run_id":     run_id,
                "roc_auc":    auc,
                "model":      model,
            })
        except Exception as e:
            log.error(f"ошибка при обучении {model_name}: {e}")

    best = max(results, key=lambda x: x["roc_auc"])
    log.info("результаты обучения:")
    for r in sorted(results, key=lambda x: x["roc_auc"], reverse=True):
        marker = " ← BEST" if r["model_name"] == best["model_name"] else ""
        log.info(f"    {r['model_name']:25s}  auc={r['roc_auc']:.4f}{marker}")

    client = mlflow.tracking.MlflowClient()
    client.set_tag(best["run_id"], "model_status", "candidate")
    client.set_tag(best["run_id"], "best_model", "true")
    log.info(f"тег @candidate установлен на run: {best['run_id']} ({best['model_name']})")

    return results, best


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="обучение модели Telco Churn")
    parser.add_argument("--experiment", type=str,
                        default=EXPERIMENT_NAME, help="название MLflow эксперимента")
    parser.add_argument("--seed", type=int,
                        default=RANDOM_STATE, help="random seed")
    args = parser.parse_args()

    results, best = run_training(
        experiment_name=args.experiment,
        seed=args.seed,
    )
    log.info(f"лучшая модель: {best['model_name']} (auc={best['roc_auc']:.4f})")


