set -euo pipefail


ENV_FILE="$(dirname "$0")/../.env"
if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Файл .env не найден: ${ENV_FILE}"
  exit 1
fi
set -a

source "${ENV_FILE}"
set +a


REQUIRED_VARS=(
  FOLDER_ID
  S3_BUCKET
  SUBNET_ID
  SA_ID
  SA_NAME
  ADMIN_PASSWORD
  IMAGE_REPO
  MLFLOW_TRACKING_URI
)
for VAR in "${REQUIRED_VARS[@]}"; do
  if [[ -z "${!VAR:-}" ]]; then
    echo "Переменная ${VAR} не задана в .env"
    exit 1
  fi
done


CLUSTER_NAME="${AIRFLOW_CLUSTER_NAME:-telco-churn-airflow}"
NAMESPACE="${NAMESPACE:-telco-churn}"
APP_NAME="${APP_NAME:-churn-serving}"
MIN_METRIC_DELTA="${MIN_METRIC_DELTA:-0.005}"


echo "=== [1/4] Назначаем роли сервисному аккаунту на folder ==="
yc resource-manager folder add-access-binding "${FOLDER_ID}" \
  --role managed-airflow.integrationProvider \
  --subject "serviceAccount:${SA_ID}"

yc resource-manager folder add-access-binding "${FOLDER_ID}" \
  --role storage.viewer \
  --subject "serviceAccount:${SA_ID}"

echo "=== [2/4] Даём SA права READ на S3 бакет с DAGs ==="
yc storage bucket update "${S3_BUCKET}" \
  --folder-id "${FOLDER_ID}" \
  --grants grant-type=GRANT_TYPE_ACCOUNT,permission=PERMISSION_READ,grantee-id="${SA_ID}"

echo "=== [3/4] Создаём кластер Managed Airflow ==="
yc managed-airflow cluster create "${CLUSTER_NAME}" \
  --folder-id "${FOLDER_ID}" \
  --admin-password "${ADMIN_PASSWORD}" \
  --service-account-id "${SA_ID}" \
  --subnet-ids "${SUBNET_ID}" \
  --dags-bucket "${S3_BUCKET}" \
  --webserver count=1,resource-preset-id=c1-m4 \
  --scheduler count=1,resource-preset-id=c1-m4 \
  --dag-processor count=1,resource-preset-id=c1-m4 \
  --worker min-count=1,max-count=2,resource-preset-id=c1-m4 \
  --airflow-version "3.1" \
  --python-version "3.12" \
  --pip-packages "mlflow,scikit-learn,xgboost,pandas,python-dotenv,boto3" \
  --log-enabled \
  --log-folder-id "${FOLDER_ID}" \
  --log-min-level INFO \
  --async

echo "=== [4/4] Ждём готовности кластера ==="
while true; do
  STATUS=$(yc managed-airflow cluster get "${CLUSTER_NAME}" \
    --folder-id "${FOLDER_ID}" \
    --format json \
    | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])")

  echo "  Статус: ${STATUS}"

  if [[ "${STATUS}" == "RUNNING" ]]; then
    echo "  Кластер запущен"
    break
  elif [[ "${STATUS}" == "ERROR" ]]; then
    echo "  Ошибка создания кластера"
    exit 1
  fi

  sleep 30
done




