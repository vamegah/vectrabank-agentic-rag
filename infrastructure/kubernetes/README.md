# VectraBank Agentic RAG - Kubernetes Deployment

This repository contains Kubernetes manifests and Helm charts for deploying the VectraBank Agentic RAG system on Azure Kubernetes Service (AKS).

## Architecture Overview

The system consists of:
- API Gateway: Entry point for all client requests
- Coordinator Agent: Orchestrates multi-agent workflows
- Agent Pool: Pool of specialized banking agents
- RAG Service: Handles document retrieval and vector search
- Redis: Caching layer for agent state
- PostgreSQL: Persistent storage for conversation history
- Monitoring Stack: Prometheus, Grafana, and Alertmanager

## Prerequisites

1. Azure CLI installed and configured
2. kubectl installed
3. Helm 3.x installed
4. AKS cluster with:
   - Minimum 3 nodes
   - Node pools with labels (agentpool1, gpu-pool)
   - Azure CNI networking
   - RBAC enabled

## Quick Start

### 1. Clone and Setup
```bash
git clone <repository-url>
cd kubernetes

2. Configure Environment
bash
# Copy example environment file
cp .env.example .env.production

# Edit with your Azure credentials
vim .env.production
3. Deploy with Helm
bash
# Development
./scripts/deploy.sh --environment development

# Staging
./scripts/deploy.sh --environment staging

# Production
./scripts/deploy.sh --environment production --yes
4. Verify Deployment
bash
./scripts/health-check.sh --namespace vectrabank
Configuration
Environment Variables
Key environment variables are managed through ConfigMaps and Secrets:

App Config: configmaps/app-config.yaml

Azure Config: configmaps/azure-config.yaml

Secrets: Managed via Azure Key Vault or Kubernetes Secrets

Scaling Configuration
Edit autoscaling/hpa-config.yaml to adjust:

Minimum and maximum replicas

CPU/Memory thresholds

Custom metrics

Network Policies
Network isolation is configured in network/network-policies.yaml

Monitoring and Logging
Access Dashboards
Prometheus: http://monitoring.vectrabank.com

Grafana: http://grafana.vectrabank.com

Azure Monitor: Integrated with Application Insights

Custom Metrics
The system exports:

Agent performance metrics

RAG retrieval metrics

Business metrics (conversations, resolution rate)

Infrastructure metrics

Troubleshooting
Common Issues
Pods stuck in Pending state

bash
kubectl describe pod <pod-name> -n vectrabank
kubectl get events -n vectrabank --sort-by='.lastTimestamp'
Services not accessible

bash
kubectl get endpoints -n vectrabank
kubectl describe service <service-name> -n vectrabank
High resource usage

bash
kubectl top pods -n vectrabank
kubectl top nodes
Debugging Commands
bash
# Get all resources
./scripts/debug.sh --namespace vectrabank

# Check logs
kubectl logs -f deployment/vectrabank-api-gateway -n vectrabank

# Port forward for local debugging
kubectl port-forward svc/vectrabank-api-gateway 8080:80 -n vectrabank
Security
Network Security
All internal traffic uses mTLS

External access via Application Gateway

Network policies restrict pod-to-pod communication

Secret Management
Secrets stored in Azure Key Vault

Automatic rotation enabled

Audit logging for all secret access

Compliance
All pods run as non-root users

Read-only root filesystems

Regular security scans with Azure Defender

Backup and Disaster Recovery
Backup Procedures
bash
# Backup PostgreSQL
./scripts/backup/postgres-backup.sh

# Backup Redis
./scripts/backup/redis-backup.sh

# Backup ConfigMaps and Secrets
./scripts/backup/k8s-backup.sh
Recovery Procedures
Restore from latest backup

Recreate PVCs

Restore secrets

Redeploy applications

Support
For issues and questions:

Check the Troubleshooting Guide

Review Frequently Asked Questions

Contact: platform-engineering@vectrabank.com

License
Proprietary - VectraBank Internal Use Only