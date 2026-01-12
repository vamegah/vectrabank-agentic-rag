#!/bin/bash

# VectraBank Infrastructure Deployment Script
# Usage: ./deploy.sh <environment> <action>
# Example: ./deploy.sh dev plan
# Example: ./deploy.sh prod apply

set -e

ENVIRONMENT=$1
ACTION=$2
TF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ENV_DIR="${TF_DIR}/environments/${ENVIRONMENT}"

# Validate arguments
if [[ -z "$ENVIRONMENT" ]]; then
    echo "Error: Environment not specified"
    echo "Usage: $0 <environment> <action>"
    echo "Environments: dev, staging, prod"
    exit 1
fi

if [[ -z "$ACTION" ]]; then
    echo "Error: Action not specified"
    echo "Usage: $0 <environment> <action>"
    echo "Actions: init, plan, apply, destroy, validate"
    exit 1
fi

if [[ ! -d "$ENV_DIR" ]]; then
    echo "Error: Environment directory '$ENVIRONMENT' not found"
    exit 1
fi

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored messages
print_message() {
    local color=$1
    local message=$2
    echo -e "${color}${message}${NC}"
}

# Function to validate prerequisites
validate_prerequisites() {
    print_message $YELLOW "Validating prerequisites..."
    
    # Check Azure CLI
    if ! command -v az &> /dev/null; then
        print_message $RED "Azure CLI not found. Please install Azure CLI."
        exit 1
    fi
    
    # Check Terraform
    if ! command -v terraform &> /dev/null; then
        print_message $RED "Terraform not found. Please install Terraform."
        exit 1
    fi
    
    # Check kubectl
    if ! command -v kubectl &> /dev/null; then
        print_message $RED "kubectl not found. Please install kubectl."
        exit 1
    fi
    
    # Check Azure login
    if ! az account show &> /dev/null; then
        print_message $RED "Not logged into Azure. Please run 'az login'."
        exit 1
    fi
    
    print_message $GREEN "All prerequisites validated successfully."
}

# Function to initialize Terraform
init_terraform() {
    print_message $YELLOW "Initializing Terraform for $ENVIRONMENT environment..."
    
    cd "$ENV_DIR"
    
    # Initialize Terraform with backend configuration
    terraform init \
        -backend-config="resource_group_name=vectrabank-tfstate-${ENVIRONMENT}-rg" \
        -backend-config="storage_account_name=vectrabanktfstate${ENVIRONMENT}" \
        -backend-config="container_name=tfstate" \
        -backend-config="key=vectrabank-${ENVIRONMENT}.terraform.tfstate" \
        -reconfigure
    
    print_message $GREEN "Terraform initialized successfully."
}

# Function to validate Terraform configuration
validate_terraform() {
    print_message $YELLOW "Validating Terraform configuration for $ENVIRONMENT..."
    
    cd "$ENV_DIR"
    terraform validate
    
    print_message $GREEN "Terraform configuration validated successfully."
}

# Function to plan Terraform changes
plan_terraform() {
    print_message $YELLOW "Planning Terraform changes for $ENVIRONMENT environment..."
    
    cd "$ENV_DIR"
    
    # Create plan file
    terraform plan \
        -var-file="terraform.tfvars" \
        -out="tfplan-${ENVIRONMENT}.tfplan"
    
    print_message $GREEN "Terraform plan created successfully."
    print_message $YELLOW "To apply changes, run: $0 $ENVIRONMENT apply"
}

# Function to apply Terraform changes
apply_terraform() {
    print_message $YELLOW "Applying Terraform changes for $ENVIRONMENT environment..."
    
    cd "$ENV_DIR"
    
    # Check if plan file exists
    if [[ ! -f "tfplan-${ENVIRONMENT}.tfplan" ]]; then
        print_message $RED "Plan file not found. Please run 'plan' first."
        exit 1
    fi
    
    # Apply the plan
    terraform apply "tfplan-${ENVIRONMENT}.tfplan"
    
    # Clean up plan file
    rm -f "tfplan-${ENVIRONMENT}.tfplan"
    
    print_message $GREEN "Terraform changes applied successfully."
    
    # Show outputs
    print_message $YELLOW "Infrastructure outputs:"
    terraform output -json | jq .
}

