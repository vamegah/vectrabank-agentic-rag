
## Step 6: Deployment Guide (`docs/deployment/README.md`)

```markdown
# VectraBank Deployment Guide

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [Environment Setup](#environment-setup)
3. [Infrastructure Deployment](#infrastructure-deployment)
4. [Application Deployment](#application-deployment)
5. [Configuration Management](#configuration-management)
6. [Scaling and High Availability](#scaling-and-high-availability)
7. [Monitoring Setup](#monitoring-setup)
8. [Disaster Recovery](#disaster-recovery)
9. [Rollback Procedures](#rollback-procedures)

## Prerequisites

### 1.1 Required Accounts and Permissions
- **Azure Subscription** with Owner/Contributor permissions
- **Azure DevOps** organization (for CI/CD)
- **Docker Hub** or **Azure Container Registry** account
- **GitHub** repository access

### 1.2 Required Tools
```bash
# Install required tools
# Azure CLI
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash

# Terraform
wget -O- https://apt.releases.hashicorp.com/gpg | sudo gpg --dearmor -o /usr/share/keyrings/hashicorp-archive-keyring.gpg
echo "deb [signed-by=/usr/share/keyrings/hashicorp-archive-keyring.gpg] https://apt.releases.hashicorp.com $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/hashicorp.list
sudo apt update && sudo apt install terraform

# Kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl

# Helm
curl https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Python 3.11+
sudo apt update
sudo apt install python3.11 python3.11-venv python3.11-dev

1.3 Required Azure Services
Azure Kubernetes Service (AKS)

Azure Container Registry (ACR)

Azure Cosmos DB

Azure AI Search

Azure OpenAI Service

Azure Service Bus

Azure Key Vault

Azure Monitor

Azure Storage Accounts

Environment Setup
2.1 Environment Variables
Create environment configuration files:

bash
# Create environment directories
mkdir -p config/environments/{dev,staging,prod}

# Development environment
cat > config/environments/dev.yaml << EOF
environment: development
azure:
  subscription_id: ${AZURE_SUBSCRIPTION_ID}
  tenant_id: ${AZURE_TENANT_ID}
  location: eastus2
  
database:
  cosmos_db:
    endpoint: https://vectrabank-dev.documents.azure.com:443/
    database: vectrabank_dev
    containers:
      - name: conversations
        partition_key: /session_id
      - name: agent_states
        partition_key: /agent_id
  
ai_services:
  openai:
    endpoint: https://vectrabank-dev.openai.azure.com/
    deployments:
      gpt4: gpt-4-32k-dev
      embedding: text-embedding-ada-002-dev
  
monitoring:
  application_insights:
    connection_string: ${APP_INSIGHTS_CONNECTION_STRING}
  log_analytics:
    workspace_id: ${LOG_ANALYTICS_WORKSPACE_ID}
  
security:
  key_vault_name: vectrabank-dev-kv
  managed_identity:
    client_id: ${MANAGED_IDENTITY_CLIENT_ID}
EOF

# Create .env file for local development
cat > .env << EOF
# Azure Configuration
AZURE_SUBSCRIPTION_ID=your-subscription-id
AZURE_TENANT_ID=your-tenant-id
AZURE_CLIENT_ID=your-client-id
AZURE_CLIENT_SECRET=your-client-secret

# Database
COSMOS_DB_ENDPOINT=https://localhost:8081
COSMOS_DB_KEY=C2y6yDjf5/R+ob0N8A7Cgv30VRDJIWEHLM+4QDU5DE2nQ9nDuVTqobD4b8mGGyPMbIZnqyMsEcaGQy67XIw/Jw==

# AI Services
OPENAI_API_KEY=sk-your-key
OPENAI_ENDPOINT=https://api.openai.com/v1

# Application
DEBUG=true
LOG_LEVEL=DEBUG
EOF
2.2 Local Development Setup
2.2.1 Using Docker Compose
yaml
# docker-compose.yml for local development
version: '3.8'

