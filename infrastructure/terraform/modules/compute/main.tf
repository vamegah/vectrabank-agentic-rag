# Create Compute Resource Group
resource "azurerm_resource_group" "compute_rg" {
  name     = "${var.naming_prefix}-${var.environment}-compute-rg"
  location = var.location
  tags     = var.common_tags
}

# Create Azure Container Registry
resource "azurerm_container_registry" "acr" {
  name                = var.acr_name
  location            = azurerm_resource_group.compute_rg.location
  resource_group_name = azurerm_resource_group.compute_rg.name
  sku                 = "Premium"
  admin_enabled       = false
  
  # Enable network rules if private endpoints are enabled
  network_rule_set {
    default_action = var.enable_private_endpoints ? "Deny" : "Allow"
    
    dynamic "ip_rule" {
      for_each = var.allowed_acr_ips
      content {
        action   = "Allow"
        ip_range = ip_rule.value
      }
    }
  }
  
  georeplications {
    location                = var.geo_replication_location
    zone_redundancy_enabled = true
    tags                    = var.common_tags
  }
  
  tags = var.common_tags
}

# Create AKS Cluster
resource "azurerm_kubernetes_cluster" "aks" {
  name                = var.aks_cluster_name
  location            = azurerm_resource_group.compute_rg.location
  resource_group_name = azurerm_resource_group.compute_rg.name
  dns_prefix          = "${var.naming_prefix}-${var.environment}-aks"
  kubernetes_version  = var.kubernetes_version
  
  sku_tier = var.aks_sku_tier
  
  default_node_pool {
    name                 = "system"
    node_count           = var.aks_system_node_count
    vm_size              = var.aks_system_vm_size
    vnet_subnet_id       = var.aks_subnet_id
    enable_auto_scaling  = var.aks_enable_auto_scaling
    min_count           = var.aks_system_min_count
    max_count           = var.aks_system_max_count
    zones               = [1, 2, 3]
    
    # Linux configuration
    linux_os_config {
      sysctl_config {
        vm_max_map_count = 262144
      }
    }
    
    node_labels = {
      "pool" = "system"
    }
    
    tags = var.common_tags
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  network_profile {
    network_plugin    = "azure"
    network_policy    = "azure"
    service_cidr      = "10.0.64.0/20"
    dns_service_ip    = "10.0.64.10"
    docker_bridge_cidr = "172.17.0.1/16"
    load_balancer_sku = "standard"
  }
  
  # Enable AKS features
  azure_active_directory_role_based_access_control {
    managed                = true
    azure_rbac_enabled     = true
    admin_group_object_ids = var.aks_admin_group_ids
  }
  
  auto_scaler_profile {
    balance_similar_node_groups      = true
    max_graceful_termination_sec     = 600
    scale_down_delay_after_add       = "10m"
    scale_down_unneeded_time         = "10m"
    scale_down_unready_time          = "20m"
    scale_down_utilization_threshold = 0.5
  }
  
  oms_agent {
    log_analytics_workspace_id = var.log_analytics_workspace_id
  }
  
  microsoft_defender {
    log_analytics_workspace_id = var.log_analytics_workspace_id
  }
  
  tags = var.common_tags
}

# Create User Node Pool for Applications
resource "azurerm_kubernetes_cluster_node_pool" "user" {
  name                  = "user"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.aks.id
  vm_size               = var.aks_user_vm_size
  node_count            = var.aks_user_node_count
  enable_auto_scaling   = true
  min_count            = var.aks_user_min_count
  max_count            = var.aks_user_max_count
  vnet_subnet_id       = var.aks_subnet_id
  zones               = [1, 2, 3]
  
  node_labels = {
    "pool" = "user"
  }
  
  node_taints = [
    "pool=user:NoSchedule"
  ]
  
  linux_os_config {
    sysctl_config {
      net_ipv4_ip_local_port_range = "1024 65000"
      net_core_somaxconn           = 16384
    }
  }
  
  tags = var.common_tags
}

# Create GPU Node Pool for AI workloads (optional)
resource "azurerm_kubernetes_cluster_node_pool" "gpu" {
  count = var.enable_gpu_node_pool ? 1 : 0
  
  name                  = "gpu"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.aks.id
  vm_size               = var.aks_gpu_vm_size
  node_count            = var.aks_gpu_node_count
  enable_auto_scaling   = true
  min_count            = var.aks_gpu_min_count
  max_count            = var.aks_gpu_max_count
  vnet_subnet_id       = var.aks_subnet_id
  zones               = [1, 2, 3]
  
  node_labels = {
    "pool"       = "gpu"
    "accelerator" = "nvidia"
  }
  
  node_taints = [
    "pool=gpu:NoSchedule",
    "nvidia.com/gpu=true:NoSchedule"
  ]
  
  tags = var.common_tags
}

# Grant AKS access to ACR
resource "azurerm_role_assignment" "aks_acr" {
  principal_id                     = azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
  role_definition_name             = "AcrPull"
  scope                           = azurerm_container_registry.acr.id
  skip_service_principal_aad_check = true
}

# Grant AKS Managed Identity access to network resources
resource "azurerm_role_assignment" "aks_network" {
  principal_id                     = azurerm_kubernetes_cluster.aks.identity[0].principal_id
  role_definition_name             = "Network Contributor"
  scope                           = var.network_resource_group_id
  skip_service_principal_aad_check = true
}

# Create Storage Classes for AKS
resource "kubectl_manifest" "storage_classes" {
  for_each = {
    "managed-premium" = {
      apiVersion = "storage.k8s.io/v1"
      kind       = "StorageClass"
      metadata = {
        name = "managed-premium"
      }
      provisioner = "kubernetes.io/azure-disk"
      parameters = {
        storageaccounttype = "Premium_LRS"
        kind               = "Managed"
      }
      reclaimPolicy     = "Delete"
      volumeBindingMode = "Immediate"
    }
    "azurefile-premium" = {
      apiVersion = "storage.k8s.io/v1"
      kind       = "StorageClass"
      metadata = {
        name = "azurefile-premium"
      }
      provisioner = "kubernetes.io/azure-file"
      parameters = {
        skuName = "Premium_LRS"
      }
      reclaimPolicy     = "Delete"
      volumeBindingMode = "Immediate"
    }
  }
  
  yaml_body = yamlencode(each.value)
  
  depends_on = [
    azurerm_kubernetes_cluster.aks
  ]
}

# Create Kubernetes Namespaces
resource "kubectl_manifest" "namespaces" {
  for_each = toset([
    "vectrabank-system",
    "vectrabank-agents",
    "vectrabank-api",
    "vectrabank-database",
    "vectrabank-monitoring",
    "vectrabank-ingress"
  ])
  
  yaml_body = yamlencode({
    apiVersion = "v1"
    kind       = "Namespace"
    metadata = {
      name = each.key
      labels = {
        "istio-injection" = "enabled"
      }
    }
  })
  
  depends_on = [
    azurerm_kubernetes_cluster.aks
  ]
}

# Create Azure API Management (if enabled)
resource "azurerm_api_management" "apim" {
  count = var.enable_apim ? 1 : 0
  
  name                = var.apim_name
  location            = azurerm_resource_group.compute_rg.location
  resource_group_name = azurerm_resource_group.compute_rg.name
  publisher_name      = "VectraBank"
  publisher_email     = var.apim_publisher_email
  
  sku_name = "Consumption_0"
  
  virtual_network_type = "Internal"
  virtual_network_configuration {
    subnet_id = var.apim_subnet_id
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  protocols {
    enable_http2 = true
  }
  
  security {
    enable_backend_ssl30  = false
    enable_backend_tls10  = false
    enable_backend_tls11  = false
    enable_frontend_ssl30 = false
    enable_frontend_tls10 = false
    enable_frontend_tls11 = false
    enable_triple_des_ciphers = false
  }
  
  tags = var.common_tags
  
  depends_on = [
    azurerm_container_registry.acr
  ]
}

# Create Private Endpoint for ACR
resource "azurerm_private_endpoint" "acr" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "${var.acr_name}-pe"
  location            = azurerm_resource_group.compute_rg.location
  resource_group_name = azurerm_resource_group.compute_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${var.acr_name}-psc"
    private_connection_resource_id = azurerm_container_registry.acr.id
    is_manual_connection           = false
    subresource_names              = ["registry"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [var.private_dns_zone_ids["blob"]]
  }
  
  tags = var.common_tags
}

# Create Private Endpoint for APIM (if enabled)
resource "azurerm_private_endpoint" "apim" {
  count = var.enable_apim && var.enable_private_endpoints ? 1 : 0
  
  name                = "${var.apim_name}-pe"
  location            = azurerm_resource_group.compute_rg.location
  resource_group_name = azurerm_resource_group.compute_rg.name
  subnet_id           = var.private_endpoints_subnet_id
  
  private_service_connection {
    name                           = "${var.apim_name}-psc"
    private_connection_resource_id = azurerm_api_management.apim[0].id
    is_manual_connection           = false
    subresource_names              = ["gateway"]
  }
  
  private_dns_zone_group {
    name                 = "privatednszonegroup"
    private_dns_zone_ids = [
      var.private_dns_zone_ids["apim-gateway"],
      var.private_dns_zone_ids["apim-portal"]
    ]
  }
  
  tags = var.common_tags
}