# Create AI Services Resource Group
resource "azurerm_resource_group" "ai_rg" {
  name     = "${var.naming_prefix}-${var.environment}-ai-rg"
  location = var.location
  tags     = var.common_tags
}

# Create Azure OpenAI Service
resource "azurerm_cognitive_account" "openai" {
  name                = "${var.naming_prefix}-${var.environment}-openai"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  kind                = "OpenAI"
  sku_name           = var.openai_sku_name
  
  custom_subdomain_name = "${var.naming_prefix}-${var.environment}-openai"
  
  identity {
    type = "SystemAssigned"
  }
  
  network_acls {
    default_action = var.enable_private_endpoints ? "Deny" : "Allow"
    
    dynamic "ip_rule" {
      for_each = var.allowed_ai_ips
      content {
        ip_range = ip_rule.value
      }
    }
    
    virtual_network_rules {
      subnet_id = var.private_endpoints_subnet_id
    }
  }
  
  tags = var.common_tags
}

# Create OpenAI Deployments
resource "azurerm_cognitive_deployment" "gpt4" {
  name                 = "gpt-4"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  rai_policy_name      = "Microsoft.Default"
  
  model {
    format  = "OpenAI"
    name    = "gpt-4"
    version = "0613"
  }
  
  scale {
    type     = "Standard"
    tier     = "Standard"
    capacity = 10
  }
}

resource "azurerm_cognitive_deployment" "gpt35" {
  name                 = "gpt-35-turbo"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  rai_policy_name      = "Microsoft.Default"
  
  model {
    format  = "OpenAI"
    name    = "gpt-35-turbo"
    version = "0613"
  }
  
  scale {
    type     = "Standard"
    tier     = "Standard"
    capacity = 20
  }
}

resource "azurerm_cognitive_deployment" "embedding" {
  name                 = "text-embedding-ada-002"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  rai_policy_name      = "Microsoft.Default"
  
  model {
    format  = "OpenAI"
    name    = "text-embedding-ada-002"
    version = "2"
  }
  
  scale {
    type     = "Standard"
    tier     = "Standard"
    capacity = 50
  }
}

# Create Azure AI Search
resource "azurerm_search_service" "search" {
  name                = "${var.naming_prefix}-${var.environment}-search"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  sku                 = "standard"
  
  replica_count = 3
  partition_count = 1
  
  public_network_access_enabled = !var.enable_private_endpoints
  
  tags = var.common_tags
}

# Create Cognitive Services Account
resource "azurerm_cognitive_account" "cognitive" {
  name                = "${var.naming_prefix}-${var.environment}-cognitive"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  kind                = "CognitiveServices"
  sku_name           = var.cognitive_services_sku
  
  custom_subdomain_name = "${var.naming_prefix}-${var.environment}-cognitive"
  
  identity {
    type = "SystemAssigned"
  }
  
  network_acls {
    default_action = var.enable_private_endpoints ? "Deny" : "Allow"
    
    dynamic "ip_rule" {
      for_each = var.allowed_ai_ips
      content {
        ip_range = ip_rule.value
      }
    }
    
    virtual_network_rules {
      subnet_id = var.private_endpoints_subnet_id
    }
  }
  
  tags = var.common_tags
}

# Create Cosmos DB Account
resource "azurerm_cosmosdb_account" "cosmos" {
  name                = "${var.naming_prefix}-${var.environment}-cosmos"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  offer_type          = var.cosmosdb_offer_type
  kind               = "GlobalDocumentDB"
  
  enable_automatic_failover = true
  enable_free_tier         = var.environment == "dev" ? true : false
  
  consistency_policy {
    consistency_level       = var.cosmosdb_consistency_level
    max_interval_in_seconds = 5
    max_staleness_prefix    = 100
  }
  
  geo_location {
    location          = var.location
    failover_priority = 0
  }
  
  # Secondary region for HA
  geo_location {
    location          = var.cosmosdb_secondary_location
    failover_priority = 1
  }
  
  capabilities {
    name = "EnableServerless"
  }
  
  capabilities {
    name = "EnableMongo"
  }
  
  backup {
    type                = "Continuous"
    retention_in_hours  = 720
  }
  
  network_acl_bypass_for_azure_services = true
  
  dynamic "virtual_network_rule" {
    for_each = var.enable_private_endpoints ? [1] : []
    content {
      id = var.private_endpoints_subnet_id
    }
  }
  
  tags = var.common_tags
}