services:
  api-gateway:
    build:
      context: ./src/api
      dockerfile: Dockerfile.dev
    ports:
      - "8000:8000"
    environment:
      - ENVIRONMENT=development
      - DEBUG=true
    volumes:
      - ./src:/app/src
      - ./config:/app/config
    depends_on:
      - redis
      - cosmosdb-emulator

  coordinator-agent:
    build:
      context: ./src/agents
      dockerfile: Dockerfile.dev
    environment:
      - AGENT_TYPE=coordinator
      - REDIS_HOST=redis
    volumes:
      - ./src:/app/src
    depends_on:
      - redis
      - service-bus-emulator

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    command: redis-server --appendonly yes

  cosmosdb-emulator:
    image: mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator
    ports:
      - "8081:8081"
      - "10251:10251"
      - "10252:10252"
      - "10253:10253"
      - "10254:10254"
    environment:
      - AZURE_COSMOS_EMULATOR_PARTITION_COUNT=10
      - AZURE_COSMOS_EMULATOR_ENABLE_DATA_PERSISTENCE=true

  service-bus-emulator:
    image: azure-service-bus-emulator:latest
    ports:
      - "5672:5672"
      - "5671:5671"
      - "15672:15672"

  azurite:
    image: mcr.microsoft.com/azure-storage/azurite
    ports:
      - "10000:10000"
      - "10001:10001"
      - "10002:10002"
    volumes:
      - azurite-data:/data

volumes:
  azurite-data:
2.2.2 Local Development Scripts
bash
# scripts/dev-setup.sh
#!/bin/bash

echo "Setting up VectraBank development environment..."

# Create Python virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -U pip setuptools wheel
pip install -r requirements/dev.txt

# Install pre-commit hooks
pre-commit install

# Start local services
docker-compose up -d

# Wait for services to be ready
echo "Waiting for services to start..."
sleep 30

# Run database migrations
python scripts/migrate_database.py --environment dev

# Seed development data
python scripts/seed_data.py --environment dev

echo "Development environment setup complete!"
echo "API Gateway: http://localhost:8000"
echo "API Docs: http://localhost:8000/docs"
Infrastructure Deployment
3.1 Terraform Configuration
3.1.1 Main Configuration
hcl
# infrastructure/terraform/main.tf
terraform {
  required_version = ">= 1.5.0"
  
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.0"
    }
  }
  
  backend "azurerm" {
    resource_group_name  = "vectrabank-tfstate"
    storage_account_name = "vectrabanktfstate"
    container_name       = "terraform-state"
    key                  = "vectrabank.terraform.tfstate"
  }
}

provider "azurerm" {
  features {}
  
  subscription_id = var.subscription_id
  tenant_id       = var.tenant_id
  
  skip_provider_registration = true
}

# Resource Group
resource "azurerm_resource_group" "main" {
  name     = "rg-vectrabank-${var.environment}"
  location = var.location
  
  tags = {
    Environment = var.environment
    Project     = "VectraBank"
    ManagedBy   = "Terraform"
  }
}

# Virtual Network
resource "azurerm_virtual_network" "main" {
  name                = "vnet-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  address_space       = ["10.0.0.0/16"]
  
  tags = azurerm_resource_group.main.tags
}

# Subnets
resource "azurerm_subnet" "aks" {
  name                 = "snet-aks-${var.environment}"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = ["10.0.0.0/22"]
}

resource "azurerm_subnet" "data" {
  name                 = "snet-data-${var.environment}"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = ["10.0.4.0/24"]
  
  enforce_private_link_endpoint_network_policies = true
}

