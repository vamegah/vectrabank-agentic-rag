# Create Resource Group
resource "azurerm_resource_group" "network_rg" {
  name     = "${var.naming_prefix}-${var.environment}-network-rg"
  location = var.location
  tags     = var.common_tags
}

# Create Virtual Network
resource "azurerm_virtual_network" "main" {
  name                = var.virtual_network_name
  location            = azurerm_resource_group.network_rg.location
  resource_group_name = azurerm_resource_group.network_rg.name
  address_space       = var.vnet_address_space
  tags                = var.common_tags
}

# Create AKS Subnet
resource "azurerm_subnet" "aks" {
  name                 = "aks-subnet"
  resource_group_name  = azurerm_resource_group.network_rg.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.aks_subnet_cidr]
  
  # Enable service endpoints for AKS
  service_endpoints = [
    "Microsoft.Storage",
    "Microsoft.KeyVault",
    "Microsoft.ContainerRegistry"
  ]
  
  # Delegate subnet to AKS
  delegation {
    name = "aks-delegation"
    
    service_delegation {
      name    = "Microsoft.ContainerService/managedClusters"
      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action"
      ]
    }
  }
}

# Create Application Gateway Subnet
resource "azurerm_subnet" "appgw" {
  name                 = "appgw-subnet"
  resource_group_name  = azurerm_resource_group.network_rg.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.appgw_subnet_cidr]
}

# Create Private Endpoints Subnet
resource "azurerm_subnet" "private_endpoints" {
  name                 = "private-endpoints-subnet"
  resource_group_name  = azurerm_resource_group.network_rg.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = [var.private_endpoint_subnet_cidr]
  
  # Enable service endpoints for private endpoints
  service_endpoints = [
    "Microsoft.Storage",
    "Microsoft.KeyVault",
    "Microsoft.ServiceBus",
    "Microsoft.EventHub",
    "Microsoft.AzureCosmosDB",
    "Microsoft.CognitiveServices",
    "Microsoft.Search"
  ]
  
  # Disable network policies for private endpoints
  enforce_private_link_endpoint_network_policies = false
}

# Create Network Security Group for AKS
resource "azurerm_network_security_group" "aks" {
  name                = "${var.naming_prefix}-${var.environment}-aks-nsg"
  location            = azurerm_resource_group.network_rg.location
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

# NSG Rules for AKS
resource "azurerm_network_security_rule" "aks_inbound" {
  for_each = var.enable_network_policies ? {
    "allow-internal" = {
      priority                   = 100
      direction                  = "Inbound"
      access                     = "Allow"
      protocol                   = "*"
      source_port_range          = "*"
      destination_port_range     = "*"
      source_address_prefix      = var.vnet_address_space[0]
      destination_address_prefix = "*"
    }
    "allow-kubeapi" = {
      priority                   = 110
      direction                  = "Inbound"
      access                     = "Allow"
      protocol                   = "Tcp"
      source_port_range          = "*"
      destination_port_range     = "443"
      source_address_prefix      = "Internet"
      destination_address_prefix = "*"
      description                = "Allow Kubernetes API from Internet"
    }
    "deny-all-inbound" = {
      priority                   = 4000
      direction                  = "Inbound"
      access                     = "Deny"
      protocol                   = "*"
      source_port_range          = "*"
      destination_port_range     = "*"
      source_address_prefix      = "*"
      destination_address_prefix = "*"
      description                = "Deny all other inbound traffic"
    }
  } : {}
  
  name                         = each.key
  priority                     = each.value.priority
  direction                    = each.value.direction
  access                       = each.value.access
  protocol                     = each.value.protocol
  source_port_range            = each.value.source_port_range
  destination_port_range       = each.value.destination_port_range
  source_address_prefix        = each.value.source_address_prefix
  destination_address_prefix   = each.value.destination_address_prefix
  description                  = lookup(each.value, "description", null)
  
  resource_group_name         = azurerm_network_security_group.aks.resource_group_name
  network_security_group_name = azurerm_network_security_group.aks.name
}

resource "azurerm_network_security_rule" "aks_outbound" {
  for_each = var.enable_network_policies ? {
    "allow-outbound" = {
      priority                   = 100
      direction                  = "Outbound"
      access                     = "Allow"
      protocol                   = "*"
      source_port_range          = "*"
      destination_port_range     = "*"
      source_address_prefix      = "*"
      destination_address_prefix = "*"
      description                = "Allow all outbound traffic"
    }
  } : {}
  
  name                         = each.key
  priority                     = each.value.priority
  direction                    = each.value.direction
  access                       = each.value.access
  protocol                     = each.value.protocol
  source_port_range            = each.value.source_port_range
  destination_port_range       = each.value.destination_port_range
  source_address_prefix        = each.value.source_address_prefix
  destination_address_prefix   = each.value.destination_address_prefix
  description                  = lookup(each.value, "description", null)
  
  resource_group_name         = azurerm_network_security_group.aks.resource_group_name
  network_security_group_name = azurerm_network_security_group.aks.name
}

# Associate NSG with AKS Subnet
resource "azurerm_subnet_network_security_group_association" "aks" {
  subnet_id                 = azurerm_subnet.aks.id
  network_security_group_id = azurerm_network_security_group.aks.id
}

# Create Network Watcher
resource "azurerm_network_watcher" "main" {
  name                = "${var.naming_prefix}-${var.environment}-nw"
  location            = azurerm_resource_group.network_rg.location
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

# Create Private DNS Zones for Private Endpoints
resource "azurerm_private_dns_zone" "blob" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.blob.core.windows.net"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "file" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.file.core.windows.net"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "vault" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.vaultcore.azure.net"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "servicebus" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.servicebus.windows.net"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "cosmos" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.documents.azure.com"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "openai" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.openai.azure.com"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "cognitive" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.cognitiveservices.azure.com"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "search" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.search.windows.net"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

resource "azurerm_private_dns_zone" "redis" {
  count = var.enable_private_endpoints ? 1 : 0
  
  name                = "privatelink.redis.cache.windows.net"
  resource_group_name = azurerm_resource_group.network_rg.name
  tags                = var.common_tags
}

# Link Private DNS Zones to Virtual Network
resource "azurerm_private_dns_zone_virtual_network_link" "blob" {
  for_each = var.enable_private_endpoints ? {
    "blob" = azurerm_private_dns_zone.blob[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-blob-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "vault" {
  for_each = var.enable_private_endpoints ? {
    "vault" = azurerm_private_dns_zone.vault[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-vault-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "servicebus" {
  for_each = var.enable_private_endpoints ? {
    "servicebus" = azurerm_private_dns_zone.servicebus[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-servicebus-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "cosmos" {
  for_each = var.enable_private_endpoints ? {
    "cosmos" = azurerm_private_dns_zone.cosmos[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-cosmos-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "openai" {
  for_each = var.enable_private_endpoints ? {
    "openai" = azurerm_private_dns_zone.openai[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-openai-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "cognitive" {
  for_each = var.enable_private_endpoints ? {
    "cognitive" = azurerm_private_dns_zone.cognitive[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-cognitive-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "search" {
  for_each = var.enable_private_endpoints ? {
    "search" = azurerm_private_dns_zone.search[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-search-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "redis" {
  for_each = var.enable_private_endpoints ? {
    "redis" = azurerm_private_dns_zone.redis[0]
  } : {}
  
  name                  = "${var.naming_prefix}-${var.environment}-redis-link"
  resource_group_name   = each.value.resource_group_name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
  registration_enabled  = false
  tags                  = var.common_tags
}