# Create Cosmos DB SQL Databases and Containers
resource "azurerm_cosmosdb_sql_database" "vectrabank" {
  name                = "VectraBank"
  resource_group_name = azurerm_cosmosdb_account.cosmos.resource_group_name
  account_name        = azurerm_cosmosdb_account.cosmos.name
}

# Agent State Container
resource "azurerm_cosmosdb_sql_container" "agent_state" {
  name                  = "AgentState"
  resource_group_name   = azurerm_cosmosdb_account.cosmos.resource_group_name
  account_name          = azurerm_cosmosdb_account.cosmos.name
  database_name         = azurerm_cosmosdb_sql_database.vectrabank.name
  partition_key_path    = "/partitionKey"
  partition_key_version = 1
  
  throughput = 400
  
  indexing_policy {
    indexing_mode = "consistent"
    
    included_path {
      path = "/*"
    }
    
    excluded_path {
      path = "/_etag/?"
    }
  }
  
  unique_key {
    paths = ["/id", "/agentId"]
  }
}

# Conversation History Container
resource "azurerm_cosmosdb_sql_container" "conversations" {
  name                  = "Conversations"
  resource_group_name   = azurerm_cosmosdb_account.cosmos.resource_group_name
  account_name          = azurerm_cosmosdb_account.cosmos.name
  database_name         = azurerm_cosmosdb_sql_database.vectrabank.name
  partition_key_path    = "/customerId"
  partition_key_version = 1
  
  throughput = 1000
  
  indexing_policy {
    indexing_mode = "consistent"
    
    included_path {
      path = "/*"
    }
  }
}

# Knowledge Base Container
resource "azurerm_cosmosdb_sql_container" "knowledge_base" {
  name                  = "KnowledgeBase"
  resource_group_name   = azurerm_cosmosdb_account.cosmos.resource_group_name
  account_name          = azurerm_cosmosdb_account.cosmos.name
  database_name         = azurerm_cosmosdb_sql_database.vectrabank.name
  partition_key_path    = "/documentType"
  partition_key_version = 1
  
  throughput = 400
  
  indexing_policy {
    indexing_mode = "consistent"
    
    included_path {
      path = "/*"
    }
  }
}

# Create Azure Cache for Redis
resource "azurerm_redis_cache" "redis" {
  name                = "${var.naming_prefix}-${var.environment}-redis"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  capacity            = var.redis_capacity
  family              = var.redis_family
  sku_name           = "${var.redis_family}_${var.redis_sku_name}"
  enable_non_ssl_port = false
  minimum_tls_version = "1.2"
  
  redis_configuration {
    maxmemory_reserved = 50
    maxmemory_delta    = 50
    maxmemory_policy   = "allkeys-lru"
  }
  
  patch_schedule {
    day_of_week    = "Saturday"
    start_hour_utc = 2
  }
  
  tags = var.common_tags
}

# Create Service Bus Namespace
resource "azurerm_servicebus_namespace" "servicebus" {
  name                = "${var.naming_prefix}-${var.environment}-sb"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  sku                 = "Premium"
  capacity            = 1
  
  zone_redundant = true
  
  tags = var.common_tags
}

# Create Service Bus Queues
resource "azurerm_servicebus_queue" "agent_requests" {
  name                = "agent-requests"
  namespace_id        = azurerm_servicebus_namespace.servicebus.id
  
  max_size_in_megabytes = 5120
  lock_duration        = "PT30S"
  requires_session     = false
  default_message_ttl  = "P14D"
  
  enable_partitioning = false
}

resource "azurerm_servicebus_queue" "agent_responses" {
  name                = "agent-responses"
  namespace_id        = azurerm_servicebus_namespace.servicebus.id
  
  max_size_in_megabytes = 5120
  lock_duration        = "PT30S"
  requires_session     = false
  default_message_ttl  = "P14D"
  
  enable_partitioning = false
}

resource "azurerm_servicebus_queue" "workflow_orchestration" {
  name                = "workflow-orchestration"
  namespace_id        = azurerm_servicebus_namespace.servicebus.id
  
  max_size_in_megabytes = 5120
  lock_duration        = "PT30S"
  requires_session     = false
  default_message_ttl  = "P14D"
  
  enable_partitioning = false
}