# AKS Cluster
resource "azurerm_kubernetes_cluster" "main" {
  name                = "aks-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  dns_prefix          = "vectrabank-${var.environment}"
  
  kubernetes_version = "1.27"
  
  default_node_pool {
    name                = "default"
    node_count          = var.node_count
    vm_size             = var.node_vm_size
    vnet_subnet_id      = azurerm_subnet.aks.id
    enable_auto_scaling = true
    min_count           = 3
    max_count           = 10
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  network_profile {
    network_plugin = "azure"
    network_policy = "azure"
    service_cidr   = "10.0.128.0/17"
    dns_service_ip = "10.0.128.10"
  }
  
  tags = azurerm_resource_group.main.tags
}

# Azure Container Registry
resource "azurerm_container_registry" "main" {
  name                = "acrvectrabank${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "Premium"
  admin_enabled       = false
  
  georeplications {
    location = var.dr_location
    tags     = azurerm_resource_group.main.tags
  }
  
  tags = azurerm_resource_group.main.tags
}

# Grant AKS access to ACR
resource "azurerm_role_assignment" "aks_acr" {
  principal_id                     = azurerm_kubernetes_cluster.main.kubelet_identity[0].object_id
  role_definition_name             = "AcrPull"
  scope                            = azurerm_container_registry.main.id
  skip_service_principal_aad_check = true
}

# Cosmos DB
resource "azurerm_cosmosdb_account" "main" {
  name                = "cosmos-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  offer_type          = "Standard"
  kind                = "GlobalDocumentDB"
  
  consistency_policy {
    consistency_level       = "Session"
    max_interval_in_seconds = 5
    max_staleness_prefix    = 100
  }
  
  geo_location {
    location          = azurerm_resource_group.main.location
    failover_priority = 0
  }
  
  geo_location {
    location          = var.dr_location
    failover_priority = 1
  }
  
  capabilities {
    name = "EnableServerless"
  }
  
  backup {
    type                = "Continuous"
    retention_in_hours  = 720
  }
  
  tags = azurerm_resource_group.main.tags
}

# Create databases and containers
resource "azurerm_cosmosdb_sql_database" "main" {
  name                = "vectrabank"
  resource_group_name = azurerm_cosmosdb_account.main.resource_group_name
  account_name        = azurerm_cosmosdb_account.main.name
}

resource "azurerm_cosmosdb_sql_container" "conversations" {
  name                  = "conversations"
  resource_group_name   = azurerm_cosmosdb_account.main.resource_group_name
  account_name          = azurerm_cosmosdb_account.main.name
  database_name         = azurerm_cosmosdb_sql_database.main.name
  partition_key_path    = "/session_id"
  partition_key_version = 1
  
  indexing_policy {
    indexing_mode = "consistent"
    
    included_path {
      path = "/*"
    }
    
    excluded_path {
      path = "/_etag/?"
    }
  }
  
  unique_key {
    paths = ["/session_id", "/created_at"]
  }
}

# Azure AI Search
resource "azurerm_search_service" "main" {
  name                = "search-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "standard"
  
  replica_count = 3
  partition_count = 1
  
  tags = azurerm_resource_group.main.tags
}

# Azure OpenAI
resource "azurerm_cognitive_account" "openai" {
  name                = "openai-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = var.openai_location
  kind                = "OpenAI"
  sku_name            = "S0"
  
  custom_subdomain_name = "vectrabank-openai-${var.environment}"
  
  tags = azurerm_resource_group.main.tags
}

# Deployments for OpenAI
resource "azurerm_cognitive_deployment" "gpt4" {
  name                 = "gpt-4-32k"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  model {
    format  = "OpenAI"
    name    = "gpt-4-32k"
    version = "0613"
  }
  
  scale {
    type = "Standard"
  }
}

# Azure Service Bus
resource "azurerm_servicebus_namespace" "main" {
  name                = "sb-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "Premium"
  
  capacity = 1
  
  tags = azurerm_resource_group.main.tags
}

# Create queues for agent communication
resource "azurerm_servicebus_queue" "agent_requests" {
  name                = "agent-requests"
  namespace_id        = azurerm_servicebus_namespace.main.id
  
  max_size_in_megabytes = 1024
  lock_duration         = "PT5M"
  max_delivery_count    = 10
}

# Azure Key Vault
resource "azurerm_key_vault" "main" {
  name                = "kv-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku_name            = "standard"
  tenant_id           = var.tenant_id
  
  enable_rbac_authorization = true
  
  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    ip_rules       = var.allowed_ip_addresses
  }
  
  tags = azurerm_resource_group.main.tags
}

# Grant AKS access to Key Vault
resource "azurerm_role_assignment" "aks_keyvault" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = azurerm_kubernetes_cluster.main.kubelet_identity[0].object_id
}

# Azure Monitor
resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  
  tags = azurerm_resource_group.main.tags
}

resource "azurerm_application_insights" "main" {
  name                = "appi-vectrabank-${var.environment}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  application_type    = "web"
  workspace_id        = azurerm_log_analytics_workspace.main.id
  
  tags = azurerm_resource_group.main.tags
}
3.1.2 Variables Configuration
hcl
# infrastructure/terraform/variables.tf
variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment must be one of: dev, staging, prod"
  }
}

