# serv acc
resource "yandex_iam_service_account" "telco_sa" {
  name        = var.yc_service_account_name
  description = "service account for cource proj"
}

resource "yandex_resourcemanager_folder_iam_member" "sa_storage_editor" {
  folder_id = var.yc_folder_id
  role      = "storage.editor"
  member    = "serviceAccount:${yandex_iam_service_account.telco_sa.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "sa_compute_editor" {
  folder_id = var.yc_folder_id
  role      = "compute.editor"
  member    = "serviceAccount:${yandex_iam_service_account.telco_sa.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "sa_container_registry_pusher" {
  folder_id = var.yc_folder_id
  role      = "container-registry.images.pusher"
  member    = "serviceAccount:${yandex_iam_service_account.telco_sa.id}"
}

resource "yandex_resourcemanager_folder_iam_member" "sa_container_registry_puller" {
  folder_id = var.yc_folder_id
  role      = "container-registry.images.puller"
  member    = "serviceAccount:${yandex_iam_service_account.telco_sa.id}"
}


# static key
resource "yandex_iam_service_account_static_access_key" "telco_sa_key" {
  service_account_id = yandex_iam_service_account.telco_sa.id
  description        = "static access key for object storage"
}


# # dummy resource
# resource "null_resource" "delay_after_all_iam" {
#   triggers = {
#     all_roles_complete = join(",", [
#       yandex_iam_service_account.telco_sa.id,
#       yandex_iam_service_account_static_access_key.telco_sa_key.access_key,
#     ])
#   }
  
#   provisioner "local-exec" {
#     command = "echo 'Waiting 20 seconds for IAM propagation...' && sleep 20"
#   }
  
#   depends_on = [
#     yandex_iam_service_account.telco_sa,
#     yandex_iam_service_account_static_access_key.telco_sa_key,
#     yandex_resourcemanager_folder_iam_member.sa_container_registry_puller,
#   ]
# }


# s3-bucket
resource "yandex_storage_bucket" "telco_data" {
  bucket     = var.yc_bucket_name
  access_key = yandex_iam_service_account_static_access_key.telco_sa_key.access_key
  secret_key = yandex_iam_service_account_static_access_key.telco_sa_key.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.sa_storage_editor
  ]

  # versioning {
  #   enabled = true
  # }

  lifecycle_rule {
    id      = "expire-old-versions"
    enabled = true

    noncurrent_version_expiration {
      days = 90
    }
  }

  anonymous_access_flags {
    read        = false
    list        = false
    config_read = false
  }
}

resource "yandex_storage_object" "raw_prefix" {
  bucket     = yandex_storage_bucket.telco_data.bucket
  key        = "raw/.keep"
  content    = " "
  access_key = yandex_iam_service_account_static_access_key.telco_sa_key.access_key
  secret_key = yandex_iam_service_account_static_access_key.telco_sa_key.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.sa_storage_editor
  ]
}

resource "yandex_storage_object" "processed_prefix" {
  bucket     = yandex_storage_bucket.telco_data.bucket
  key        = "processed/.keep"
  content    = " "
  access_key = yandex_iam_service_account_static_access_key.telco_sa_key.access_key
  secret_key = yandex_iam_service_account_static_access_key.telco_sa_key.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.sa_storage_editor
  ]
}

resource "yandex_storage_object" "models_prefix" {
  bucket     = yandex_storage_bucket.telco_data.bucket
  key        = "models/.keep"
  content    = " "
  access_key = yandex_iam_service_account_static_access_key.telco_sa_key.access_key
  secret_key = yandex_iam_service_account_static_access_key.telco_sa_key.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.sa_storage_editor
  ]
}

resource "yandex_storage_object" "predictions_prefix" {
  bucket     = yandex_storage_bucket.telco_data.bucket
  key        = "predictions/.keep"
  content    = " "
  access_key = yandex_iam_service_account_static_access_key.telco_sa_key.access_key
  secret_key = yandex_iam_service_account_static_access_key.telco_sa_key.secret_key

  depends_on = [
    yandex_resourcemanager_folder_iam_member.sa_storage_editor
  ]
}


