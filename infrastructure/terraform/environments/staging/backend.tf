terraform {
  backend "azurerm" {
    resource_group_name  = "vectrabank-tfstate-staging-rg"
    storage_account_name = "vectrabanktftstaging"
    container_name       = "tfstate"
    key                  = "vectrabank-staging.terraform.tfstate"
  }
}