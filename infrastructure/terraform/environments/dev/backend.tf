terraform {
  backend "azurerm" {
    resource_group_name  = "vectrabank-tfstate-dev-rg"
    storage_account_name = "vectrabanktfstatedev"
    container_name       = "tfstate"
    key                  = "vectrabank-dev.terraform.tfstate"
  }
}