variable "location" {
  description = "Azure region for primary resources"
  type        = string
  default     = "eastus2"
}

variable "dr_location" {
  description = "Azure region for disaster recovery"
  type        = string
  default     = "westeurope"
}

variable "openai_location" {
  description = "Azure region for OpenAI service"
  type        = string
  default     = "eastus"
}

variable "subscription_id" {
  description = "Azure subscription ID"
  type        = string
}

variable "tenant_id" {
  description = "Azure tenant ID"
  type        = string
}

variable "node_count" {
  description = "Default node count for AKS"
  type        = number
  default     = 3
}

variable "node_vm_size" {
  description = "VM size for AKS nodes"
  type        = string
  default     = "Standard_D4s_v3"
}

variable "allowed_ip_addresses" {
  description = "IP addresses allowed to access Key Vault"
  type        = list(string)
  default     = []
}
3.2 Deployment Scripts
3.2.1 Infrastructure Deployment
bash
#!/bin/bash
# scripts/deploy-infrastructure.sh

set -e

ENVIRONMENT=${1:-dev}
REGION=${2:-eastus2}

echo "Deploying infrastructure for environment: $ENVIRONMENT in region: $REGION"

# Initialize Terraform
cd infrastructure/terraform

# Select workspace
terraform workspace select $ENVIRONMENT || terraform workspace new $ENVIRONMENT

# Initialize Terraform
terraform init \
  -backend-config="resource_group_name=vectrabank-tfstate" \
  -backend-config="storage_account_name=vectrabanktfstate${ENVIRONMENT}" \
  -backend-config="container_name=terraform-state" \
  -backend-config="key=$ENVIRONMENT.terraform.tfstate"

# Validate configuration
terraform validate

# Plan deployment
terraform plan \
  -var="environment=$ENVIRONMENT" \
  -var="location=$REGION" \
  -out=tfplan

# Apply changes
terraform apply tfplan

# Get outputs
terraform output -json > ../../config/infrastructure/$ENVIRONMENT.json

echo "Infrastructure deployment complete for $ENVIRONMENT"
Application Deployment
4.1 Docker Configuration
4.1.1 Production Dockerfile
dockerfile
# src/api/Dockerfile
FROM python:3.11-slim as builder

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip
RUN pip install --upgrade pip setuptools wheel

# Install Python dependencies
COPY requirements/prod.txt .
RUN pip install --no-cache-dir -r prod.txt

# Runtime stage
FROM python:3.11-slim

WORKDIR /app

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY src/api/ ./api/
COPY src/core/ ./core/
COPY src/agents/ ./agents/
COPY src/orchestration/ ./orchestration/
COPY src/retrieval/ ./retrieval/
COPY config/ ./config/

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV ENVIRONMENT=production

# Change ownership to non-root user
RUN chown -R appuser:appuser /app
USER appuser

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

# Run application
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
4.1.2 Agent Dockerfile
dockerfile
# src/agents/Dockerfile
FROM python:3.11-slim as builder

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip
RUN pip install --upgrade pip setuptools wheel

# Install Python dependencies
COPY requirements/agents.txt .
RUN pip install --no-cache-dir -r agents.txt

# Runtime stage
FROM python:3.11-slim

WORKDIR /app

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy agent code
COPY src/agents/ ./agents/
COPY src/core/ ./core/
COPY src/orchestration/ ./orchestration/
COPY config/ ./config/

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV AGENT_TYPE=${AGENT_TYPE}

# Change ownership to non-root user
RUN chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import sys; sys.exit(0 if AGENT_TYPE else 1)" || exit 1

# Run agent
CMD ["python", "-m", "agents.base.base_agent"]
4.2 Kubernetes Manifests
4.2.1 Namespace Configuration
yaml
# infrastructure/kubernetes/namespace.yaml
apiVersion: v1
kind: Namespace
metadata:
  name: vectrabank
  labels:
    name: vectrabank
    environment: production
4.2.2 ConfigMaps and Secrets
yaml
# infrastructure/kubernetes/configmaps/app-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: vectrabank-app-config
  namespace: vectrabank