# network
resource "yandex_vpc_network" "telco_network" {
  name      = var.yc_network_name
  folder_id = var.yc_folder_id
}

resource "yandex_vpc_subnet" "telco_subnet" {
  name           = var.yc_subnet_name
  zone           = var.yc_zone
  network_id     = yandex_vpc_network.telco_network.id
  v4_cidr_blocks = [var.yc_subnet_range]
  folder_id      = var.yc_folder_id
}


# sg mlflow
resource "yandex_vpc_security_group" "mlflow_sg" {
  name       = "mlflow-security-group"
  network_id = yandex_vpc_network.telco_network.id
  folder_id  = var.yc_folder_id

  ingress {
    protocol       = "TCP"
    description    = "SSH"
    port           = 22
    v4_cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    protocol       = "TCP"
    description    = "MLflow tracking server"
    port           = 5000
    v4_cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    protocol       = "ANY"
    description    = "Outbound traffic"
    from_port      = 0
    to_port        = 65535
    v4_cidr_blocks = ["0.0.0.0/0"]
  }
}


# mlflow vm
data "yandex_compute_image" "ubuntu" {
  family = var.mlflow_vm_image_family
}

resource "yandex_compute_instance" "mlflow_server" {
  name        = var.mlflow_vm_name
  platform_id = "standard-v3"
  zone        = var.yc_zone
  folder_id   = var.yc_folder_id

  resources {
    cores         = var.mlflow_vm_cores
    memory        = var.mlflow_vm_memory_gb
    core_fraction = 100
  }

  boot_disk {
    initialize_params {
      image_id = data.yandex_compute_image.ubuntu.id
      size     = var.mlflow_vm_disk_gb
      type     = "network-ssd"
    }
  }

  network_interface {
    subnet_id          = yandex_vpc_subnet.telco_subnet.id
    nat                = true
    security_group_ids = [yandex_vpc_security_group.mlflow_sg.id]
  }

  metadata = {
    ssh-keys = "ubuntu:${file(var.ssh_public_key_path)}"

    user-data = <<-USERDATA
      #cloud-config
      package_update: true
      packages:
        - python3-pip
        - python3-venv
      runcmd:
        - python3 -m venv /opt/mlflow-venv
        - /opt/mlflow-venv/bin/pip install mlflow==2.12.2 boto3==1.34.84 psycopg2-binary
        - mkdir -p /etc/mlflow
        - |
          cat > /etc/mlflow/start.sh << 'SCRIPT'
          #!/bin/bash
          export MLFLOW_S3_ENDPOINT_URL=https://storage.yandexcloud.net
          export AWS_ACCESS_KEY_ID=${yandex_iam_service_account_static_access_key.telco_sa_key.access_key}
          export AWS_SECRET_ACCESS_KEY=${yandex_iam_service_account_static_access_key.telco_sa_key.secret_key}
          /opt/mlflow-venv/bin/mlflow server \
            --backend-store-uri sqlite:///opt/mlflow/mlflow.db \
            --default-artifact-root s3://${var.yc_bucket_name}/models/ \
            --host 0.0.0.0 \
            --port 5000
          SCRIPT
        - chmod +x /etc/mlflow/start.sh
        - mkdir -p /opt/mlflow
        - |
          cat > /etc/systemd/system/mlflow.service << 'SERVICE'
          [Unit]
          Description=MLflow Tracking Server
          After=network.target
          [Service]
          Type=simple
          ExecStart=/etc/mlflow/start.sh
          Restart=always
          RestartSec=5
          [Install]
          WantedBy=multi-user.target
          SERVICE
        - systemctl daemon-reload
        - systemctl enable mlflow
        - systemctl start mlflow
    USERDATA
  }

  service_account_id = yandex_iam_service_account.telco_sa.id
}

