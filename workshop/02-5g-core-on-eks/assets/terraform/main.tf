terraform {
  required_version = ">= 1.6, < 2.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region              = var.region
  allowed_account_ids = [var.account_id]
}

variable "region" {
  type = string
}

variable "account_id" {
  type = string
}

variable "cluster_name" {
  type    = string
  default = "city-5g-lab"
}

variable "kubernetes_version" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
  validation {
    condition     = length(distinct(var.subnet_ids)) >= 2
    error_message = "Provide private subnets in at least two Availability Zones."
  }
}

variable "cluster_role_arn" {
  type = string
}

variable "node_role_arn" {
  type = string
}

variable "ami_id" {
  type = string
}

variable "build_gtp5g" {
  description = "Compile gtp5g on first boot of each stock EKS-optimized AL2023 worker."
  type        = bool
  default     = false
}

locals {
  worker_bootstrap = <<-SCRIPT
    --LAB
    Content-Type: text/x-shellscript; charset="us-ascii"

    ${replace(file("${path.module}/worker.sh"), "\r\n", "\n")}
  SCRIPT
}

variable "instance_type" {
  type    = string
  default = "m6i.xlarge"
}

variable "admin_security_group_id" {
  type = string
}

resource "aws_cloudwatch_log_group" "cluster" {
  name              = "/aws/eks/${var.cluster_name}/cluster"
  retention_in_days = 7
}

resource "aws_eks_cluster" "lab" {
  name                      = var.cluster_name
  role_arn                  = var.cluster_role_arn
  version                   = var.kubernetes_version
  enabled_cluster_log_types = ["api", "scheduler"]
  depends_on                = [aws_cloudwatch_log_group.cluster]

  access_config {
    authentication_mode                         = "API"
    bootstrap_cluster_creator_admin_permissions = true
  }

  vpc_config {
    subnet_ids              = var.subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = false
  }
}

resource "aws_vpc_security_group_ingress_rule" "admin" {
  security_group_id            = aws_eks_cluster.lab.vpc_config[0].cluster_security_group_id
  referenced_security_group_id = var.admin_security_group_id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "Private Kubernetes API from the lab management host"
}

resource "aws_launch_template" "worker" {
  name_prefix   = "${var.cluster_name}-"
  image_id      = var.ami_id
  instance_type = var.instance_type

  metadata_options {
    http_tokens = "required"
  }

  # Supplying an explicit AMI ID requires our own nodeadm configuration.
  user_data = base64encode(<<-MIME
    MIME-Version: 1.0
    Content-Type: multipart/mixed; boundary="LAB"

    --LAB
    Content-Type: application/node.eks.aws

    ---
    apiVersion: node.eks.aws/v1alpha1
    kind: NodeConfig
    spec:
      cluster:
        name: ${aws_eks_cluster.lab.name}
        apiServerEndpoint: ${aws_eks_cluster.lab.endpoint}
        certificateAuthority: ${aws_eks_cluster.lab.certificate_authority[0].data}
        cidr: ${aws_eks_cluster.lab.kubernetes_network_config[0].service_ipv4_cidr}
      kubelet:
        config:
          allowedUnsafeSysctls:
            - net.ipv4.ip_forward
    ${var.build_gtp5g ? local.worker_bootstrap : ""}--LAB--
  MIME
  )
}

resource "aws_eks_node_group" "site" {
  for_each = {
    central = var.subnet_ids[0]
    edge-a  = var.subnet_ids[0]
    edge-b  = var.subnet_ids[1]
  }
  cluster_name    = aws_eks_cluster.lab.name
  node_group_name = each.key
  node_role_arn   = var.node_role_arn
  subnet_ids      = [each.value]
  labels          = { "lab-site" = each.key }

  launch_template {
    id      = aws_launch_template.worker.id
    version = aws_launch_template.worker.latest_version
  }
  scaling_config {
    min_size     = 1
    desired_size = 1
    max_size     = 1
  }
}

resource "aws_eks_addon" "metrics" {
  cluster_name = aws_eks_cluster.lab.name
  addon_name   = "metrics-server"
  depends_on   = [aws_eks_node_group.site]
}

output "cluster_name" {
  value = aws_eks_cluster.lab.name
}

output "region" {
  value = var.region
}