# Create Service Bus Topics
resource "azurerm_servicebus_topic" "agent_events" {
  name                = "agent-events"
  namespace_id        = azurerm_servicebus_namespace.servicebus.id
  
  max_size_in_megabytes = 5120
  default_message_ttl  = "P1D"
  
  enable_partitioning = true
}

# Create Topic Subscriptions
resource "azurerm_servicebus_subscription" "agent_events_monitoring" {
  name                = "monitoring"
  topic_id            = azurerm_servicebus_topic.agent_events.id
  
  max_delivery_count = 10
  lock_duration      = "PT1M"
  
  enable_batched_operations = true
}

resource "azurerm_servicebus_subscription" "agent_events_audit" {
  name                = "audit"
  topic_id            = azurerm_servicebus_topic.agent_events.id
  
  max_delivery_count = 10
  lock_duration      = "PT1M"
  
  enable_batched_operations = true
}

# Create Event Hub Namespace
resource "azurerm_eventhub_namespace" "eventhub" {
  count = var.enable_event_hubs ? 1 : 0
  
  name                = "${var.naming_prefix}-${var.environment}-eh"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  sku                 = "Standard"
  capacity            = 1
  
  auto_inflate_enabled     = true
  maximum_throughput_units = 10
  
  zone_redundant = true
  
  tags = var.common_tags
}

# Create Event Hubs
resource "azurerm_eventhub" "agent_telemetry" {
  count = var.enable_event_hubs ? 1 : 0
  
  name                = "agent-telemetry"
  namespace_name      = azurerm_eventhub_namespace.eventhub[0].name
  resource_group_name = azurerm_resource_group.ai_rg.name
  partition_count     = 4
  message_retention   = 7
}

resource "azurerm_eventhub" "customer_interactions" {
  count = var.enable_event_hubs ? 1 : 0
  
  name                = "customer-interactions"
  namespace_name      = azurerm_eventhub_namespace.eventhub[0].name
  resource_group_name = azurerm_resource_group.ai_rg.name
  partition_count     = 8
  message_retention   = 30
}

# Create Key Vault
resource "azurerm_key_vault" "kv" {
  name                = "${var.naming_prefix}-${var.environment}-kv"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  tenant_id           = var.tenant_id
  sku_name           = "standard"
  
  enabled_for_deployment          = true
  enabled_for_disk_encryption     = true
  enabled_for_template_deployment = true
  
  enable_rbac_authorization = true
  
  network_acls {
    default_action = var.enable_private_endpoints ? "Deny" : "Allow"
    bypass         = "AzureServices"
    
    dynamic "ip_rule" {
      for_each = var.allowed_kv_ips
      content {
        ip_range = ip_rule.value
      }
    }
    
    virtual_network_subnet_ids = [var.private_endpoints_subnet_id]
  }
  
  tags = var.common_tags
}

# Store Secrets in Key Vault
resource "azurerm_key_vault_secret" "cosmosdb_connection_string" {
  name         = "cosmosdb-connection-string"
  value        = azurerm_cosmosdb_account.cosmos.primary_connection_string
  key_vault_id = azurerm_key_vault.kv.id
  
  content_type = "text/plain"
  
  depends_on = [
    azurerm_key_vault.kv
  ]
}

resource "azurerm_key_vault_secret" "redis_connection_string" {
  name         = "redis-connection-string"
  value        = "rediss://:${azurerm_redis_cache.redis.primary_access_key}@${azurerm_redis_cache.redis.hostname}:${azurerm_redis_cache.redis.ssl_port}"
  key_vault_id = azurerm_key_vault.kv.id
  
  content_type = "text/plain"
}

resource "azurerm_key_vault_secret" "servicebus_connection_string" {
  name         = "servicebus-connection-string"
  value        = azurerm_servicebus_namespace.servicebus.default_primary_connection_string
  key_vault_id = azurerm_key_vault.kv.id
  
  content_type = "text/plain"
}

resource "azurerm_key_vault_secret" "openai_api_key" {
  name         = "openai-api-key"
  value        = azurerm_cognitive_account.openai.primary_access_key
  key_vault_id = azurerm_key_vault.kv.id
  
  content_type = "text/plain"
}

