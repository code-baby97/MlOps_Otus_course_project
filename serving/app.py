import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    CONTENT_TYPE_LATEST,
    generate_latest,
)

import sys


load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

sys.path.insert(0, str(Path(__file__).parent))
from schemas import CustomerFeatures, PredictionResponse, HealthResponse
from model_loader import load_champion_model, ModelInfo

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

log = logging.getLogger(__name__)

PROM_REGISTRY = CollectorRegistry(auto_describe=True)

PREDICTIONS_TOTAL = Counter(
    "churn_predictions_total",
    "Общее количество предсказаний",
    ["model_name", "prediction"],
    registry=PROM_REGISTRY,
)

PREDICTION_LATENCY = Histogram(
    "churn_prediction_latency_seconds",
    "Задержка инференса, секунды",
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0],
    registry=PROM_REGISTRY,
)

CHURN_PROBABILITY = Histogram(
    "churn_probability_distribution",
    "Распределение вероятности оттока",
    buckets=[0.1 * i for i in range(1, 11)],
    registry=PROM_REGISTRY,
)

MODEL_VERSION_GAUGE = Gauge(
    "churn_model_info",
    "Информация о текущей champion-модели",
    ["model_name", "run_id"],
    registry=PROM_REGISTRY,
)


model_info: ModelInfo | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Загрузка champion-модели при старте приложения."""

    global model_info
    log.info("запуск сервиса, загрузка champion-модели")
    try:
        model_info = load_champion_model()
        MODEL_VERSION_GAUGE.labels(
            model_name=model_info.model_name,
            run_id=model_info.run_id,
        ).set(1)
        log.info(f"champion-модель загружена: {model_info.model_name}")
    except Exception as e:
        log.error(f"не удалось загрузить модель: {e}")
        raise

    yield

    log.info("завершение работы сервиса")


app = FastAPI(
    title="Telco Churn Prediction API",
    description="REST API для прогнозирования оттока клиентов телеком-оператора",
    version="1.0.0",
    lifespan=lifespan,
)


@app.post("/predict", response_model=PredictionResponse)
def predict(features: CustomerFeatures):
    """Сделать предсказание вероятности оттока для одного клиента."""

    if model_info is None:
        raise HTTPException(status_code=503, detail="модель не загружена")

    start_time = time.time()

    try:
        input_dict = features.dict()

        name_mapping = {

            "InternetService_Fiber_optic": "InternetService_Fiber optic",
 
            "Contract_Month_to_month": "Contract_Month-to-month",
            "Contract_One_year": "Contract_One year",
            "Contract_Two_year": "Contract_Two year",

            "PaymentMethod_Bank_transfer_automatic": "PaymentMethod_Bank transfer (automatic)",
            "PaymentMethod_Credit_card_automatic": "PaymentMethod_Credit card (automatic)",

            "MultipleLines_No_phone_service": "MultipleLines_No phone service",
        }

        raw_row: dict[str, float | int] = {}
        for pyd_name, value in input_dict.items():
            raw_name = name_mapping.get(pyd_name, pyd_name)
            raw_row[raw_name] = value

        # Формируем DataFrame с одной строкой и выравниваем по feature_names
        input_df = pd.DataFrame([raw_row])
        input_df = input_df.reindex(
            columns=model_info.feature_names,
            fill_value=0,
        )

        input_df = input_df.apply(pd.to_numeric, errors="coerce").fillna(0)

        churn_prob = float(model_info.model.predict_proba(input_df)[0][1])
        churn_pred = int(model_info.model.predict(input_df)[0])
        latency = time.time() - start_time

        # Обновление метрик Prometheus
        PREDICTIONS_TOTAL.labels(
            model_name=model_info.model_name,
            prediction=str(churn_pred),
        ).inc()
        PREDICTION_LATENCY.observe(latency)
        CHURN_PROBABILITY.observe(churn_prob)

        log.info(
            f"Предсказание: churn={churn_pred}, prob={churn_prob:.4f}, "
            f"latency={latency * 1000:.1f}ms"
        )

        return PredictionResponse(
            churn_prediction=churn_pred,
            churn_probability=round(churn_prob, 4),
            model_name=model_info.model_name,
            model_version=model_info.model_version,
            run_id=model_info.run_id,
        )

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"Ошибка инференса: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/health", response_model=HealthResponse)
def health():

    if model_info is None:
        raise HTTPException(status_code=503, detail="модель не загружена")

    return HealthResponse(
        status="ok",
        model_name=model_info.model_name,
        model_version=model_info.model_version,
        run_id=model_info.run_id,
    )


@app.get("/metrics")
def metrics():

    return Response(
        content=generate_latest(PROM_REGISTRY),
        media_type=CONTENT_TYPE_LATEST,
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.getenv("SERVING_PORT", "8080"))
    uvicorn.run("app:app", host="0.0.0.0", port=port, reload=False)


