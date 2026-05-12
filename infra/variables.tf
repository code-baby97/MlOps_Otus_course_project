# yc params
variable "yc_token" {
  type        = string
  description = "Yandex Cloud OAuth token"
}

variable "yc_cloud_id" {
  type        = string
  description = "Yandex Cloud ID"
}

variable "yc_folder_id" {
  type        = string
  description = "Yandex Cloud Folder ID"
}

variable "yc_zone" {
  type        = string
  description = "Zone for Yandex Cloud resources (e.g. ru-central1-b)"
}


# s3-bucket params
variable "yc_bucket_name" {
  type        = string
  description = "Base name of the Object Storage bucket (will be suffixed with folder_id)"
  default     = "mlops-course-bucket"
}


# mlflow params
variable "mlflow_vm_name" {
  description = "MLflow VM name"
  type        = string
  default     = "mlflow-server"
}

variable "mlflow_vm_cores" {
  description = "count vCPU for VM MLflow"
  type        = number
  default     = 2
}

variable "mlflow_vm_memory_gb" {
  description = "RAM (GB) for VM MLflow"
  type        = number
  default     = 4
}

variable "mlflow_vm_disk_gb" {
  description = "Disc (GB) for VM MLflow"
  type        = number
  default     = 30
}

variable "mlflow_vm_image_family" {
  description = "image for VM MLflow"
  type        = string
  default     = "ubuntu-2204-lts"
}

variable "ssh_public_key_path" {
  description = "SSH-key for VM"
  type        = string
  default     = "~/.ssh/id_rsa.pub"
}


# network params
variable "yc_network_name" {
  type        = string
  description = "Name of the VPC network"
  default     = "mlops-network"
}

variable "yc_subnet_name" {
  type        = string
  description = "Name of the subnet"
  default     = "mlops-subnet"
}

variable "yc_subnet_range" {
  type        = string
  description = "CIDR block for the subnet"
  default     = "10.0.0.0/24"
}


# serv acc
variable "yc_service_account_name" {
  type        = string
  description = "Name of the service account for Dataproc and storage"
  default     = "mlops-dataproc-sa"
}