resource "azurerm_key_vault_secret" "search_admin_key" {
  name         = "search-admin-key"
  value        = azurerm_search_service.search.primary_key
  key_vault_id = azurerm_key_vault.kv.id
  
  content_type = "text/plain"
}

# Create Storage Account
resource "azurerm_storage_account" "storage" {
  name                = "${replace(var.naming_prefix, "-", "")}${var.environment}st${var.resource_suffix}"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  account_tier        = "Standard"
  account_replication_type = "GRS"
  account_kind       = "StorageV2"
  
  enable_https_traffic_only = true
  min_tls_version          = "TLS1_2"
  
  network_rules {
    default_action = var.enable_private_endpoints ? "Deny" : "Allow"
    bypass         = ["AzureServices"]
    
    dynamic "ip_rules" {
      for_each = var.allowed_storage_ips
      content {
        ip_range = ip_rules.value
      }
    }
    
    virtual_network_subnet_ids = [var.private_endpoints_subnet_id]
  }
  
  blob_properties {
    versioning_enabled = true
    change_feed_enabled = true
    
    container_delete_retention_policy {
      days = 30
    }
    
    delete_retention_policy {
      days = 30
    }
  }
  
  tags = var.common_tags
}

# Create Storage Containers
resource "azurerm_storage_container" "knowledge_documents" {
  name                  = "knowledge-documents"
  storage_account_name  = azurerm_storage_account.storage.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "vector_embeddings" {
  name                  = "vector-embeddings"
  storage_account_name  = azurerm_storage_account.storage.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "model_artifacts" {
  name                  = "model-artifacts"
  storage_account_name  = azurerm_storage_account.storage.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "logs" {
  name                  = "logs"
  storage_account_name  = azurerm_storage_account.storage.name
  container_access_type = "private"
}

# Create Log Analytics Workspace
resource "azurerm_log_analytics_workspace" "log_analytics" {
  name                = "${var.naming_prefix}-${var.environment}-la"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days
  
  daily_quota_gb = 1
  
  tags = var.common_tags
}

# Create Application Insights
resource "azurerm_application_insights" "app_insights" {
  name                = "${var.naming_prefix}-${var.environment}-ai"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  application_type    = "web"
  workspace_id        = azurerm_log_analytics_workspace.log_analytics.id
  
  sampling_percentage = 100
  
  tags = var.common_tags
}

# Create Private Endpoints
resource "azurerm_private_endpoint" "openai" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_cognitive_account.openai.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_cognitive_account.openai.name}-psc"
    private_connection_resource_id = azurerm_cognitive_account.openai.id
    is_manual_connection           = false
    subresource_names              = ["account"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["openai"]]
  }
  
  tags = var.common_tags
}

resource "azurerm_private_endpoint" "search" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_search_service.search.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_search_service.search.name}-psc"
    private_connection_resource_id = azurerm_search_service.search.id
    is_manual_connection           = false
    subresource_names              = ["searchService"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["search"]]
  }
  
  tags = var.common_tags
}

resource "azurerm_private_endpoint" "cosmos" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_cosmosdb_account.cosmos.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_cosmosdb_account.cosmos.name}-psc"
    private_connection_resource_id = azurerm_cosmosdb_account.cosmos.id
    is_manual_connection           = false
    subresource_names              = ["Sql"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["cosmos"]]
  }
  
  tags = var.common_tags
}

resource "azurerm_private_endpoint" "redis" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_redis_cache.redis.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_redis_cache.redis.name}-psc"
    private_connection_resource_id = azurerm_redis_cache.redis.id
    is_manual_connection           = false
    subresource_names              = ["redisCache"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["redis"]]
  }
  
  tags = var.common_tags
}

resource "azurerm_private_endpoint" "servicebus" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_servicebus_namespace.servicebus.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_servicebus_namespace.servicebus.name}-psc"
    private_connection_resource_id = azurerm_servicebus_namespace.servicebus.id
    is_manual_connection           = false
    subresource_names              = ["namespace"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["servicebus"]]
  }
  
  tags = var.common_tags
}

