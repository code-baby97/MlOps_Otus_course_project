set -euo pipefail

NAMESPACE="${NAMESPACE:-telco-churn}"
APP_NAME="${APP_NAME:-churn-serving}"
DURATION="${DURATION:-3m}"
CONCURRENCY="${CONCURRENCY:-30}"
PAYLOAD_FILE="${PAYLOAD_FILE:-src/load_test_payload.json}"
OUTPUT_DIR="${OUTPUT_DIR:-load-test-results}"
EXTERNAL_IP="${1:-${EXTERNAL_IP:-}}"

if [[ -z "${EXTERNAL_IP}" ]]; then
  echo "Usage:"
  echo "  EXTERNAL_IP=<ip> bash ./src/04_load_test_hpa.sh"
  echo "or"
  echo "  bash ./src/04_load_test_hpa.sh <external_ip>"
  exit 1
fi

if ! command -v hey >/dev/null 2>&1; then
  echo "'hey' is not installed. Install it first:"
  echo "  brew install hey"
  exit 1
fi

if ! command -v kubectl >/dev/null 2>&1; then
  echo "'kubectl' is not installed or not in PATH"
  exit 1
fi

mkdir -p "${OUTPUT_DIR}"

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
HPA_LOG="${OUTPUT_DIR}/hpa-${TIMESTAMP}.log"
PODS_LOG="${OUTPUT_DIR}/pods-${TIMESTAMP}.log"
HEY_LOG="${OUTPUT_DIR}/hey-${TIMESTAMP}.log"

URL="http://${EXTERNAL_IP}/predict"

if [[ ! -f "${PAYLOAD_FILE}" ]]; then
  echo "Payload file not found: ${PAYLOAD_FILE}"
  echo "Create JSON payload file first."
  exit 1
fi

echo "=== [1/6] Проверка сервиса ==="
curl -f "http://${EXTERNAL_IP}/health" >/dev/null
echo "Health check OK"

echo "=== [2/6] Старт фонового мониторинга HPA ==="
(
  while true; do
    echo "===== $(date) =====" >> "${HPA_LOG}"
    kubectl get hpa -n "${NAMESPACE}" >> "${HPA_LOG}" 2>&1
    sleep 5
  done
) &
HPA_WATCH_PID=$!

echo "=== [3/6] Старт фонового мониторинга pod'ов ==="
(
  while true; do
    echo "===== $(date) =====" >> "${PODS_LOG}"
    kubectl get pods -n "${NAMESPACE}" -o wide >> "${PODS_LOG}" 2>&1
    sleep 5
  done
) &
PODS_WATCH_PID=$!

cleanup() {
  kill "${HPA_WATCH_PID}" >/dev/null 2>&1 || true
  kill "${PODS_WATCH_PID}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "=== [4/6] Запуск нагрузочного теста ==="
hey \
  -z "${DURATION}" \
  -c "${CONCURRENCY}" \
  -m POST \
  -T "application/json" \
  -D "${PAYLOAD_FILE}" \
  "${URL}" | tee "${HEY_LOG}"

echo "=== [5/6] Остановка мониторинга ==="
cleanup
trap - EXIT

echo "=== [6/6] Итоговое состояние ==="
kubectl get hpa -n "${NAMESPACE}"
kubectl get pods -n "${NAMESPACE}" -o wide

echo
echo "Логи сохранены в:"
echo "  ${HPA_LOG}"
echo "  ${PODS_LOG}"
echo "  ${HEY_LOG}"
echo
echo "Дополнительно можно проверить:"
echo "  kubectl describe hpa ${APP_NAME} -n ${NAMESPACE}"
echo "  kubectl get events -n ${NAMESPACE} --sort-by=.lastTimestamp | tail -n 30"



