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

variable "resource_suffix" {
  description = "Random suffix for resource names"
  type        = string
}

variable "tenant_id" {
  description = "Azure AD tenant ID"
  type        = string
}

# Network Configuration
variable "private_endpoints_subnet_id" {
  description = "ID of the private endpoints subnet"
  type        = string
}

variable "enable_private_endpoints" {
  description = "Enable private endpoints for PaaS services"
  type        = bool
  default     = true
}

variable "private_dns_zone_ids" {
  description = "Map of private DNS zone IDs"
  type        = map(string)
  default     = {}
}

# OpenAI Configuration
variable "openai_sku_name" {
  description = "Azure OpenAI SKU name"
  type        = string
  default     = "S0"
}

# Cognitive Services Configuration
variable "cognitive_services_sku" {
  description = "Cognitive Services SKU"
  type        = string
  default     = "S0"
}

# Cosmos DB Configuration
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

variable "cosmosdb_secondary_location" {
  description = "Secondary location for Cosmos DB"
  type        = string
  default     = "westus2"
}

# Redis Configuration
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

# Network Access Control
variable "allowed_ai_ips" {
  description = "List of IPs allowed to access AI services"
  type        = list(string)
  default     = []
}

variable "allowed_kv_ips" {
  description = "List of IPs allowed to access Key Vault"
  type        = list(string)
  default     = []
}

variable "allowed_storage_ips" {
  description = "List of IPs allowed to access Storage"
  type        = list(string)
  default     = []
}

# Logging Configuration
variable "log_retention_days" {
  description = "Log retention period in days"
  type        = number
  default     = 30
}

# Feature Flags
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

# AKS Managed Identity
variable "aks_managed_identity_id" {
  description = "Managed identity ID of AKS cluster"
  type        = string
}