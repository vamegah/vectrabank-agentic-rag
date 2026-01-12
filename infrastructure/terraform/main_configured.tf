# Create Main Resource Group
resource "azurerm_resource_group" "main" {
  name     = local.resource_names.resource_group
  location = var.location
  tags     = local.common_tags
}

# Call Networking Module
module "networking" {
  source = "./modules/networking"
  
  environment                  = var.environment
  location                    = var.location
  naming_prefix               = local.naming_prefix
  common_tags                 = local.common_tags
  vnet_address_space          = var.vnet_address_space
  aks_subnet_cidr            = var.aks_subnet_cidr
  appgw_subnet_cidr          = var.appgw_subnet_cidr
  private_endpoint_subnet_cidr = var.private_endpoint_subnet_cidr
  virtual_network_name        = local.resource_names.vnet
  enable_private_endpoints    = var.enable_private_endpoints
  enable_network_policies     = var.enable_network_policies
}

# Call Compute Module
module "compute" {
  source = "./modules/compute"
  
  environment                  = var.environment
  location                    = var.location
  naming_prefix               = local.naming_prefix
  common_tags                 = local.common_tags
  acr_name                    = local.resource_names.acr
  aks_cluster_name            = local.resource_names.aks
  aks_subnet_id               = module.networking.aks_subnet_id
  private_endpoints_subnet_id = module.networking.private_endpoints_subnet_id
  network_resource_group_id   = module.networking.network_resource_group_id
  log_analytics_workspace_id  = module.ai_services.log_analytics_workspace_id
  aks_admin_group_ids         = var.aks_admin_group_ids
  enable_private_endpoints    = var.enable_private_endpoints
  private_dns_zone_ids        = module.networking.private_dns_zones
  enable_apim                 = var.enable_apim
  apim_name                   = local.resource_names.apim
  apim_subnet_id              = module.networking.appgw_subnet_id
  
  depends_on = [
    module.networking
  ]
}

# Call AI Services Module
module "ai_services" {
  source = "./modules/ai_services"
  
  environment                  = var.environment
  location                    = var.location
  naming_prefix               = local.naming_prefix
  common_tags                 = local.common_tags
  resource_suffix             = local.resource_suffix
  tenant_id                   = data.azurerm_client_config.current.tenant_id
  private_endpoints_subnet_id = module.networking.private_endpoints_subnet_id
  enable_private_endpoints    = var.enable_private_endpoints
  private_dns_zone_ids        = module.networking.private_dns_zones
  openai_sku_name            = var.openai_sku_name
  cognitive_services_sku      = var.cognitive_services_sku
  cosmosdb_offer_type        = var.cosmosdb_offer_type
  cosmosdb_consistency_level = var.cosmosdb_consistency_level
  redis_capacity             = var.redis_capacity
  redis_family               = var.redis_family
  redis_sku_name             = var.redis_sku_name
  log_retention_days         = var.log_retention_days
  enable_functions           = var.enable_functions
  enable_event_hubs          = var.enable_event_hubs
  aks_managed_identity_id    = module.compute.aks_kubelet_identity.object_id
  
  # Network Access Control
  allowed_ai_ips      = var.allowed_ips
  allowed_kv_ips      = var.allowed_ips
  allowed_storage_ips = var.allowed_ips
  
  depends_on = [
    module.networking,
    module.compute
  ]
}

# Create DNS Zone for Public Endpoints
resource "azurerm_dns_zone" "public" {
  count = var.environment == "prod" ? 1 : 0
  
  name                = "vectrabank.com"
  resource_group_name = azurerm_resource_group.main.name
  tags                = local.common_tags
}

# Create Azure Front Door for Global Load Balancing
resource "azurerm_frontdoor" "frontdoor" {
  count = var.environment == "prod" ? 1 : 0
  
  name                                         = "${local.naming_prefix}-${var.environment}-fd"
  resource_group_name                          = azurerm_resource_group.main.name
  enforce_backend_pools_certificate_name_check = false
  
  routing_rule {
    name               = "httpsRule"
    accepted_protocols = ["Https"]
    patterns_to_match  = ["/*"]
    frontend_endpoints = ["vectrabankFrontend"]
    forwarding_configuration {
      forwarding_protocol = "HttpsOnly"
      backend_pool_name   = "vectrabankBackend"
    }
  }
  
  backend_pool_load_balancing {
    name = "loadBalancingSettings1"
  }
  
  backend_pool_health_probe {
    name = "healthProbeSettings1"
  }
  
  backend_pool {
    name = "vectrabankBackend"
    
    backend {
      host_header = module.compute.apim_gateway_url
      address     = module.compute.apim_gateway_url
      http_port   = 80
      https_port  = 443
      priority    = 1
      weight      = 50
    }
    
    load_balancing_name = "loadBalancingSettings1"
    health_probe_name   = "healthProbeSettings1"
  }
  
  frontend_endpoint {
    name      = "vectrabankFrontend"
    host_name = "vectrabank.azurefd.net"
  }
  
  tags = local.common_tags
  
  depends_on = [
    module.compute
  ]
}

