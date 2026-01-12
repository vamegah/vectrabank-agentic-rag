# OpenAI Outputs
output "openai_endpoint" {
  description = "Endpoint for Azure OpenAI"
  value       = azurerm_cognitive_account.openai.endpoint
}

output "openai_primary_key" {
  description = "Primary key for Azure OpenAI"
  value       = azurerm_cognitive_account.openai.primary_access_key
  sensitive   = true
}

output "openai_secondary_key" {
  description = "Secondary key for Azure OpenAI"
  value       = azurerm_cognitive_account.openai.secondary_access_key
  sensitive   = true
}

# Cognitive Services Outputs
output "cognitive_services_endpoint" {
  description = "Endpoint for Cognitive Services"
  value       = azurerm_cognitive_account.cognitive.endpoint
}

output "cognitive_services_primary_key" {
  description = "Primary key for Cognitive Services"
  value       = azurerm_cognitive_account.cognitive.primary_access_key
  sensitive   = true
}

# AI Search Outputs
output "ai_search_endpoint" {
  description = "Endpoint for AI Search"
  value       = azurerm_search_service.search.primary_endpoint
}

output "ai_search_admin_key" {
  description = "Admin key for AI Search"
  value       = azurerm_search_service.search.primary_key
  sensitive   = true
}

output "ai_search_query_key" {
  description = "Query key for AI Search"
  value       = azurerm_search_service.search.query_keys[0].key
  sensitive   = true
}

# Cosmos DB Outputs
output "cosmosdb_account_name" {
  description = "Name of the Cosmos DB account"
  value       = azurerm_cosmosdb_account.cosmos.name
}

output "cosmosdb_endpoint" {
  description = "Endpoint for Cosmos DB"
  value       = azurerm_cosmosdb_account.cosmos.endpoint
}

output "cosmosdb_primary_key" {
  description = "Primary key for Cosmos DB"
  value       = azurerm_cosmosdb_account.cosmos.primary_key
  sensitive   = true
}

output "cosmosdb_connection_string" {
  description = "Connection string for Cosmos DB"
  value       = azurerm_cosmosdb_account.cosmos.primary_connection_string
  sensitive   = true
}

output "cosmosdb_read_endpoints" {
  description = "Read endpoints for Cosmos DB"
  value       = azurerm_cosmosdb_account.cosmos.read_endpoints
}

# Redis Outputs
output "redis_hostname" {
  description = "Hostname for Redis Cache"
  value       = azurerm_redis_cache.redis.hostname
}

output "redis_ssl_port" {
  description = "SSL port for Redis Cache"
  value       = azurerm_redis_cache.redis.ssl_port
}

output "redis_primary_key" {
  description = "Primary key for Redis Cache"
  value       = azurerm_redis_cache.redis.primary_access_key
  sensitive   = true
}

output "redis_secondary_key" {
  description = "Secondary key for Redis Cache"
  value       = azurerm_redis_cache.redis.secondary_access_key
  sensitive   = true
}

# Service Bus Outputs
output "servicebus_namespace_name" {
  description = "Name of the Service Bus namespace"
  value       = azurerm_servicebus_namespace.servicebus.name
}

output "servicebus_default_primary_connection_string" {
  description = "Default primary connection string for Service Bus"
  value       = azurerm_servicebus_namespace.servicebus.default_primary_connection_string
  sensitive   = true
}

output "servicebus_default_primary_key" {
  description = "Default primary key for Service Bus"
  value       = azurerm_servicebus_namespace.servicebus.default_primary_key
  sensitive   = true
}

# Key Vault Outputs
output "key_vault_name" {
  description = "Name of the Key Vault"
  value       = azurerm_key_vault.kv.name
}

output "key_vault_id" {
  description = "ID of the Key Vault"
  value       = azurerm_key_vault.kv.id
}

output "key_vault_uri" {
  description = "URI of the Key Vault"
  value       = azurerm_key_vault.kv.vault_uri
}

# Storage Outputs
output "storage_account_name" {
  description = "Name of the storage account"
  value       = azurerm_storage_account.storage.name
}

output "storage_account_key" {
  description = "Primary key for storage account"
  value       = azurerm_storage_account.storage.primary_access_key
  sensitive   = true
}

output "storage_connection_string" {
  description = "Connection string for storage account"
  value       = azurerm_storage_account.storage.primary_connection_string
  sensitive   = true
}

output "storage_containers" {
  description = "Names of storage containers created"
  value = {
    knowledge_documents = azurerm_storage_container.knowledge_documents.name
    vector_embeddings   = azurerm_storage_container.vector_embeddings.name
    model_artifacts     = azurerm_storage_container.model_artifacts.name
    logs                = azurerm_storage_container.logs.name
  }
}

# Monitoring Outputs
output "log_analytics_workspace_id" {
  description = "ID of the Log Analytics workspace"
  value       = azurerm_log_analytics_workspace.log_analytics.id
}

output "log_analytics_workspace_name" {
  description = "Name of the Log Analytics workspace"
  value       = azurerm_log_analytics_workspace.log_analytics.name
}

output "application_insights_id" {
  description = "ID of the Application Insights"
  value       = azurerm_application_insights.app_insights.id
}

output "application_insights_name" {
  description = "Name of the Application Insights"
  value       = azurerm_application_insights.app_insights.name
}

output "application_insights_instrumentation_key" {
  description = "Instrumentation key for Application Insights"
  value       = azurerm_application_insights.app_insights.instrumentation_key
  sensitive   = true
}

output "application_insights_app_id" {
  description = "App ID for Application Insights"
  value       = azurerm_application_insights.app_insights.app_id
}

# Event Hubs Outputs
output "eventhub_namespace_name" {
  description = "Name of the Event Hub namespace"
  value       = var.enable_event_hubs ? azurerm_eventhub_namespace.eventhub[0].name : null
}

output "eventhub_connection_string" {
  description = "Connection string for Event Hubs"
  value       = var.enable_event_hubs ? azurerm_eventhub_namespace.eventhub[0].default_primary_connection_string : null
  sensitive   = true
}

# Functions Outputs
output "function_app_name" {
  description = "Name of the Function App"
  value       = var.enable_functions ? azurerm_function_app.functions[0].name : null
}

output "function_app_default_hostname" {
  description = "Default hostname of the Function App"
  value       = var.enable_functions ? azurerm_function_app.functions[0].default_hostname : null
}

# AI Services Resource Group
output "ai_resource_group_name" {
  description = "Name of the AI services resource group"
  value       = azurerm_resource_group.ai_rg.name
}

output "ai_resource_group_id" {
  description = "ID of the AI services resource group"
  value       = azurerm_resource_group.ai_rg.id
}

# Private Endpoint Outputs
output "private_endpoint_ips" {
  description = "Map of private endpoint IP addresses"
  value = var.enable_private_endpoints ? {
    openai     = azurerm_private_endpoint.openai[0].private_service_connection[0].private_ip_address
    search     = azurerm_private_endpoint.search[0].private_service_connection[0].private_ip_address
    cosmos     = azurerm_private_endpoint.cosmos[0].private_service_connection[0].private_ip_address
    redis      = azurerm_private_endpoint.redis[0].private_service_connection[0].private_ip_address
    servicebus = azurerm_private_endpoint.servicebus[0].private_service_connection[0].private_ip_address
    keyvault   = azurerm_private_endpoint.keyvault[0].private_service_connection[0].private_ip_address
    storage    = azurerm_private_endpoint.storage[0].private_service_connection[0].private_ip_address
  } : {}
}