#!/usr/bin/env bash
set -euo pipefail

NAMESPACE="telco-churn"
APP_NAME="churn-serving"
SECRET_NAME="churn-serving-secret"
ENV_FILE=".env.k8s"

IMAGE_TAG="${1:-latest}"
IMAGE_REPO="${IMAGE_REPO:-cr.yandex/<REGISTRY_ID>/telco-churn-serving}"
FULL_IMAGE="${IMAGE_REPO}:${IMAGE_TAG}"

echo "=== [1/7] Проверка env-файла ==="
if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Файл ${ENV_FILE} не найден"
  exit 1
fi

echo "=== [2/7] Создание namespace ==="
kubectl apply -f k8s/namespace.yaml

echo "=== [3/7] Создание/обновление secret из ${ENV_FILE} ==="
kubectl create secret generic "${SECRET_NAME}" \
  --from-env-file="${ENV_FILE}" \
  -n "${NAMESPACE}" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "=== [4/7] Применение ConfigMap ==="
kubectl apply -f k8s/configmap.yaml

echo "=== [5/7] Применение Deployment, Service, HPA ==="
kubectl apply -f k8s/deployment.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/hpa.yaml

echo "=== [6/7] Обновление образа до ${FULL_IMAGE} ==="
kubectl set image deployment/${APP_NAME} \
  ${APP_NAME}=${FULL_IMAGE} \
  -n ${NAMESPACE}

echo "=== [7/7] Ожидание rollout ==="
kubectl rollout status deployment/${APP_NAME} -n ${NAMESPACE} --timeout=180s

echo "=== Deployment ==="
kubectl get deployment -n ${NAMESPACE}

echo "=== Pods ==="
kubectl get pods -n ${NAMESPACE} -o wide

echo "=== Service ==="
kubectl get svc -n ${NAMESPACE}

echo "=== HPA ==="
kubectl get hpa -n ${NAMESPACE}


