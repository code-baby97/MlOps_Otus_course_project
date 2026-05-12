set -euo pipefail

FOLDER_ID="${FOLDER_ID:?FOLDER_ID is required}"
NETWORK_NAME="${NETWORK_NAME:?NETWORK_NAME is required}"
SUBNET_NAME="${SUBNET_NAME:?SUBNET_NAME is required}"

SA_NAME="${SA_NAME:-k8s-sa}"
CLUSTER_NAME="${CLUSTER_NAME:-telco-churn-k8s}"
NODE_GROUP_NAME="${NODE_GROUP_NAME:-telco-churn-nodes}"
ZONE="${ZONE:-ru-central1-a}"

NODE_PLATFORM="${NODE_PLATFORM:-standard-v3}"
NODE_CORES="${NODE_CORES:-2}"
NODE_MEMORY="${NODE_MEMORY:-4}"
NODE_CORE_FRACTION="${NODE_CORE_FRACTION:-50}"
NODE_DISK_TYPE="${NODE_DISK_TYPE:-network-hdd}"
NODE_DISK_SIZE="${NODE_DISK_SIZE:-64}"
NODE_FIXED_SIZE="${NODE_FIXED_SIZE:-2}"

echo "=== [1/7] Проверка service account ==="
if ! yc iam service-account get "${SA_NAME}" >/dev/null 2>&1; then
  yc iam service-account create --name "${SA_NAME}"
else
  echo "Service account ${SA_NAME} уже существует"
fi

SA_ID="$(yc iam service-account get "${SA_NAME}" --format json | python3 -c 'import sys,json; print(json.load(sys.stdin)["id"])')"
echo "SA_ID=${SA_ID}"

echo "=== [2/7] Выдача роли editor ==="
yc resource-manager folder add-access-binding "${FOLDER_ID}" \
  --role editor \
  --subject "serviceAccount:${SA_ID}" || true

echo "=== [3/7] Проверка кластера ==="
if ! yc managed-kubernetes cluster get "${CLUSTER_NAME}" >/dev/null 2>&1; then
  yc managed-kubernetes cluster create \
    --name "${CLUSTER_NAME}" \
    --network-name "${NETWORK_NAME}" \
    --zone "${ZONE}" \
    --subnet-name "${SUBNET_NAME}" \
    --service-account-id "${SA_ID}" \
    --node-service-account-id "${SA_ID}" \
    --public-ip \
    --async
else
  echo "Кластер ${CLUSTER_NAME} уже существует"
fi

echo "=== [4/7] Ожидание доступности кластера ==="
until yc managed-kubernetes cluster get "${CLUSTER_NAME}" >/dev/null 2>&1; do
  echo "Ждём появления кластера..."
  sleep 10
done

echo "=== [5/7] Проверка node group ==="
if ! yc managed-kubernetes node-group get "${NODE_GROUP_NAME}" >/dev/null 2>&1; then
  yc managed-kubernetes node-group create \
    --name "${NODE_GROUP_NAME}" \
    --cluster-name "${CLUSTER_NAME}" \
    --platform "${NODE_PLATFORM}" \
    --cores "${NODE_CORES}" \
    --memory "${NODE_MEMORY}" \
    --core-fraction "${NODE_CORE_FRACTION}" \
    --disk-type "${NODE_DISK_TYPE}" \
    --disk-size "${NODE_DISK_SIZE}" \
    --fixed-size "${NODE_FIXED_SIZE}" \
    --network-interface "subnets=${SUBNET_NAME},ipv4-address=nat" \
    --async
else
  echo "Node group ${NODE_GROUP_NAME} уже существует"
fi

echo "=== [6/7] Получение credentials ==="
yc managed-kubernetes cluster get-credentials "${CLUSTER_NAME}" --external

echo "=== [7/7] Проверка состояния ==="
echo "--- Cluster list ---"
yc managed-kubernetes cluster list

echo "--- Node group list ---"
yc managed-kubernetes node-group list

echo "--- Kubectl nodes ---"
kubectl get nodes || true

echo "Готово. Если node group ещё в статусе CREATING/PROVISIONING, подожди пару минут и повтори:"
echo "  yc managed-kubernetes node-group list"
echo "  kubectl get nodes"