data:
  ENVIRONMENT: "production"
  LOG_LEVEL: "INFO"
  MAX_WORKERS: "10"
  
  # Database
  COSMOS_DB_ENDPOINT: "https://cosmos-vectrabank-prod.documents.azure.com:443/"
  COSMOS_DB_DATABASE: "vectrabank"
  
  # AI Services
  AZURE_AI_SEARCH_ENDPOINT: "https://search-vectrabank-prod.search.windows.net"
  OPENAI_ENDPOINT: "https://vectrabank-openai-prod.openai.azure.com/"
  
  # Service Bus
  SERVICE_BUS_ENDPOINT: "sb-vectrabank-prod.servicebus.windows.net"
  
  # Monitoring
  OTEL_EXPORTER_OTLP_ENDPOINT: "http://otel-collector:4317"
  OTEL_SERVICE_NAME: "vectrabank-api"
yaml
# infrastructure/kubernetes/secrets/database-secrets.yaml
apiVersion: v1
kind: Secret
metadata:
  name: vectrabank-database-secrets
  namespace: vectrabank
type: Opaque
stringData:
  COSMOS_DB_KEY: "database-key-from-keyvault"
  REDIS_PASSWORD: "redis-password-from-keyvault"
4.2.3 API Gateway Deployment
yaml
# infrastructure/kubernetes/deployments/api-gateway.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-gateway
  namespace: vectrabank
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api-gateway
      component: api
  template:
    metadata:
      labels:
        app: api-gateway
        component: api
        version: v1.0.0
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "8000"
        prometheus.io/path: "/metrics"
    spec:
      serviceAccountName: vectrabank-sa
      containers:
      - name: api-gateway
        image: acrvectrabankprod.azurecr.io/vectrabank-api:1.0.0
        imagePullPolicy: Always
        ports:
        - containerPort: 8000
          name: http
        env:
        - name: ENVIRONMENT
          valueFrom:
            configMapKeyRef:
              name: vectrabank-app-config
              key: ENVIRONMENT
        - name: COSMOS_DB_ENDPOINT
          valueFrom:
            configMapKeyRef:
              name: vectrabank-app-config
              key: COSMOS_DB_ENDPOINT
        - name: COSMOS_DB_KEY
          valueFrom:
            secretKeyRef:
              name: vectrabank-database-secrets
              key: COSMOS_DB_KEY
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 30
          periodSeconds: 10
          timeoutSeconds: 3
          failureThreshold: 3
        readinessProbe:
          httpGet:
            path: /ready
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 5
          timeoutSeconds: 2
          successThreshold: 1
          failureThreshold: 3
        startupProbe:
          httpGet:
            path: /startup
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
          timeoutSeconds: 2
          failureThreshold: 30
        volumeMounts:
        - name: config-volume
          mountPath: /app/config
      volumes:
      - name: config-volume
        configMap:
          name: vectrabank-app-config
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
          - weight: 100
            podAffinityTerm:
              labelSelector:
                matchExpressions:
                - key: app
                  operator: In
                  values:
                  - api-gateway
              topologyKey: kubernetes.io/hostname
---
apiVersion: v1
kind: Service
metadata:
  name: api-gateway
  namespace: vectrabank
spec:
  selector:
    app: api-gateway
  ports:
  - port: 80
    targetPort: 8000
    name: http
  type: ClusterIP
4.2.4 Coordinator Agent Deployment
yaml
# infrastructure/kubernetes/deployments/coordinator-agent.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: coordinator-agent
  namespace: vectrabank
spec:
  replicas: 2
  selector:
    matchLabels:
      app: coordinator-agent
      component: agent
      agent-type: coordinator
  template:
    metadata:
      labels:
        app: coordinator-agent
        component: agent
        agent-type: coordinator
        version: v1.0.0
    spec:
      serviceAccountName: vectrabank-sa
      containers:
      - name: coordinator-agent
        image: acrvectrabankprod.azurecr.io/vectrabank-agent-coordinator:1.0.0
        imagePullPolicy: Always
        env:
        - name: AGENT_TYPE
          value: "coordinator"
        - name: AGENT_ID
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        - name: POD_IP
          valueFrom:
            fieldRef:
              fieldPath: status.podIP
        - name: SERVICE_BUS_ENDPOINT
          valueFrom:
            configMapKeyRef:
              name: vectrabank-app-config
              key: SERVICE_BUS_ENDPOINT
        resources:
          requests:
            memory: "512Mi"
            cpu: "500m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
        livenessProbe:
          exec:
            command:
            - /bin/sh
            - -c
            - python -c "import sys; sys.exit(0)"
          initialDelaySeconds: 60
          periodSeconds: 30
        readinessProbe:
          exec:
            command:
            - /bin/sh
            - -c
            - python -c "from agents.base.base_agent import is_ready; import sys; sys.exit(0 if is_ready() else 1)"
          initialDelaySeconds: 30
          periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: coordinator-agent
  namespace: vectrabank
