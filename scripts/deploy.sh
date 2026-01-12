#!/bin/bash

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default values
ENVIRONMENT="staging"
NAMESPACE="vectrabank"
ACTION="apply"
DRY_RUN=false
CONFIRM=true

# Parse command line arguments
while [[ $# -gt 0 ]]; do
  case $1 in
    -e|--environment)
      ENVIRONMENT="$2"
      shift 2
      ;;
    -n|--namespace)
      NAMESPACE="$2"
      shift 2
      ;;
    -a|--action)
      ACTION="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=true
      shift
      ;;
    -y|--yes)
      CONFIRM=false
      shift
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo -e "${GREEN}VectraBank Agentic RAG Deployment${NC}"
echo -e "Environment: ${YELLOW}$ENVIRONMENT${NC}"
echo -e "Namespace: ${YELLOW}$NAMESPACE${NC}"
echo -e "Action: ${YELLOW}$ACTION${NC}"
echo

# Confirm deployment if not automated
if [ "$CONFIRM" = true ]; then
  read -p "Are you sure you want to continue? (y/N): " -n 1 -r
  echo
  if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo -e "${RED}Deployment cancelled.${NC}"
    exit 0
  fi
fi

# Set kubectl context based on environment
set_kubectl_context() {
  echo -e "${YELLOW}Setting kubectl context for $ENVIRONMENT...${NC}"
  
  case $ENVIRONMENT in
    development)
      az aks get-credentials --resource-group vectrabank-dev-rg --name vectrabank-dev-aks
      ;;
    staging)
      az aks get-credentials --resource-group vectrabank-staging-rg --name vectrabank-staging-aks
      ;;
    production)
      az aks get-credentials --resource-group vectrabank-prod-rg --name vectrabank-prod-aks
      ;;
    *)
      echo -e "${RED}Unknown environment: $ENVIRONMENT${NC}"
      exit 1
      ;;
  esac
  
  echo -e "${GREEN}✓ Kubectl context set${NC}"
}

# Create namespace if it doesn't exist
create_namespace() {
  echo -e "${YELLOW}Checking namespace...${NC}"
  
  if ! kubectl get namespace "$NAMESPACE" &> /dev/null; then
    echo -e "${YELLOW}Creating namespace $NAMESPACE...${NC}"
    kubectl create namespace "$NAMESPACE"
    kubectl label namespace "$NAMESPACE" environment="$ENVIRONMENT" component=ai-agents
    echo -e "${GREEN}✓ Namespace created${NC}"
  else
    echo -e "${GREEN}✓ Namespace exists${NC}"
  fi
}

# Apply Kubernetes manifests in order
apply_manifests() {
  local action=$1
  local dry_run_flag=""
  
  if [ "$DRY_RUN" = true ]; then
    dry_run_flag="--dry-run=client"
    echo -e "${YELLOW}Running in dry-run mode...${NC}"
  fi
  
  echo -e "${YELLOW}Applying Kubernetes manifests...${NC}"
  
  # 1. Namespace (already created)
  
  # 2. ConfigMaps
  echo -e "${YELLOW}Applying ConfigMaps...${NC}"
  kubectl $action $dry_run_flag -f configmaps/ -n "$NAMESPACE"
  
  # 3. Secrets (from environment variables)
  if [ "$action" = "apply" ] && [ "$DRY_RUN" = false ]; then
    echo -e "${YELLOW}Applying Secrets...${NC}"
    # This would typically come from Azure Key Vault or similar
    # For now, we'll create placeholder secrets
    ./scripts/create-secrets.sh --environment "$ENVIRONMENT" --namespace "$NAMESPACE"
  fi
  
  # 4. RBAC
  echo -e "${YELLOW}Applying RBAC...${NC}"
  kubectl $action $dry_run_flag -f rbac/ -n "$NAMESPACE"
  
  # 5. Storage
  echo -e "${YELLOW}Applying Storage...${NC}"
  kubectl $action $dry_run_flag -f storage/ -n "$NAMESPACE"
  
  # 6. Network Policies
  echo -e "${YELLOW}Applying Network Policies...${NC}"
  kubectl $action $dry_run_flag -f network/ -n "$NAMESPACE"
  
  # 7. Services
  echo -e "${YELLOW}Applying Services...${NC}"
  kubectl $action $dry_run_flag -f services/ -n "$NAMESPACE"
  
  # 8. Deployments
  echo -e "${YELLOW}Applying Deployments...${NC}"
  kubectl $action $dry_run_flag -f deployments/ -n "$NAMESPACE"
  
  # 9. Autoscaling
  echo -e "${YELLOW}Applying Autoscaling...${NC}"
  kubectl $action $dry_run_flag -f autoscaling/ -n "$NAMESPACE"
  
  # 10. Ingress (if enabled)
  if [ -f "ingress/ingress.yaml" ]; then
    echo -e "${YELLOW}Applying Ingress...${NC}"
    kubectl $action $dry_run_flag -f ingress/ -n "$NAMESPACE"
  fi
  
  echo -e "${GREEN}✓ All manifests applied${NC}"
}

# Deploy using Helm
deploy_with_helm() {
  echo -e "${YELLOW}Deploying with Helm...${NC}"
  
  local dry_run_flag=""
  if [ "$DRY_RUN" = true ]; then
    dry_run_flag="--dry-run"
  fi
  
  # Update dependencies
  echo -e "${YELLOW}Updating Helm dependencies...${NC}"
  helm dependency update helm/charts/vectrabank-agentic/
  
  # Deploy chart
  echo -e "${YELLOW}Deploying Helm chart...${NC}"
  helm upgrade --install vectrabank-agentic \
    helm/charts/vectrabank-agentic/ \
    --namespace "$NAMESPACE" \
    --create-namespace \
    --values "helm/environments/$ENVIRONMENT-values.yaml" \
    --set global.environment="$ENVIRONMENT" \
    --set global.namespace="$NAMESPACE" \
    $dry_run_flag \
    --wait \
    --timeout 10m
  
  echo -e "${GREEN}✓ Helm deployment complete${NC}"
}

# Verify deployment
verify_deployment() {
  echo -e "${YELLOW}Verifying deployment...${NC}"
  
  # Check pods
  echo -e "${YELLOW}Checking pods...${NC}"
  kubectl get pods -n "$NAMESPACE" -l app=vectrabank-agentic
  
  # Check services
  echo -e "${YELLOW}Checking services...${NC}"
  kubectl get services -n "$NAMESPACE" -l app=vectrabank-agentic
  
  # Check deployments
  echo -e "${YELLOW}Checking deployments...${NC}"
  kubectl get deployments -n "$NAMESPACE" -l app=vectrabank-agentic
  
  # Run health checks
  echo -e "${YELLOW}Running health checks...${NC}"
  ./scripts/health-check.sh --namespace "$NAMESPACE"
  
  echo -e "${GREEN}✓ Verification complete${NC}"
}

# Main deployment flow
main() {
  echo -e "${GREEN}Starting deployment process...${NC}"
  
  # Set kubectl context
  set_kubectl_context
  
  # Create namespace
  create_namespace
  
  # Choose deployment method
  if [ -f "helm/environments/$ENVIRONMENT-values.yaml" ]; then
    deploy_with_helm
  else
    apply_manifests "$ACTION"
  fi
  
  # Verify deployment
  if [ "$ACTION" = "apply" ] && [ "$DRY_RUN" = false ]; then
    verify_deployment
  fi
  
  echo -e "${GREEN}🎉 Deployment completed successfully!${NC}"
}

# Run main function
main