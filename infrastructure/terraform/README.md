# VectraBank Infrastructure as Code

This Terraform configuration deploys the complete Azure infrastructure for the VectraBank Multi-Agent RAG system.

## Architecture Overview

The infrastructure consists of three main modules:

1. **Networking Module** (`modules/networking/`)
   - Virtual Network with subnets
   - Network Security Groups
   - Private DNS Zones
   - Private Endpoints

2. **Compute Module** (`modules/compute/`)
   - Azure Kubernetes Service (AKS) cluster
   - Azure Container Registry (ACR)
   - Azure API Management (APIM) - optional

3. **AI Services Module** (`modules/ai_services/`)
   - Azure OpenAI
   - Azure AI Search
   - Azure Cosmos DB
   - Azure Cache for Redis
   - Azure Service Bus
   - Azure Key Vault
   - Azure Storage
   - Azure Monitor (Log Analytics + Application Insights)

## Prerequisites

1. **Azure Account** with Contributor role
2. **Azure CLI** installed and logged in
3. **Terraform** v1.5.0 or later
4. **kubectl** for Kubernetes management
5. **jq** for JSON processing (optional)

## Quick Start

### 1. Clone the repository
```bash
git clone https://github.com/vectrabank/agentic-rag.git
cd infrastructure/terraform

2. Deploy Development Environment
bash
# Initialize and deploy
./deploy.sh dev init
./deploy.sh dev plan
./deploy.sh dev apply

# Or using Makefile
make init ENVIRONMENT=dev
make plan ENVIRONMENT=dev
make apply ENVIRONMENT=dev
3. Access the Infrastructure
bash
# Get kubeconfig
make kubeconfig ENVIRONMENT=dev

# List all pods
kubectl get pods -A

# View outputs
make output ENVIRONMENT=dev
Environment Configuration
Development (environments/dev/)
Smaller instance sizes

Single region

Basic monitoring

Lower cost configuration

Staging (environments/staging/)
Medium instance sizes

High availability

Enhanced monitoring

Production-like configuration

Production (environments/prod/)
Large instance sizes

Multi-region deployment

Comprehensive monitoring

Enterprise-grade security

Security Considerations
Network Security
All PaaS services use private endpoints

Network Security Groups restrict traffic

Application Gateway with WAF (production)

Azure Front Door for DDoS protection (production)

Access Control
Azure RBAC for resource access

Managed identities for workloads

Key Vault for secret management

Azure AD integration for AKS

Compliance
All resources tagged for cost tracking

Audit logging enabled

Data encryption at rest and in transit

Regular security updates

Cost Management
Estimated Costs (Monthly)
Development: ~$500-800/month

Staging: ~$1,500-2,500/month

Production: ~$3,000-5,000/month

Cost Optimization Tips
Use auto-scaling for AKS

Enable Cosmos DB serverless tier in dev

Use standard storage for non-critical data

Schedule non-production environments to stop at night

Monitoring and Observability
Built-in Monitoring
Azure Monitor for infrastructure metrics

Application Insights for application metrics

Log Analytics for centralized logging

Azure Dashboard for visualization

Custom Metrics
Agent performance metrics

RAG retrieval accuracy

Response latency

Error rates and trends

Disaster Recovery
Backup Strategy
Cosmos DB: Continuous backup (7 days)

Storage: Geo-redundant storage

AKS: Cluster configuration in Git

Recovery Procedures
RTO (Recovery Time Objective): 2 hours

RPO (Recovery Point Objective): 15 minutes

Primary Region: East US 2

Secondary Region: West US 2

Maintenance Procedures
Regular Maintenance Tasks
Monthly: Security updates and patching

Quarterly: Terraform version updates

Bi-annually: Disaster recovery testing

Annually: Security review and audit

Update Procedures
bash
# Plan updates
make plan ENVIRONMENT=prod

# Apply updates during maintenance window
make apply ENVIRONMENT=prod

# Verify deployment
make output ENVIRONMENT=prod
kubectl get pods -A
Troubleshooting
Common Issues
Terraform State Locked

bash
# Force unlock (use with caution)
terraform force-unlock <LOCK_ID>
AKS Cluster Not Accessible

bash
# Reset kubeconfig
make kubeconfig ENVIRONMENT=<env>

# Check cluster status
az aks show --name <cluster> --resource-group <rg>
Private Endpoint Connection Issues

bash
# Check private endpoint status
az network private-endpoint show --name <pe-name> --resource-group <rg>

# Verify DNS resolution
nslookup <service>.privatelink.<domain>
Contributing
Adding New Resources
Add resource to appropriate module

Update variables and outputs

Test in development environment

Update documentation

Module Development
bash
# Validate module
cd modules/networking
terraform init
terraform validate

# Test module
cd ../../environments/dev
terraform init
terraform plan
Contact
For infrastructure issues:

Infrastructure Team: infrastructure@vectrabank.com

Emergency Contact: ops-emergency@vectrabank.com

License
Copyright (c) 2024 VectraBank. All rights reserved.

text

## 1.9 Create Kubernetes Manifests Directory Structure

**File:** `infrastructure/kubernetes/README.md`
```markdown
# Kubernetes Manifests

This directory contains Kubernetes manifests for deploying the VectraBank Multi-Agent RAG system to AKS.

## Directory Structure
kubernetes/
├── base/ # Kustomize base configurations
│ ├── namespace.yaml
│ ├── configmap.yaml
│ └── secret.yaml
├── overlays/ # Environment-specific overlays
│ ├── dev/
│ ├── staging/
│ └── prod/
├── charts/ # Helm charts
│ └── vectrabank-agentic/
│ ├── Chart.yaml
│ ├── values.yaml
│ └── templates/
├── deployments/ # Individual deployment manifests
├── services/ # Service definitions
├── ingress/ # Ingress configurations
├── configmaps/ # Configuration maps
└── secrets/ # Secret definitions (encrypted)

text

## Deployment Strategy

### 1. Development
- Manual deployment using `kubectl apply`
- Single replica deployments
- Local debugging enabled

### 2. Staging
- GitOps with Flux/ArgoCD
- Blue-green deployment testing
- Performance testing

### 3. Production
- GitOps with automated deployments
- Canary releases
- Rollback automation

## Usage

### Apply Configuration
```bash
# Apply base configuration
kubectl apply -k base/

# Apply environment-specific configuration
kubectl apply -k overlays/dev/
Helm Deployment
bash
# Add repository
helm repo add vectrabank https://charts.vectrabank.com

# Install chart
helm install vectrabank-agentic charts/vectrabank-agentic/ \
  --namespace vectrabank-system \
  --values overlays/dev/values.yaml
Security
Secret Management
Use Azure Key Vault Provider for Secrets Store CSI Driver

Never commit plain-text secrets

Rotate secrets regularly

Network Policies
Zero-trust network model

Namespace isolation

Egress filtering

Monitoring
Built-in Monitoring
Prometheus metrics endpoints

Health check endpoints

Structured logging

Custom Dashboards
Agent performance dashboard

RAG accuracy dashboard

Cost optimization dashboard