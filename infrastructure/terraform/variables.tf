# Global Variables
variable "environment" {
  description = "The deployment environment (dev, staging, prod)"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod."
  }
}

variable "location" {
  description = "The Azure region to deploy resources"
  type        = string
  default     = "eastus2"
}

variable "naming_prefix" {
  description = "Prefix for all resource names"
  type        = string
  default     = "vectrabank"
}

variable "cost_center" {
  description = "Cost center for billing purposes"
  type        = string
  default     = "R&D-AI-Banking"
}

# Network Variables
variable "vnet_address_space" {
  description = "Address space for the virtual network"
  type        = list(string)
  default     = ["10.0.0.0/16"]
}

variable "aks_subnet_cidr" {
  description = "CIDR block for AKS subnet"
  type        = string
  default     = "10.0.1.0/24"
}

variable "appgw_subnet_cidr" {
  description = "CIDR block for Application Gateway subnet"
  type        = string
  default     = "10.0.2.0/24"
}

variable "private_endpoint_subnet_cidr" {
  description = "CIDR block for private endpoints subnet"
  type        = string
  default     = "10.0.3.0/24"
}

# AKS Variables
variable "aks_node_count" {
  description = "Number of AKS nodes"
  type        = number
  default     = 3
}

variable "aks_vm_size" {
  description = "VM size for AKS nodes"
  type        = string
  default     = "Standard_D4s_v3"
}

variable "aks_enable_auto_scaling" {
  description = "Enable AKS cluster auto-scaling"
  type        = bool
  default     = true
}

variable "aks_min_count" {
  description = "Minimum node count for AKS auto-scaling"
  type        = number
  default     = 3
}

variable "aks_max_count" {
  description = "Maximum node count for AKS auto-scaling"
  type        = number
  default     = 10
}

# Cosmos DB Variables
variable "cosmosdb_offer_type" {
  description = "Cosmos DB offer type"
  type        = string
  default     = "Standard"
}

variable "cosmosdb_consistency_level" {
  description = "Cosmos DB consistency level"
  type        = string
  default     = "Session"
}

# Redis Cache Variables
variable "redis_capacity" {
  description = "Redis cache capacity in GB"
  type        = number
  default     = 1
}

variable "redis_family" {
  description = "Redis SKU family (C for Basic/Standard, P for Premium)"
  type        = string
  default     = "C"
}

variable "redis_sku_name" {
  description = "Redis SKU name"
  type        = string
  default     = "Standard"
}

# AI Services Variables
variable "openai_sku_name" {
  description = "Azure OpenAI SKU name"
  type        = string
  default     = "S0"
}

variable "cognitive_services_sku" {
  description = "Cognitive Services SKU"
  type        = string
  default     = "S0"
}

# Security Variables
variable "enable_private_endpoints" {
  description = "Enable private endpoints for PaaS services"
  type        = bool
  default     = true
}

variable "enable_network_policies" {
  description = "Enable network policies for AKS"
  type        = bool
  default     = true
}

variable "allowed_ips" {
  description = "List of IPs allowed to access the API"
  type        = list(string)
  default     = []
}

# Monitoring Variables
variable "log_retention_days" {
  description = "Log retention period in days"
  type        = number
  default     = 30
}

# Feature Flags
variable "enable_apim" {
  description = "Enable Azure API Management"
  type        = bool
  default     = true
}

variable "enable_functions" {
  description = "Enable Azure Functions"
  type        = bool
  default     = false
}

variable "enable_event_hubs" {
  description = "Enable Event Hubs for streaming"
  type        = bool
  default     = true
}