spec:
  selector:
    app: coordinator-agent
  ports:
  - port: 8080
    targetPort: 8080
    name: metrics
  type: ClusterIP
4.3 Helm Charts
4.3.1 Main Application Chart
yaml
# infrastructure/kubernetes/helm/charts/vectrabank/Chart.yaml
apiVersion: v2
name: vectrabank
description: VectraBank Multi-Agent RAG System
type: application
version: 1.0.0
appVersion: "1.0.0"
yaml
# infrastructure/kubernetes/helm/charts/vectrabank/values.yaml
global:
  environment: production
  region: eastus2
  
  image:
    repository: acrvectrabankprod.azurecr.io
    tag: 1.0.0
    pullPolicy: Always
  
  azure:
    subscriptionId: ""
    tenantId: ""
  
  database:
    cosmos:
      endpoint: ""
      database: "vectrabank"
    
    redis:
      enabled: true
      host: "redis-master"
      port: 6379
  
  aiServices:
    openai:
      endpoint: ""
      deployments:
        gpt4: "gpt-4-32k"
        embedding: "text-embedding-ada-002"
    
    aiSearch:
      endpoint: ""
      indexName: "banking-knowledge"
  
  serviceBus:
    endpoint: ""
  
  monitoring:
    enabled: true
    applicationInsights:
      connectionString: ""
    
    prometheus:
      enabled: true
    
    grafana:
      enabled: true

