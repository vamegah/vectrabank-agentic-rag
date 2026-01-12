# Staging Environment Configuration

environment = "staging"
location    = "eastus2"

# Network Configuration
vnet_address_space           = ["10.1.0.0/16"]
aks_subnet_cidr             = "10.1.1.0/24"
appgw_subnet_cidr           = "10.1.2.0/24"
private_endpoint_subnet_cidr = "10.1.3.0/24"

# AKS Configuration
aks_node_count         = 5
aks_vm_size           = "Standard_D8s_v3"
aks_enable_auto_scaling = true
aks_min_count         = 5
aks_max_count         = 15

# Cosmos DB Configuration
cosmosdb_offer_type       = "Standard"
cosmosdb_consistency_level = "Session"

# Redis Configuration
redis_capacity = 2
redis_family   = "C"
redis_sku_name = "Standard"

# AI Services Configuration
openai_sku_name        = "S0"
cognitive_services_sku = "S0"

# Security Configuration
enable_private_endpoints = true
enable_network_policies = true
allowed_ips = [
  # Add staging environment IPs here
]

# Monitoring Configuration
log_retention_days = 60

# Feature Flags
enable_apim       = true
enable_functions  = false
enable_event_hubs = true

# Cost Center
cost_center = "R&D-AI-Banking-Staging"