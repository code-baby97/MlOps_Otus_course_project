output "s3_bucket_name" {
  description = "s3-bucket name"
  value       = yandex_storage_bucket.telco_data.bucket
}

output "s3_endpoint" {
  description = "endpoint for S3"
  value       = "https://storage.yandexcloud.net"
}

output "aws_access_key_id" {
  description = "Access Key ID for S3"
  value       = yandex_iam_service_account_static_access_key.telco_sa_key.access_key
  sensitive   = true
}

output "aws_secret_access_key" {
  description = "Secret Access Key for S3"
  value       = yandex_iam_service_account_static_access_key.telco_sa_key.secret_key
  sensitive   = true
}

output "service_account_id" {
  description = "ID serv acc"
  value       = yandex_iam_service_account.telco_sa.id
}

output "mlflow_server_ip" {
  description = "public IP for VM MLflow"
  value       = yandex_compute_instance.mlflow_server.network_interface[0].nat_ip_address
}

output "mlflow_tracking_uri" {
  description = "URI for MLflow"
  value       = "http://${yandex_compute_instance.mlflow_server.network_interface[0].nat_ip_address}:5000"
}

output "network_id" {
  description = "ID network for K8s"
  value       = yandex_vpc_network.telco_network.id
}

output "subnet_id" {
  description = "ID subnet for K8s"
  value       = yandex_vpc_subnet.telco_subnet.id
}

