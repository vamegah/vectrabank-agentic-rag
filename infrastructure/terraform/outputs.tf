# Resource Group Outputs
output "resource_group_name" {
  description = "Name of the main resource group"
  value       = azurerm_resource_group.main.name
}

output "resource_group_id" {
  description = "ID of the main resource group"
  value       = azurerm_resource_group.main.id
}

output "resource_group_location" {
  description = "Location of the main resource group"
  value       = azurerm_resource_group.main.location
}

# Network Outputs
output "virtual_network_name" {
  description = "Name of the virtual network"
  value       = module.networking.virtual_network_name
}

output "virtual_network_id" {
  description = "ID of the virtual network"
  value       = module.networking.virtual_network_id
}

output "aks_subnet_id" {
  description = "ID of the AKS subnet"
  value       = module.networking.aks_subnet_id
}

# AKS Outputs
output "aks_cluster_name" {
  description = "Name of the AKS cluster"
  value       = module.compute.aks_cluster_name
}

output "aks_cluster_id" {
  description = "ID of the AKS cluster"
  value       = module.compute.aks_cluster_id
}

output "kube_config" {
  description = "Kubernetes configuration for the AKS cluster"
  value       = module.compute.kube_config_raw
  sensitive   = true
}

output "aks_host" {
  description = "AKS cluster host"
  value       = module.compute.aks_host
  sensitive   = true
}

# Container Registry Outputs
output "acr_name" {
  description = "Name of the Azure Container Registry"
  value       = module.compute.acr_name
}

output "acr_login_server" {
  description = "Login server URL for ACR"
  value       = module.compute.acr_login_server
}

# Database Outputs
output "cosmosdb_account_name" {
  description = "Name of the Cosmos DB account"
  value       = module.ai_services.cosmosdb_account_name
}

output "cosmosdb_endpoint" {
  description = "Endpoint for Cosmos DB"
  value       = module.ai_services.cosmosdb_endpoint
}

output "cosmosdb_primary_key" {
  description = "Primary key for Cosmos DB"
  value       = module.ai_services.cosmosdb_primary_key
  sensitive   = true
}

# AI Services Outputs
output "openai_endpoint" {
  description = "Endpoint for Azure OpenAI"
  value       = module.ai_services.openai_endpoint
}

output "cognitive_services_endpoint" {
  description = "Endpoint for Cognitive Services"
  value       = module.ai_services.cognitive_services_endpoint
}

output "ai_search_endpoint" {
  description = "Endpoint for AI Search"
  value       = module.ai_services.ai_search_endpoint
}

# Storage Outputs
output "storage_account_name" {
  description = "Name of the storage account"
  value       = module.ai_services.storage_account_name
}

output "storage_account_key" {
  description = "Primary key for storage account"
  value       = module.ai_services.storage_account_key
  sensitive   = true
}

# Key Vault Outputs
output "key_vault_name" {
  description = "Name of the Key Vault"
  value       = module.ai_services.key_vault_name
}

output "key_vault_id" {
  description = "ID of the Key Vault"
  value       = module.ai_services.key_vault_id
}

# Monitoring Outputs
output "log_analytics_workspace_id" {
  description = "ID of the Log Analytics workspace"
  value       = module.ai_services.log_analytics_workspace_id
}

output "application_insights_id" {
  description = "ID of the Application Insights"
  value       = module.ai_services.application_insights_id
}

output "application_insights_instrumentation_key" {
  description = "Instrumentation key for Application Insights"
  value       = module.ai_services.application_insights_instrumentation_key
  sensitive   = true
}

# Service Bus Outputs
output "servicebus_namespace_name" {
  description = "Name of the Service Bus namespace"
  value       = module.ai_services.servicebus_namespace_name
}

output "servicebus_connection_string" {
  description = "Connection string for Service Bus"
  value       = module.ai_services.servicebus_connection_string
  sensitive   = true
}

# Redis Outputs
output "redis_hostname" {
  description = "Hostname for Redis Cache"
  value       = module.ai_services.redis_hostname
}

output "redis_ssl_port" {
  description = "SSL port for Redis Cache"
  value       = module.ai_services.redis_ssl_port
}

output "redis_primary_key" {
  description = "Primary key for Redis Cache"
  value       = module.ai_services.redis_primary_key
  sensitive   = true
}

# API Management Outputs (if enabled)
output "apim_name" {
  description = "Name of the API Management service"
  value       = var.enable_apim ? module.compute.apim_name : null
}

output "apim_gateway_url" {
  description = "Gateway URL for API Management"
  value       = var.enable_apim ? module.compute.apim_gateway_url : null
}

# General Outputs
output "environment" {
  description = "The deployment environment"
  value       = var.environment
}

output "resource_names" {
  description = "Map of all resource names"
  value       = local.resource_names
}

output "common_tags" {
  description = "Common tags applied to all resources"
  value       = local.common_tags
}