# Function to destroy infrastructure
destroy_terraform() {
    print_message $RED "WARNING: This will destroy all infrastructure in the $ENVIRONMENT environment!"
    read -p "Are you sure? (yes/no): " confirmation
    
    if [[ "$confirmation" != "yes" ]]; then
        print_message $YELLOW "Destruction cancelled."
        exit 0
    fi
    
    print_message $YELLOW "Destroying infrastructure for $ENVIRONMENT environment..."
    
    cd "$ENV_DIR"
    terraform destroy -var-file="terraform.tfvars" -auto-approve
    
    print_message $GREEN "Infrastructure destroyed successfully."
}

# Function to export kubeconfig
export_kubeconfig() {
    print_message $YELLOW "Exporting kubeconfig for AKS cluster..."
    
    cd "$ENV_DIR"
    
    # Get resource group and cluster name from outputs
    RG_NAME=$(terraform output -raw resource_group_name)
    CLUSTER_NAME=$(terraform output -raw aks_cluster_name)
    
    # Get kubeconfig
    az aks get-credentials \
        --resource-group "$RG_NAME" \
        --name "$CLUSTER_NAME" \
        --overwrite-existing
    
    print_message $GREEN "Kubeconfig exported successfully."
    
    # Verify cluster access
    print_message $YELLOW "Verifying cluster access..."
    kubectl cluster-info
    
    print_message $GREEN "Cluster access verified."
}

# Function to set up monitoring
setup_monitoring() {
    print_message $YELLOW "Setting up monitoring for $ENVIRONMENT environment..."
    
    cd "$ENV_DIR"
    
    # Get outputs
    LOG_ANALYTICS_WORKSPACE_ID=$(terraform output -raw log_analytics_workspace_id)
    AKS_CLUSTER_ID=$(terraform output -raw aks_cluster_id)
    
    # Enable Container Insights
    az aks enable-addons \
        --addons monitoring \
        --resource-group "$(terraform output -raw resource_group_name)" \
        --name "$(terraform output -raw aks_cluster_name)" \
        --workspace-resource-id "$LOG_ANALYTICS_WORKSPACE_ID"
    
    print_message $GREEN "Monitoring setup completed."
}

# Function to create Azure DevOps Service Connection
create_service_connection() {
    print_message $YELLOW "Creating Azure DevOps service connection..."
    
    cd "$ENV_DIR"
    
    # Get subscription ID
    SUBSCRIPTION_ID=$(az account show --query id -o tsv)
    SUBSCRIPTION_NAME=$(az account show --query name -o tsv)
    
    # Create service principal
    SP_NAME="vectrabank-${ENVIRONMENT}-sp"
    SP_PASSWORD=$(az ad sp create-for-rbac \
        --name "$SP_NAME" \
        --role contributor \
        --scopes "/subscriptions/$SUBSCRIPTION_ID" \
        --query password -o tsv)
    
    SP_APP_ID=$(az ad sp list --display-name "$SP_NAME" --query [].appId -o tsv)
    
    print_message $GREEN "Service principal created:"
    echo "Service Principal Name: $SP_NAME"
    echo "Application ID: $SP_APP_ID"
    echo "Client Secret: $SP_PASSWORD"
    echo ""
    print_message $YELLOW "Use these credentials to create Azure DevOps service connection."
}

# Main execution
case $ACTION in
    "init")
        validate_prerequisites
        init_terraform
        ;;
    "validate")
        validate_prerequisites
        init_terraform
        validate_terraform
        ;;
    "plan")
        validate_prerequisites
        init_terraform
        validate_terraform
        plan_terraform
        ;;
    "apply")
        validate_prerequisites
        init_terraform
        validate_terraform
        apply_terraform
        export_kubeconfig
        setup_monitoring
        ;;
    "destroy")
        validate_prerequisites
        destroy_terraform
        ;;
    "kubeconfig")
        validate_prerequisites
        export_kubeconfig
        ;;
    "monitoring")
        validate_prerequisites
        setup_monitoring
        ;;
    "service-connection")
        create_service_connection
        ;;
    *)
        print_message $RED "Invalid action: $ACTION"
        echo "Available actions: init, validate, plan, apply, destroy, kubeconfig, monitoring, service-connection"
        exit 1
        ;;
esac

print_message $GREEN "Deployment script completed successfully."