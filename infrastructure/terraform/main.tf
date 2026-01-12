terraform {
  required_version = ">= 1.5.0"
  
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.85.0"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.47.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6.0"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.2.2"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.4.1"
    }
  }
  
  backend "azurerm" {
    # Backend config will be provided by environment-specific files
    # This enables remote state storage in Azure
  }
}

provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
    key_vault {
      purge_soft_delete_on_destroy = true
    }
    cognitive_services {
      purge_soft_delete_on_destroy = true
    }
  }
}

provider "azuread" {
  # Azure AD provider configuration
}

# Get current Azure client configuration
data "azurerm_client_config" "current" {}

# Create a random suffix for resource names to ensure uniqueness
resource "random_string" "suffix" {
  length  = 6
  special = false
  upper   = false
}

# Local variables for naming conventions
locals {
  resource_suffix = random_string.suffix.result
  
  naming_prefix = var.naming_prefix != "" ? var.naming_prefix : "vectrabank"
  
  # Standard tags for all resources
  common_tags = {
    Environment     = var.environment
    Application     = "VectraBank-Agentic-RAG"
    ManagedBy       = "Terraform"
    CostCenter      = var.cost_center
    Project         = "VectraBank"
    Compliance      = "PCI-DSS,GDPR"
    DataSensitivity = "High"
  }
  
  # Generate unique resource names
  resource_names = {
    resource_group = "${local.naming_prefix}-${var.environment}-rg"
    vnet           = "${local.naming_prefix}-${var.environment}-vnet"
    aks            = "${local.naming_prefix}-${var.environment}-aks"
    acr            = "${replace(local.naming_prefix, "-", "")}${var.environment}acr${local.resource_suffix}"
    cosmosdb       = "${local.naming_prefix}-${var.environment}-cosmos"
    redis          = "${local.naming_prefix}-${var.environment}-redis"
    servicebus     = "${local.naming_prefix}-${var.environment}-sb"
    eventhub       = "${local.naming_prefix}-${var.environment}-eh"
    keyvault       = "${local.naming_prefix}-${var.environment}-kv"
    storage        = "${replace(local.naming_prefix, "-", "")}${var.environment}st${local.resource_suffix}"
    search         = "${local.naming_prefix}-${var.environment}-search"
    loganalytics   = "${local.naming_prefix}-${var.environment}-la"
    appinsights    = "${local.naming_prefix}-${var.environment}-ai"
    functions      = "${local.naming_prefix}-${var.environment}-func"
    apim           = "${local.naming_prefix}-${var.environment}-apim"
  }
}