resource "azurerm_private_endpoint" "keyvault" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_key_vault.kv.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_key_vault.kv.name}-psc"
    private_connection_resource_id = azurerm_key_vault.kv.id
    is_manual_connection           = false
    subresource_names              = ["vault"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["vault"]]
  }
  
  tags = var.common_tags
}

resource "azurerm_private_endpoint" "storage" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${azurerm_storage_account.storage.name}-pe"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${azurerm_storage_account.storage.name}-psc"
    private_connection_resource_id = azurerm_storage_account.storage.id
    is_manual_connection           = false
    subresource_names              = ["blob"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["blob"]]
  }
  
  tags = var.common_tags
}

# Create Azure Functions (if enabled)
resource "azurerm_function_app" "functions" {
  count = var.enable_functions ? 1 : 0
  
  name                = "${var.naming_prefix}-${var.environment}-func"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  app_service_plan_id = azurerm_app_service_plan.functions[0].id
  storage_account_name       = azurerm_storage_account.storage.name
  storage_account_access_key = azurerm_storage_account.storage.primary_access_key
  
  os_type = "linux"
  version = "~4"
  
  site_config {
    linux_fx_version = "PYTHON|3.9"
    app_scale_limit  = 10
    always_on        = true
    
    cors {
      allowed_origins = ["*"]
    }
  }
  
  app_settings = {
    "WEBSITE_RUN_FROM_PACKAGE" = "1"
    "FUNCTIONS_WORKER_RUNTIME" = "python"
    "AzureWebJobsStorage"      = azurerm_storage_account.storage.primary_connection_string
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.common_tags
  
  depends_on = [
    azurerm_app_service_plan.functions
  ]
}

resource "azurerm_app_service_plan" "functions" {
  count = var.enable_functions ? 1 : 0
  
  name                = "${var.naming_prefix}-${var.environment}-func-asp"
  location            = azurerm_resource_group.ai_rg.location
  resource_group_name = azurerm_resource_group.ai_rg.name
  kind                = "Linux"
  reserved            = true
  
  sku {
    tier = "Premium"
    size = "P1V2"
  }
  
  tags = var.common_tags
}

# Grant Managed Identities Access
resource "azurerm_role_assignment" "openai_to_keyvault" {
  principal_id         = azurerm_cognitive_account.openai.identity[0].principal_id
  role_definition_name = "Key Vault Secrets User"
  scope               = azurerm_key_vault.kv.id
}

resource "azurerm_role_assignment" "functions_to_keyvault" {
  count = var.enable_functions ? 1 : 0
  
  principal_id         = azurerm_function_app.functions[0].identity[0].principal_id
  role_definition_name = "Key Vault Secrets User"
  scope               = azurerm_key_vault.kv.id
}

resource "azurerm_role_assignment" "functions_to_storage" {
  count = var.enable_functions ? 1 : 0
  
  principal_id         = azurerm_function_app.functions[0].identity[0].principal_id
  role_definition_name = "Storage Blob Data Contributor"
  scope               = azurerm_storage_account.storage.id
}

# Grant AKS access to AI services
resource "azurerm_role_assignment" "aks_to_openai" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Cognitive Services OpenAI User"
  scope               = azurerm_cognitive_account.openai.id
}

resource "azurerm_role_assignment" "aks_to_cognitive" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Cognitive Services User"
  scope               = azurerm_cognitive_account.cognitive.id
}

resource "azurerm_role_assignment" "aks_to_search" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Search Service Contributor"
  scope               = azurerm_search_service.search.id
}

resource "azurerm_role_assignment" "aks_to_keyvault" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Key Vault Secrets User"
  scope               = azurerm_key_vault.kv.id
}

resource "azurerm_role_assignment" "aks_to_cosmos" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Cosmos DB Account Reader"
  scope               = azurerm_cosmosdb_account.cosmos.id
}

resource "azurerm_role_assignment" "aks_to_servicebus" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Azure Service Bus Data Sender"
  scope               = azurerm_servicebus_namespace.servicebus.id
}

resource "azurerm_role_assignment" "aks_to_redis" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Redis Cache Contributor"
  scope               = azurerm_redis_cache.redis.id
}

resource "azurerm_role_assignment" "aks_to_storage" {
  principal_id         = var.aks_managed_identity_id
  role_definition_name = "Storage Blob Data Contributor"
  scope               = azurerm_storage_account.storage.id
}