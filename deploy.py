#!/usr/bin/env python
"""Deployment script for VectraBank to Azure"""
import os
import sys
import subprocess
import json
from pathlib import Path


class AzureDeployer:
    """Deploy VectraBank to Azure"""
    
    def __init__(self, environment="production"):
        self.environment = environment
        self.resource_group = f"vectrabank-{environment}-rg"
        self.location = "eastus"
        
    def deploy(self):
        """Execute deployment"""
        print(f"🚀 Deploying VectraBank to Azure ({self.environment})")
        
        steps = [
            ("Checking Azure CLI", self.check_azure_cli),
            ("Creating Resource Group", self.create_resource_group),
            ("Deploying Azure OpenAI", self.deploy_openai),
            ("Deploying Azure AI Search", self.deploy_search),
            ("Deploying Cosmos DB", self.deploy_cosmos),
            ("Deploying Redis Cache", self.deploy_redis),
            ("Deploying App Service", self.deploy_app_service),
            ("Configuring App Settings", self.configure_app_settings),
        ]
        
        for step_name, step_func in steps:
            print(f"\n📦 {step_name}...")
            try:
                step_func()
                print(f"✅ {step_name} completed")
            except Exception as e:
                print(f"❌ {step_name} failed: {e}")
                return False
        
        print("\n🎉 Deployment completed successfully!")
        return True
    
    def check_azure_cli(self):
        """Check Azure CLI is installed"""
        result = subprocess.run(["az", "--version"], capture_output=True)
        if result.returncode != 0:
            raise Exception("Azure CLI not installed")
    
    def create_resource_group(self):
        """Create resource group"""
        subprocess.run([
            "az", "group", "create",
            "--name", self.resource_group,
            "--location", self.location
        ], check=True)
    
    def deploy_openai(self):
        """Deploy Azure OpenAI"""
        account_name = f"vectrabank-openai-{self.environment}"
        subprocess.run([
            "az", "cognitiveservices", "account", "create",
            "--name", account_name,
            "--resource-group", self.resource_group,
            "--kind", "OpenAI",
            "--sku", "S0",
            "--location", self.location
        ], check=True)
    
    def deploy_search(self):
        """Deploy Azure AI Search"""
        search_name = f"vectrabank-search-{self.environment}"
        subprocess.run([
            "az", "search", "service", "create",
            "--name", search_name,
            "--resource-group", self.resource_group,
            "--sku", "standard",
            "--location", self.location
        ], check=True)
    
    def deploy_cosmos(self):
        """Deploy Cosmos DB"""
        cosmos_name = f"vectrabank-cosmos-{self.environment}"
        subprocess.run([
            "az", "cosmosdb", "create",
            "--name", cosmos_name,
            "--resource-group", self.resource_group,
            "--locations", f"regionName={self.location}",
            "--kind", "GlobalDocumentDB"
        ], check=True)
    
    def deploy_redis(self):
        """Deploy Redis Cache"""
        redis_name = f"vectrabank-redis-{self.environment}"
        subprocess.run([
            "az", "redis", "create",
            "--name", redis_name,
            "--resource-group", self.resource_group,
            "--location", self.location,
            "--sku", "Standard",
            "--vm-size", "C1"
        ], check=True)
    
    def deploy_app_service(self):
        """Deploy App Service"""
        app_name = f"vectrabank-api-{self.environment}"
        plan_name = f"vectrabank-plan-{self.environment}"
        
        # Create App Service Plan
        subprocess.run([
            "az", "appservice", "plan", "create",
            "--name", plan_name,
            "--resource-group", self.resource_group,
            "--sku", "P1V2",
            "--is-linux"
        ], check=True)
        
        # Create Web App
        subprocess.run([
            "az", "webapp", "create",
            "--name", app_name,
            "--resource-group", self.resource_group,
            "--plan", plan_name,
            "--runtime", "PYTHON:3.11"
        ], check=True)
    
    def configure_app_settings(self):
        """Configure app settings"""
        app_name = f"vectrabank-api-{self.environment}"
        
        settings = {
            "APP_ENVIRONMENT": self.environment,
            "PYTHON_VERSION": "3.11",
            "SCM_DO_BUILD_DURING_DEPLOYMENT": "true"
        }
        
        settings_str = " ".join([f"{k}={v}" for k, v in settings.items()])
        
        subprocess.run([
            "az", "webapp", "config", "appsettings", "set",
            "--name", app_name,
            "--resource-group", self.resource_group,
            "--settings", settings_str
        ], check=True)


def main():
    """Main deployment function"""
    environment = sys.argv[1] if len(sys.argv) > 1 else "production"
    
    deployer = AzureDeployer(environment)
    success = deployer.deploy()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
