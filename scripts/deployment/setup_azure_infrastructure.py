#!/usr/bin/env python3
"""
Azure Infrastructure Setup Script
Deploys all required Azure resources for VectraBank
"""
import os
import json
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Optional
from azure.identity import DefaultAzureCredential
from azure.mgmt.resource import ResourceManagementClient
from azure.mgmt.ai import AzureAIManagementClient
from azure.mgmt.cosmosdb import CosmosDBManagementClient
from azure.mgmt.storage import StorageManagementClient
import yaml

class AzureInfrastructureDeployer:
    """Manages Azure resource deployment for VectraBank"""
    
    def __init__(self, config_path: str = "../config/environments/production.yaml"):
        self.credential = DefaultAzureCredential()
        self.config = self.load_config(config_path)
        self.resource_group = self.config['azure']['resource_group']
        self.location = self.config['azure']['location']
        
    def load_config(self, config_path: str) -> Dict:
        """Load deployment configuration"""
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def deploy_resource_group(self):
        """Create or update resource group"""
        print(f"Creating resource group: {self.resource_group}")
        
        resource_client = ResourceManagementClient(
            credential=self.credential,
            subscription_id=self.config['azure']['subscription_id']
        )
        
        # Check if resource group exists
        try:
            rg = resource_client.resource_groups.get(self.resource_group)
            print(f"Resource group {self.resource_group} already exists")
        except:
            # Create resource group
            rg_params = {'location': self.location}
            rg = resource_client.resource_groups.create_or_update(
                self.resource_group,
                rg_params
            )
            print(f"Created resource group: {rg.name}")
        
        return rg
    
    def deploy_ai_services(self):
        """Deploy Azure AI services"""
        print("Deploying Azure AI services...")
        
        ai_client = AzureAIManagementClient(
            credential=self.credential,
            subscription_id=self.config['azure']['subscription_id']
        )
        
        # Deploy OpenAI service
        openai_params = {
            'location': self.location,
            'sku': {'name': self.config['azure']['openai']['sku']},
            'properties': {
                'custom_sub_domain_name': f"{self.resource_group}-openai"
            }
        }
        
        openai = ai_client.open_ai.create_or_update(
            resource_group_name=self.resource_group,
            workspace_name=self.config['azure']['openai']['workspace_name'],
            parameters=openai_params
        )
        print(f"Deployed OpenAI: {openai.name}")
        
        # Deploy AI Search
        search_params = {
            'location': self.location,
            'sku': {'name': self.config['azure']['ai_search']['sku']},
            'replica_count': 3,
            'partition_count': 1
        }
        
        # Similar deployment for other AI services...
        return {
            'openai': openai,
            'ai_search': None  # Add AI Search deployment
        }
    
    def deploy_cosmos_db(self):
        """Deploy Cosmos DB for state management"""
        print("Deploying Cosmos DB...")
        
        cosmos_client = CosmosDBManagementClient(
            credential=self.credential,
            subscription_id=self.config['azure']['subscription_id']
        )
        
        db_params = {
            'location': self.location,
            'database_account_offer_type': 'Standard',
            'locations': [{
                'location_name': self.location,
                'failover_priority': 0
            }],
            'capabilities': [{
                'name': 'EnableServerless'
            }]
        }
        
        cosmos_account = cosmos_client.database_accounts.begin_create_or_update(
            self.resource_group,
            self.config['azure']['cosmosdb']['account_name'],
            db_params
        ).result()
        
        print(f"Deployed Cosmos DB: {cosmos_account.name}")
        return cosmos_account
    
    def deploy_storage(self):
        """Deploy Azure Storage for documents"""
        print("Deploying Azure Storage...")
        
        storage_client = StorageManagementClient(
            credential=self.credential,
            subscription_id=self.config['azure']['subscription_id']
        )
        
        storage_params = {
            'location': self.location,
            'sku': {'name': 'Standard_LRS'},
            'kind': 'StorageV2',
            'properties': {
                'access_tier': 'Hot'
            }
        }
        
        storage_account = storage_client.storage_accounts.begin_create(
            self.resource_group,
            self.config['azure']['storage']['account_name'],
            storage_params
        ).result()
        
        print(f"Deployed Storage Account: {storage_account.name}")
        return storage_account
    
    def deploy_all(self):
        """Deploy all infrastructure components"""
        print("Starting infrastructure deployment...")
        
        try:
            # 1. Resource Group
            self.deploy_resource_group()
            
            # 2. AI Services
            ai_services = self.deploy_ai_services()
            
            # 3. Cosmos DB
            cosmos_db = self.deploy_cosmos_db()
            
            # 4. Storage
            storage = self.deploy_storage()
            
            # 5. Service Bus
            # 6. Key Vault
            # 7. App Service/Container Registry
            
            print("\n✅ Infrastructure deployment completed!")
            
            # Generate output with connection strings
            self.generate_outputs(ai_services, cosmos_db, storage)
            
        except Exception as e:
            print(f"❌ Deployment failed: {e}")
            raise
    
    def generate_outputs(self, ai_services, cosmos_db, storage):
        """Generate deployment outputs and save to file"""
        outputs = {
            'resource_group': self.resource_group,
            'location': self.location,
            'services': {
                'openai': {
                    'endpoint': f"https://{self.resource_group}-openai.openai.azure.com/",
                    'deployment_name': self.config['azure']['openai']['deployment_name']
                },
                'cosmos_db': {
                    'endpoint': cosmos_db.document_endpoint,
                    'database_name': 'vectrabank_states'
                },
                'storage': {
                    'account_name': storage.name,
                    'connection_string': f"DefaultEndpointsProtocol=https;AccountName={storage.name};..."
                }
            }
        }
        
        # Save to file
        output_path = Path("deployment_outputs.json")
        with open(output_path, 'w') as f:
            json.dump(outputs, f, indent=2)
        
        print(f"Deployment outputs saved to: {output_path}")
        
        # Also update environment variables template
        self.update_env_template(outputs)

def main():
    parser = argparse.ArgumentParser(description='Deploy Azure infrastructure for VectraBank')
    parser.add_argument('--config', type=str, default='../config/environments/production.yaml',
                       help='Path to configuration file')
    parser.add_argument('--dry-run', action='store_true',
                       help='Show what would be deployed without actually deploying')
    
    args = parser.parse_args()
    
    if args.dry_run:
        print("Dry run mode - showing deployment plan...")
        # Load and display config
        with open(args.config, 'r') as f:
            config = yaml.safe_load(f)
        print(f"Would deploy to: {config['azure']['resource_group']}")
        print("Services to deploy:")
        print("- OpenAI")
        print("- Azure AI Search")
        print("- Cosmos DB")
        print("- Azure Storage")
        print("- Azure Service Bus")
        return
    
    deployer = AzureInfrastructureDeployer(args.config)
    deployer.deploy_all()

if __name__ == "__main__":
    main()