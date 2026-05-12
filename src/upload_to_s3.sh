set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${PROJECT_ROOT}/.env"
LOCAL_FILE="${PROJECT_ROOT}/dataset/WA_Fn-UseC_-Telco-Customer-Churn.csv"
S3_KEY="raw/WA_Fn-UseC_-Telco-Customer-Churn.csv"
AWS_REGION="ru-central1"

if [ ! -f "$ENV_FILE" ]; then
  echo "[ERROR] файл .env не найден: $ENV_FILE"
  exit 1
fi

set -a
source "$ENV_FILE"
set +a

: "${S3_BUCKET:?переменная S3_BUCKET не задана в .env}"
: "${AWS_ACCESS_KEY_ID:?переменная AWS_ACCESS_KEY_ID не задана в .env}"
: "${AWS_SECRET_ACCESS_KEY:?переменная AWS_SECRET_ACCESS_KEY не задана в .env}"

S3_ENDPOINT="${S3_ENDPOINT:-https://storage.yandexcloud.net}"
BUCKET_NAME="$S3_BUCKET"

if [ ! -f "$LOCAL_FILE" ]; then
  echo "[ERROR] файл не найден: $LOCAL_FILE"
  exit 1
fi

if ! command -v aws >/dev/null 2>&1; then
  echo "[ERROR] aws CLI не установлен"
  exit 1
fi

echo "[INFO] локальный файл: $LOCAL_FILE"
echo "[INFO] бакет: s3://$BUCKET_NAME"
echo "[INFO] ключ объекта: $S3_KEY"
echo "[INFO] endpoint: $S3_ENDPOINT"
echo "[INFO] region: $AWS_REGION"

aws s3 cp "$LOCAL_FILE" "s3://$BUCKET_NAME/$S3_KEY" \
  --endpoint-url "$S3_ENDPOINT" \
  --region "$AWS_REGION"

echo "[INFO] проверка содержимого бакета..."
aws s3 ls "s3://$BUCKET_NAME/raw/" \
  --endpoint-url "$S3_ENDPOINT" \
  --region "$AWS_REGION"

echo "[SUCCESS] датасет успешно загружен в s3://$BUCKET_NAME/$S3_KEY"
