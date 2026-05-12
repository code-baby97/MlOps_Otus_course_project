# Telco Customer Churn MLOps Project

Автоматизация MLOps‑процесса для модели прогнозирования оттока клиентов телеком‑оператора на основе датасета **Telco Customer Churn**

Датасет доступен по ссылке: https://www.kaggle.com/datasets/blastchar/telco-customer-churn

Проект реализует ML‑конвейер:

- инфраструктура и хранение данных в облаке (Terraform, Object Storage);
- препроцессинг и Feature Store (Feast);
- обучение и валидация с MLflow;
- REST API для инференса (FastAPI);
- CI/CD через GitHub Actions (build → test → Docker → k8s);
- регулярное переобучение через Airflow и rollout champion‑модели;
- мониторинг и алертинг (Prometheus + Alertmanager).

---

## Структура проекта

```bash
.
├── .github/
│   └── workflows/
│       └── ci-cd.yml              # GitHub Actions pipeline для тестов, сборки и деплоя
├── airflow/
│   └── dags/
│       ├── telco_preprocess_dag.py  # DAG препроцессинга и обработки данных
│       └── telco_retrain_dag.py     # DAG для переобучения и rollout champion-модели
├── data/
│   └── project_config.py          # глобальные константы и пути проекта
├── features/
│   ├── entities.py                # Feast Entity: customer_id
│   ├── feature_store.py           # генерация parquet-файлов и materialize
│   ├── feature_store.yaml         # конфигурация Feast проекта
│   ├── feature_views.py           # FeatureView'ы (demographics/services/billing)
│   └── get_features.py            # выборка фичей для обучения
├── infra/
│   ├── main.tf
│   ├── outputs.tf
│   ├── provider.tf
│   ├── terraform.tfvars.example   # пример переменных Terraform
│   └── variables.tf
├── k8s/
│   ├── configmap.yaml             # ConfigMap для сервиса
│   ├── deployment.yaml            # Deployment REST API
│   ├── hpa.yaml                   # HPA по CPU/нагрузке
│   ├── namespace.yaml             # namespace telco-churn
│   ├── rollout.sh                 # rollout Deployment в k8s
│   ├── service.yaml               # сервис для API
│   └── telco-api-service.yaml     
├── monitoring/
│   ├── alertmanager.yml.example   # шаблон конфига Alertmanager без секретов
│   ├── prometheus.yml             # конфигурационный файл Prometheus
│   └── prometheus-alerts.yml      # правила алертов Prometheus
├── notebooks/
│   └── eda.ipynb                  # разведочный анализ данных
├── serving/
│   ├── app.py                     # FastAPI API для инференса
│   ├── Dockerfile                 # Docker-образ сервиса
│   ├── model_loader.py            # загрузка champion-модели из MLflow
│   ├── requirements.txt           # зависимости сервиса
│   └── schemas.py                 # Pydantic-схемы запросов/ответов
├── src/
│   ├── create_k8s_cluster.sh      # создание k8s-кластера (в облаке)
│   ├── deploy_serving.sh          # деплой сервиса в k8s (обёртка руллаута)
│   ├── load_test_hpa.sh           # нагрузочное тестирование и проверка HPA
│   ├── load_test_payload.json     # пример payload для нагрузочного теста
│   ├── preprocess.py              # batch-препроцессинг и выгрузка в S3
│   ├── push_serving_image.sh      # сборка и push Docker-образа
│   ├── setup_managed_airflow.sh   # развёртывание Managed Airflow
│   └── upload_to_s3.sh            # загрузка исходного CSV в Object Storage
├── tests/
│   ├── test_api.py                # тесты REST API
│   └── test_model.py              # тесты модели/фичей
├── training/
│   ├── promote_champion.py        # retrain + промоут нового чемпиона в MLflow
│   ├── train.py                   # обучение моделей и логирование в MLflow
│   ├── utils.py                   # загрузка датасета, подготовка X/y, метрики
│   └── validate.py                # A/B-тест candidate vs champion
├── pyproject.toml / requirements.txt
├── env.example / env.k8s.example
└── uv.lock
```

---

## Основные компоненты

### CI/CD (`.github/workflows/ci-cd.yml`)

GitHub Actions pipeline, который:

