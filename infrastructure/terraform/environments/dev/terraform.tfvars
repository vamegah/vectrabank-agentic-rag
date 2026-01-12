# Development Environment Configuration

environment = "dev"
location    = "eastus2"

# Network Configuration
vnet_address_space           = ["10.0.0.0/16"]
aks_subnet_cidr             = "10.0.1.0/24"
appgw_subnet_cidr           = "10.0.2.0/24"
private_endpoint_subnet_cidr = "10.0.3.0/24"

# AKS Configuration
aks_node_count         = 3
aks_vm_size           = "Standard_D4s_v3"
aks_enable_auto_scaling = true
aks_min_count         = 3
aks_max_count         = 10

# Cosmos DB Configuration
cosmosdb_offer_type       = "Standard"
cosmosdb_consistency_level = "Session"

# Redis Configuration
redis_capacity = 1
redis_family   = "C"
redis_sku_name = "Standard"

# AI Services Configuration
openai_sku_name        = "S0"
cognitive_services_sku = "S0"

# Security Configuration
enable_private_endpoints = true
enable_network_policies = true
allowed_ips = [
  # Add developer IPs here
]

# Monitoring Configuration
log_retention_days = 30

# Feature Flags
enable_apim       = false  # Disable APIM in dev for cost savings
enable_functions  = false
enable_event_hubs = true

# Cost Center
cost_center = "R&D-AI-Banking-Dev"