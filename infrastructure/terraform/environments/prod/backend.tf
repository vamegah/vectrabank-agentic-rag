terraform {
  backend "azurerm" {
    resource_group_name  = "vectrabank-tfstate-prod-rg"
    storage_account_name = "vectrabanktfstateprod"
    container_name       = "tfstate"
    key                  = "vectrabank-prod.terraform.tfstate"
  }
}