- запускает тесты (`pytest` для `tests/test_model.py`, `tests/test_api.py`);
- собирает Docker‑образ из `serving/Dockerfile`;
- пушит образ в контейнерный registry;
- триггерит деплой в k8s .


### Данные и препроцессинг

- `src/upload_to_s3.sh` — загрузка raw CSV в Object Storage (`S3_BUCKET`).
- `src/preprocess.py` — чтение raw из S3, очистка/фичеинжениринг, сохранение `processed/telco_churn_processed.csv` обратно в S3.
- `airflow/dags/telco_preprocess_dag.py` — DAG, который автоматизирует этот процесс по расписанию.

### Feature Store (Feast)

- `features/feature_store.yaml` — конфигурация Feast.
- `features/entities.py` — entity `customer_id`.
- `features/feature_views.py` — FeatureView’ы: демография, сервисы, биллинг.
- `features/feature_store.py` — нарезка parquet‑файлов по фичам, materialize.
- `features/get_features.py` — сбор фичей из Feature Store для обучения модели.

### Обучение и валидация (MLflow)

- `training/utils.py` — загрузка обработанного датасета из S3, расчет метрик.
- `training/train.py` — обучение нескольких моделей (LogisticRegression, RandomForest, GradientBoosting, XGBoost), логирование в MLflow (эксперимент `telco_churn_classification`), выбор лучшей по ROC‑AUC и тег `model_status=candidate`.
- `training/validate.py` — тест champion vs candidate по ROC‑AUC (bootstrap‑тест); при статистически значимом улучшении обновляет champion и теги `model_status` в MLflow.
- `training/promote_champion.py` — запускает retrain, сравнивает лучшую новую модель с текущим champion в Model Registry и обновляет alias `champion`, возвращая код возврата (0/2/1) для DAG retrain.

### Serving (REST API)

- `serving/app.py` — FastAPI‑приложение:
  - `POST /predict` — инференс по признакам одного клиента;
  - `GET /health` — статус сервиса и текущего champion;
  - `GET /metrics` — Prometheus‑метрики (`churn_predictions_total`, `churn_prediction_latency_seconds`, `churn_probability_distribution`).
- `serving/model_loader.py` — подключение к MLflow, поиск champion‑run и alias `champion`, загрузка модели и `feature_names.txt`.
- `serving/schemas.py` — Pydantic‑описание входных фичей и структуры ответа.

### Kubernetes и деплой

- `k8s/deployment.yaml`, `service.yaml`/`telco-api-service.yaml`, `hpa.yaml`, `namespace.yaml`, `configmap.yaml` — манифесты для деплоя в k8s (namespace `telco-churn`).
- `k8s/rollout.sh` — скрипт, который:
  - создаёт namespace;
  - применяет ConfigMap, Deployment, Service, HPA;
  - обновляет образ Deployment до нового `IMAGE_REPO:IMAGE_TAG`;
  - ждёт успешного rollout и выводит статус ресурсов.

### Airflow retrain (MLOps‑автоматизация)

- `airflow/dags/telco_retrain_dag.py` — еженедельный DAG:
  1. `retrain_and_promote`: запускает `training/promote_champion.py` в проекте.
  2. `check_if_should_rollout`: читает код возврата `promote_champion.py` и выбирает ветку:
     - `rolling_update` (код 0) → успешный промоут;
     - `skip_update` (код 2) → улучшения нет, rollout пропускается.
  3. `rolling_update`: вызывает `k8s/rollout.sh ${IMAGE_TAG}` для обновления Deployment на новый champion‑образ.

### Мониторинг и алертинг

- `monitoring/prometheus-alerts.yml` — правила алертов
- `monitoring/alertmanager.yml` / `.example` — конфиг Alertmanager для отправки e‑mail уведомлений через SMTP.
- `monitoring/prometheus.yml` — конфигурационный файл Prometheus


---

## Итог

Репозиторий реализует MLOps‑конвейер:

- от данных (S3 + Feast) до обучения и выбора champion‑модели (MLflow),
- от REST API до продакшн‑деплоя (Docker, k8s, HPA, GitHub Actions),
- от планового переобучения до автоматического rollout (Airflow),
- с мониторингом, метриками и алертингом.
