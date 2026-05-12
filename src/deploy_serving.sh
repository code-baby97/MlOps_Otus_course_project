set -euo pipefail

REGISTRY_ENV_FILE="${REGISTRY_ENV_FILE:-.registry.env}"
ENV_FILE="${ENV_FILE:-.env.k8s}"
NAMESPACE="${NAMESPACE:-telco-churn}"
APP_NAME="${APP_NAME:-churn-serving}"

if [[ -f "${REGISTRY_ENV_FILE}" ]]; then

  source "${REGISTRY_ENV_FILE}"
fi

IMAGE_REPO="${IMAGE_REPO:-}"
IMAGE_TAG="${IMAGE_TAG:-latest}"

if [[ -z "${IMAGE_REPO}" ]]; then
  echo "IMAGE_REPO не задан. Сначала запусти scripts/02_push_serving_image.sh или передай IMAGE_REPO вручную."
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Файл ${ENV_FILE} не найден"
  exit 1
fi

if [[ ! -f "k8s/rollout.sh" ]]; then
  echo "Файл k8s/rollout.sh не найден"
  exit 1
fi

echo "=== [1/5] Параметры деплоя ==="
echo "IMAGE_REPO=${IMAGE_REPO}"
echo "IMAGE_TAG=${IMAGE_TAG}"
echo "NAMESPACE=${NAMESPACE}"

echo "=== [2/5] Запуск rollout.sh ==="
chmod +x k8s/rollout.sh
IMAGE_REPO="${IMAGE_REPO}" ENV_FILE="${ENV_FILE}" bash ./k8s/rollout.sh "${IMAGE_TAG}"

echo "=== [3/5] Ожидание rollout deployment ==="
kubectl rollout status "deployment/${APP_NAME}" -n "${NAMESPACE}" --timeout=300s

echo "=== [4/5] Проверка ресурсов ==="
kubectl get deployment -n "${NAMESPACE}"
kubectl get pods -n "${NAMESPACE}" -o wide
kubectl get svc -n "${NAMESPACE}"
kubectl get hpa -n "${NAMESPACE}"

echo "=== [5/5] Получение EXTERNAL-IP ==="
kubectl get svc "${APP_NAME}" -n "${NAMESPACE}" -o wide || true

echo "Готово"
echo "Проверка health после появления EXTERNAL-IP:"
echo "curl http://<EXTERNAL-IP>/health"
echo "curl http://<EXTERNAL-IP>/metrics"

