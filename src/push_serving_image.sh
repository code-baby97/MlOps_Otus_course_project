set -euo pipefail

REGISTRY_NAME="${REGISTRY_NAME:-telco-churn-registry}"
LOCAL_IMAGE="${LOCAL_IMAGE:-telco-churn-serving:latest}"
REPOSITORY_NAME="${REPOSITORY_NAME:-telco-churn-serving}"
IMAGE_TAG="${IMAGE_TAG:-latest}"
REGISTRY_ENV_FILE="${REGISTRY_ENV_FILE:-.registry.env}"

echo "=== [1/6] Проверка registry ==="
if ! yc container registry get "${REGISTRY_NAME}" >/dev/null 2>&1; then
  yc container registry create --name "${REGISTRY_NAME}"
else
  echo "Registry ${REGISTRY_NAME} уже существует"
fi

REGISTRY_ID="$(yc container registry get "${REGISTRY_NAME}" --format json | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')"
REMOTE_IMAGE="cr.yandex/${REGISTRY_ID}/${REPOSITORY_NAME}:${IMAGE_TAG}"

echo "=== [2/6] Настройка Docker auth ==="
yc container registry configure-docker

echo "=== [3/6] Проверка локального образа ==="
docker image inspect "${LOCAL_IMAGE}" >/dev/null

echo "=== [4/6] Docker tag ==="
docker tag "${LOCAL_IMAGE}" "${REMOTE_IMAGE}"

echo "=== [5/6] Docker push ==="
docker push "${REMOTE_IMAGE}"

echo "=== [6/6] Сохранение registry env ==="
cat > "${REGISTRY_ENV_FILE}" <<EOF
REGISTRY_ID=${REGISTRY_ID}
IMAGE_REPO=cr.yandex/${REGISTRY_ID}/${REPOSITORY_NAME}
IMAGE_TAG=${IMAGE_TAG}
REMOTE_IMAGE=${REMOTE_IMAGE}
EOF

echo "Готово"
echo "REGISTRY_ID=${REGISTRY_ID}"
echo "REMOTE_IMAGE=${REMOTE_IMAGE}"
echo "Файл ${REGISTRY_ENV_FILE} обновлён"

