# Production Environment Configuration

environment = "prod"
location    = "eastus2"

# Network Configuration
vnet_address_space           = ["10.2.0.0/16"]
aks_subnet_cidr             = "10.2.1.0/24"
appgw_subnet_cidr           = "10.2.2.0/24"
private_endpoint_subnet_cidr = "10.2.3.0/24"

# AKS Configuration
aks_node_count         = 10
aks_vm_size           = "Standard_D16s_v3"
aks_enable_auto_scaling = true
aks_min_count         = 10
aks_max_count         = 30

# Cosmos DB Configuration
cosmosdb_offer_type       = "Standard"
cosmosdb_consistency_level = "Strong"

# Redis Configuration
redis_capacity = 4
redis_family   = "P"
redis_sku_name = "Premium"

# AI Services Configuration
openai_sku_name        = "S0"
cognitive_services_sku = "S0"

# Security Configuration
enable_private_endpoints = true
enable_network_policies = true
allowed_ips = [
  # Add production environment IPs here
]

# Monitoring Configuration
log_retention_days = 90

# Feature Flags
enable_apim       = true
enable_functions  = true
enable_event_hubs = true

# Cost Center
cost_center = "R&D-AI-Banking-Prod"