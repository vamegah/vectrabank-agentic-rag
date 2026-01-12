output "virtual_network_name" {
  description = "Name of the virtual network"
  value       = azurerm_virtual_network.main.name
}

output "virtual_network_id" {
  description = "ID of the virtual network"
  value       = azurerm_virtual_network.main.id
}

output "aks_subnet_id" {
  description = "ID of the AKS subnet"
  value       = azurerm_subnet.aks.id
}

output "aks_subnet_name" {
  description = "Name of the AKS subnet"
  value       = azurerm_subnet.aks.name
}

output "appgw_subnet_id" {
  description = "ID of the Application Gateway subnet"
  value       = azurerm_subnet.appgw.id
}

output "private_endpoints_subnet_id" {
  description = "ID of the private endpoints subnet"
  value       = azurerm_subnet.private_endpoints.id
}

output "network_resource_group_name" {
  description = "Name of the network resource group"
  value       = azurerm_resource_group.network_rg.name
}

output "network_resource_group_id" {
  description = "ID of the network resource group"
  value       = azurerm_resource_group.network_rg.id
}

output "network_security_group_id" {
  description = "ID of the AKS network security group"
  value       = azurerm_network_security_group.aks.id
}

output "private_dns_zones" {
  description = "Map of private DNS zones created"
  value = var.enable_private_endpoints ? {
    blob       = azurerm_private_dns_zone.blob[0].name
    vault      = azurerm_private_dns_zone.vault[0].name
    servicebus = azurerm_private_dns_zone.servicebus[0].name
    cosmos     = azurerm_private_dns_zone.cosmos[0].name
    openai     = azurerm_private_dns_zone.openai[0].name
    cognitive  = azurerm_private_dns_zone.cognitive[0].name
    search     = azurerm_private_dns_zone.search[0].name
    redis      = azurerm_private_dns_zone.redis[0].name
  } : {}
}