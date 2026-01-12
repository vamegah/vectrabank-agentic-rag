output "aks_cluster_name" {
  description = "Name of the AKS cluster"
  value       = azurerm_kubernetes_cluster.aks.name
}

output "aks_cluster_id" {
  description = "ID of the AKS cluster"
  value       = azurerm_kubernetes_cluster.aks.id
}

output "aks_host" {
  description = "AKS cluster host"
  value       = azurerm_kubernetes_cluster.aks.fqdn
  sensitive   = true
}

output "kube_config_raw" {
  description = "Raw Kubernetes configuration"
  value       = azurerm_kubernetes_cluster.aks.kube_config_raw
  sensitive   = true
}

output "aks_kubelet_identity" {
  description = "AKS kubelet identity"
  value       = azurerm_kubernetes_cluster.aks.kubelet_identity[0]
}

output "acr_name" {
  description = "Name of the Azure Container Registry"
  value       = azurerm_container_registry.acr.name
}

output "acr_login_server" {
  description = "Login server URL for ACR"
  value       = azurerm_container_registry.acr.login_server
}

output "acr_id" {
  description = "ID of the Azure Container Registry"
  value       = azurerm_container_registry.acr.id
}

output "compute_resource_group_name" {
  description = "Name of the compute resource group"
  value       = azurerm_resource_group.compute_rg.name
}

output "compute_resource_group_id" {
  description = "ID of the compute resource group"
  value       = azurerm_resource_group.compute_rg.id
}

output "apim_name" {
  description = "Name of the API Management service"
  value       = var.enable_apim ? azurerm_api_management.apim[0].name : null
}

output "apim_gateway_url" {
  description = "Gateway URL for API Management"
  value       = var.enable_apim ? azurerm_api_management.apim[0].gateway_url : null
}

output "apim_management_url" {
  description = "Management URL for API Management"
  value       = var.enable_apim ? azurerm_api_management.apim[0].management_api_url : null
}

output "apim_portal_url" {
  description = "Portal URL for API Management"
  value       = var.enable_apim ? azurerm_api_management.apim[0].portal_url : null
}

output "apim_private_ip_address" {
  description = "Private IP address of APIM"
  value       = var.enable_apim && var.enable_private_endpoints ? azurerm_private_endpoint.apim[0].private_service_connection[0].private_ip_address : null
}

output "acr_private_ip_address" {
  description = "Private IP address of ACR"
  value       = var.enable_private_endpoints ? azurerm_private_endpoint.acr[0].private_service_connection[0].private_ip_address : null
}