# Create Application Gateway for Ingress
resource "azurerm_application_gateway" "appgw" {
  count = var.environment == "prod" ? 1 : 0
  
  name                = "${local.naming_prefix}-${var.environment}-appgw"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.location
  
  sku {
    name     = "WAF_v2"
    tier     = "WAF_v2"
    capacity = 2
  }
  
  gateway_ip_configuration {
    name      = "appGatewayIpConfig"
    subnet_id = module.networking.appgw_subnet_id
  }
  
  frontend_port {
    name = "httpPort"
    port = 80
  }
  
  frontend_port {
    name = "httpsPort"
    port = 443
  }
  
  frontend_ip_configuration {
    name                 = "appGatewayFrontendIP"
    public_ip_address_id = azurerm_public_ip.appgw[0].id
  }
  
  backend_address_pool {
    name = "aksBackendPool"
    fqdns = [module.compute.aks_host]
  }
  
  backend_http_settings {
    name                  = "httpSettings"
    cookie_based_affinity = "Disabled"
    port                  = 80
    protocol              = "Http"
    request_timeout       = 20
  }
  
  http_listener {
    name                           = "httpListener"
    frontend_ip_configuration_name = "appGatewayFrontendIP"
    frontend_port_name             = "httpPort"
    protocol                       = "Http"
  }
  
  request_routing_rule {
    name                       = "httpRoutingRule"
    rule_type                  = "Basic"
    http_listener_name         = "httpListener"
    backend_address_pool_name  = "aksBackendPool"
    backend_http_settings_name = "httpSettings"
  }
  
  waf_configuration {
    enabled          = true
    firewall_mode    = "Prevention"
    rule_set_type    = "OWASP"
    rule_set_version = "3.0"
  }
  
  tags = local.common_tags
  
  depends_on = [
    module.networking,
    module.compute
  ]
}

resource "azurerm_public_ip" "appgw" {
  count = var.environment == "prod" ? 1 : 0
  
  name                = "${local.naming_prefix}-${var.environment}-appgw-pip"
  location            = var.location
  resource_group_name = azurerm_resource_group.main.name
  allocation_method   = "Static"
  sku                 = "Standard"
  
  tags = local.common_tags
}

# Create Azure Monitor Alert Rules
resource "azurerm_monitor_action_group" "critical" {
  name                = "${local.naming_prefix}-${var.environment}-critical-ag"
  resource_group_name = azurerm_resource_group.main.name
  short_name          = "critical"
  
  email_receiver {
    name          = "vectrabank-admin"
    email_address = "admin@vectrabank.com"
  }
  
  tags = local.common_tags
}

resource "azurerm_monitor_metric_alert" "high_cpu" {
  name                = "${local.naming_prefix}-${var.environment}-high-cpu-alert"
  resource_group_name = azurerm_resource_group.main.name
  scopes             = [module.compute.aks_cluster_id]
  description        = "Alert when AKS CPU usage is high"
  
  criteria {
    metric_namespace = "Microsoft.ContainerService/managedClusters"
    metric_name      = "node_cpu_usage_percentage"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 80
  }
  
  window_size = "PT5M"
  frequency   = "PT1M"
  
  action {
    action_group_id = azurerm_monitor_action_group.critical.id
  }
  
  tags = local.common_tags
  
  depends_on = [
    module.compute
  ]
}

resource "azurerm_monitor_metric_alert" "high_memory" {
  name                = "${local.naming_prefix}-${var.environment}-high-memory-alert"
  resource_group_name = azurerm_resource_group.main.name
  scopes             = [module.compute.aks_cluster_id]
  description        = "Alert when AKS memory usage is high"
  
  criteria {
    metric_namespace = "Microsoft.ContainerService/managedClusters"
    metric_name      = "node_memory_working_set_percentage"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 85
  }
  
  window_size = "PT5M"
  frequency   = "PT1M"
  
  action {
    action_group_id = azurerm_monitor_action_group.critical.id
  }
  
  tags = local.common_tags
  
  depends_on = [
    module.compute
  ]
}