apiGateway:
  enabled: true
  replicaCount: 3
  
  service:
    type: ClusterIP
    port: 80
    
  ingress:
    enabled: true
    className: azure-application-gateway
    annotations:
      appgw.ingress.kubernetes.io/ssl-redirect: "true"
      appgw.ingress.kubernetes.io/backend-protocol: "http"
    hosts:
      - host: api.vectrabank.com
        paths:
          - path: /*
            pathType: ImplementationSpecific
    
  resources:
    requests:
      memory: "256Mi"
      cpu: "250m"
    limits:
      memory: "512Mi"
      cpu: "500m"
    
  autoscaling:
    enabled: true
    minReplicas: 3
    maxReplicas: 10
    targetCPUUtilizationPercentage: 70
    targetMemoryUtilizationPercentage: 80

agents:
  coordinator:
    enabled: true
    replicaCount: 2
    
    resources:
      requests:
        memory: "512Mi"
        cpu: "500m"
      limits:
        memory: "1Gi"
        cpu: "1000m"
  
  customerService:
    enabled: true
    replicaCount: 3
    
    agents:
      queryHandler:
        enabled: true
        replicaCount: 2
      
      accountAgent:
        enabled: true
        replicaCount: 2
      
      supportAgent:
        enabled: true
        replicaCount: 2
  
  operations:
    enabled: true
    replicaCount: 2
    
    agents:
      transactionAgent:
        enabled: true
        replicaCount: 2
      
      loanAgent:
        enabled: true
        replicaCount: 1
      
      investmentAgent:
        enabled: true
        replicaCount: 1
  
  compliance:
    enabled: true
    replicaCount: 2
    
    agents:
      fraudDetectionAgent:
        enabled: true
        replicaCount: 2
      
      kycAgent:
        enabled: true
        replicaCount: 1
      
      auditAgent:
        enabled: true
        replicaCount: 1

monitoring:
  enabled: true
  
  prometheus:
    retention: 30d
    
  grafana:
    adminPassword: ""
    
  alertmanager:
    enabled: true
Configuration Management
5.1 Configuration Hierarchy
yaml
# Configuration loading order
1. Default values (config/defaults.yaml)
2. Environment-specific (config/environments/{env}.yaml)
3. Region-specific (config/regions/{region}.yaml)
4. Feature flags (config/feature-flags.yaml)
5. Runtime overrides (environment variables)
5.2 Feature Flag Configuration
yaml
# config/feature-flags.yaml
features:
  # Agent features
  agents:
    coordinator:
      enabled: true
      version: "v1"
      capabilities:
        parallel_execution: true
        smart_routing: true
    
    customer_service:
      enabled: true
      agents:
        query_handler: true
        account_agent: true
        support_agent: true
    
    rag_enhanced:
      enabled: true
      hybrid_search: true
      semantic_reranking: true
  
  # API features
  api:
    rate_limiting: true
    circuit_breaker: true
    request_validation: true
  
  # Monitoring features
  monitoring:
    distributed_tracing: true
    performance_metrics: true
    business_metrics: true
  
  # Experimental features
  experimental:
    multi_modal_agents: false
    real_time_translation: false
    voice_interaction: false
  
  # A/B testing features
  ab_testing:
    new_chat_interface:
      enabled: true
      rollout_percentage: 10
    
    advanced_rag:
      enabled: true
      rollout_percentage: 25
Scaling and High Availability
6.1 Horizontal Pod Autoscaling
yaml
# infrastructure/kubernetes/hpa/api-gateway.yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api-gateway-hpa
  namespace: vectrabank
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api-gateway
  minReplicas: 3
  maxReplicas: 20
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
  - type: Pods
    pods:
      metric:
        name: requests_per_second
      target:
        type: AverageValue
        averageValue: 100
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
      policies:
      - type: Percent
        value: 10
        periodSeconds: 60
    scaleUp:
      stabilizationWindowSeconds: 60
      policies:
      - type: Percent
        value: 100
        periodSeconds: 60
      - type: Pods
        value: 4
        periodSeconds: 60
      selectPolicy: Max
6.2 Cluster Autoscaling
yaml
# infrastructure/kubernetes/cluster-autoscaler.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cluster-autoscaler-config
  namespace: kube-system
data:
  cloud-config: |-
    {
      "ClusterName": "aks-vectrabank-production",
      "NodeResourceGroup": "MC_rg-vectrabank-production_aks-vectrabank-production_eastus2",
      "VMType": "standard",
      "SubscriptionID": "${SUBSCRIPTION_ID}",
      "TenantID": "${TENANT_ID}",
      "ResourceGroup": "rg-vectrabank-production",
      "UseManagedIdentityExtension": true,
      "MaxNodesTotal": 50,
      "ScaleDownUtilizationThreshold": 0.5,
      "ScaleDownUnneededTime": 10m,
      "ScaleDownUnreadyTime": 20m,
      "Expander": "priority"
    }
Monitoring Setup
7.1 Prometheus Configuration
yaml
# infrastructure/kubernetes/monitoring/prometheus-config.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: prometheus-config
  namespace: monitoring
data:
  prometheus.yml: |
    global:
      scrape_interval: 15s
      evaluation_interval: 15s
    
    rule_files:
      - /etc/prometheus/rules/*.yml
    
    scrape_configs:
      - job_name: 'vectrabank-api'
        kubernetes_sd_configs:
          - role: pod
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_label_app]
            regex: api-gateway
            action: keep
          - source_labels: [__meta_kubernetes_pod_container_port_name]
            regex: http
            action: keep
        metric_relabel_configs:
          - source_labels: [__meta_kubernetes_pod_name]
            target_label: pod_name
          - source_labels: [__meta_kubernetes_namespace]
            target_label: namespace
    
      - job_name: 'vectrabank-agents'
        kubernetes_sd_configs:
          - role: pod
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_label_component]
            regex: agent
            action: keep
          - source_labels: [__meta_kubernetes_pod_label_agent_type]
            target_label: agent_type
    
      - job_name: 'kubernetes-apiservers'
        kubernetes_sd_configs:
          - role: endpoints
        scheme: https
        tls_config:
          ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
        bearer_token_file: /var/run/secrets/kubernetes.io/serviceaccount/token
        relabel_configs:
          - source_labels: [__meta_kubernetes_namespace, __meta_kubernetes_service_name, __meta_kubernetes_endpoint_port_name]
            action: keep
            regex: default;kubernetes;https
    
    alerting:
      alertmanagers:
        - static_configs:
            - targets:
                - alertmanager:9093
7.2 Grafana Dashboards
json
# infrastructure/kubernetes/monitoring/grafana-dashboards/vectrabank-overview.json
{
  "dashboard": {
    "title": "VectraBank - System Overview",
    "panels": [
      {
        "title": "API Request Rate",
        "targets": [
          {
            "expr": "sum(rate(http_requests_total[5m])) by (status_code)",
            "legendFormat": "{{status_code}}"
          }
        ]
      },
      {
        "title": "Agent Response Times",
        "targets": [
          {
            "expr": "histogram_quantile(0.95, sum(rate(agent_response_time_seconds_bucket[5m])) by (le, agent_type))",
            "legendFormat": "{{agent_type}}"
          }
        ]
      }
    ]
  }
}
Disaster Recovery
8.1 DR Runbook
markdown
# Disaster Recovery Runbook

## Scenario 1: Primary Region Outage

### Step 1: Declare Disaster
- Confirm outage with Azure Status
- Notify DR team
- Activate DR plan

### Step 2: DNS Failover
```bash
# Update DNS to secondary region
az network traffic-manager endpoint update \
  --name vectrabank-primary \
  --profile-name vectrabank-tm \
  --resource-group rg-vectrabank-dr \
  --status Disabled

az network traffic-manager endpoint update \
  --name vectrabank-secondary \
  --profile-name vectrabank-tm \
  --resource-group rg-vectrabank-dr \
  --status Enabled
Step 3: Database Failover
bash
# Failover Cosmos DB
az cosmosdb failover-priority-change \
  --name cosmos-vectrabank-prod \
  --resource-group rg-vectrabank-production \
  --failover-policies westeurope=0 eastus2=1
Step 4: Start Secondary Region Services
bash
# Apply Kubernetes manifests in secondary region
kubectl config use-context aks-vectrabank-dr
kubectl apply -f infrastructure/kubernetes/ --recursive
Scenario 2: Data Corruption
Step 1: Stop Traffic
bash
# Disable ingress
kubectl patch ingress api-gateway \
  -n vectrabank \
  --type='json' \
  -p='[{"op": "replace", "path": "/spec/rules", "value": []}]'
Step 2: Restore from Backup
bash
# Restore Cosmos DB
az cosmosdb sql container restore \
  --account-name cosmos-vectrabank-prod \
  --database-name vectrabank \
  --name conversations \
  --resource-group rg-vectrabank-production \
  --restore-timestamp 2024-01-15T10:00:00Z \
  --restore-source /subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.DocumentDB/databaseAccounts/{account}
Step 3: Validate Data
bash
# Run data validation scripts
python scripts/validate_database.py --full-check
Step 4: Resume Service
bash
# Restore ingress
kubectl patch ingress api-gateway \
  -n vectrabank \
  --type='json' \
  -p='[{"op": "replace", "path": "/spec/rules", "value": [original_rules]}]'
text

## Rollback Procedures

### 9.1 Application Rollback
```bash
#!/bin/bash
# scripts/rollback-deployment.sh

set -e

DEPLOYMENT=${1}
TARGET_VERSION=${2}

echo "Rolling back $DEPLOYMENT to version $TARGET_VERSION"

# Check current version
CURRENT_VERSION=$(kubectl get deployment $DEPLOYMENT -n vectrabank -o jsonpath='{.spec.template.spec.containers[0].image}' | cut -d: -f2)

echo "Current version: $CURRENT_VERSION"
echo "Target version: $TARGET_VERSION"

# Create rollback annotation
kubectl annotate deployment $DEPLOYMENT -n vectrabank \
  kubernetes.io/change-cause="Rollback from $CURRENT_VERSION to $TARGET_VERSION at $(date)"

# Perform rollback
kubectl set image deployment/$DEPLOYMENT \
  -n vectrabank \
  *=acrvectrabankprod.azurecr.io/vectrabank-$DEPLOYMENT:$TARGET_VERSION

# Wait for rollback completion
kubectl rollout status deployment/$DEPLOYMENT -n vectrabank --timeout=300s

# Verify rollback
kubectl get pods -n vectrabank -l app=$DEPLOYMENT

echo "Rollback complete"
Last Updated: [Current Date]
Owner: Platform Engineering Team