variable "environment" {
  description = "The deployment environment (dev, staging, prod)"
  type        = string
}

variable "location" {
  description = "Azure region for resources"
  type        = string
}

variable "naming_prefix" {
  description = "Prefix for resource names"
  type        = string
}

variable "common_tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
}

variable "acr_name" {
  description = "Name of the Azure Container Registry"
  type        = string
}

variable "aks_cluster_name" {
  description = "Name of the AKS cluster"
  type        = string
}

variable "aks_subnet_id" {
  description = "ID of the AKS subnet"
  type        = string
}

variable "private_endpoints_subnet_id" {
  description = "ID of the private endpoints subnet"
  type        = string
}

variable "network_resource_group_id" {
  description = "ID of the network resource group"
  type        = string
}

variable "log_analytics_workspace_id" {
  description = "ID of the Log Analytics workspace"
  type        = string
}

variable "aks_admin_group_ids" {
  description = "Azure AD group IDs for AKS admin access"
  type        = list(string)
  default     = []
}

# AKS Configuration
variable "kubernetes_version" {
  description = "Kubernetes version for AKS"
  type        = string
  default     = "1.27"
}

variable "aks_sku_tier" {
  description = "AKS SKU tier (Free or Paid)"
  type        = string
  default     = "Paid"
}

# System Node Pool
variable "aks_system_node_count" {
  description = "Number of nodes in system node pool"
  type        = number
  default     = 3
}

variable "aks_system_vm_size" {
  description = "VM size for system node pool"
  type        = string
  default     = "Standard_D4s_v3"
}

variable "aks_system_min_count" {
  description = "Minimum node count for system pool auto-scaling"
  type        = number
  default     = 3
}

variable "aks_system_max_count" {
  description = "Maximum node count for system pool auto-scaling"
  type        = number
  default     = 10
}

# User Node Pool
variable "aks_user_node_count" {
  description = "Initial number of nodes in user node pool"
  type        = number
  default     = 3
}

variable "aks_user_vm_size" {
  description = "VM size for user node pool"
  type        = string
  default     = "Standard_D8s_v3"
}

variable "aks_user_min_count" {
  description = "Minimum node count for user pool auto-scaling"
  type        = number
  default     = 3
}

variable "aks_user_max_count" {
  description = "Maximum node count for user pool auto-scaling"
  type        = number
  default     = 20
}

# GPU Node Pool
variable "enable_gpu_node_pool" {
  description = "Enable GPU node pool for AI workloads"
  type        = bool
  default     = false
}

variable "aks_gpu_node_count" {
  description = "Initial number of nodes in GPU node pool"
  type        = number
  default     = 0
}

variable "aks_gpu_vm_size" {
  description = "VM size for GPU node pool"
  type        = string
  default     = "Standard_NC6s_v3"
}

variable "aks_gpu_min_count" {
  description = "Minimum node count for GPU pool auto-scaling"
  type        = number
  default     = 0
}

variable "aks_gpu_max_count" {
  description = "Maximum node count for GPU pool auto-scaling"
  type        = number
  default     = 4
}

# Auto-scaling
variable "aks_enable_auto_scaling" {
  description = "Enable AKS cluster auto-scaling"
  type        = bool
  default     = true
}

# Network
variable "enable_private_endpoints" {
  description = "Enable private endpoints for PaaS services"
  type        = bool
  default     = true
}

variable "allowed_acr_ips" {
  description = "List of IPs allowed to access ACR"
  type        = list(string)
  default     = []
}

variable "private_dns_zone_ids" {
  description = "Map of private DNS zone IDs"
  type        = map(string)
  default     = {}
}

# Geo-replication
variable "geo_replication_location" {
  description = "Secondary location for ACR geo-replication"
  type        = string
  default     = "westus2"
}

# APIM Configuration
variable "enable_apim" {
  description = "Enable Azure API Management"
  type        = bool
  default     = true
}

variable "apim_name" {
  description = "Name of the API Management service"
  type        = string
}

variable "apim_subnet_id" {
  description = "ID of the subnet for APIM"
  type        = string
  default     = null
}

variable "apim_publisher_email" {
  description = "Publisher email for APIM"
  type        = string
  default     = "admin@vectrabank.com"
}
