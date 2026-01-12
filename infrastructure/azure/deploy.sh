#!/bin/bash

# VectraBank Azure Infrastructure Deployment Script

set -e

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Logging function
log() {
    local level=$1
    local message=$2
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    
    case $level in
        "ERROR")
            echo -e "${RED}[$timestamp] [ERROR] $message${NC}"
            ;;
        "WARN")
            echo -e "${YELLOW}[$timestamp] [WARN] $message${NC}"
            ;;
        "SUCCESS")
            echo -e "${GREEN}[$timestamp] [SUCCESS] $message${NC}"
            ;;
        *)
            echo "[$timestamp] [INFO] $message"
            ;;
    esac
}

# Validate parameters
validate_parameters() {
    local env=$1
    local location=$2
    
    if [[ ! "$env" =~ ^(dev|staging|prod)$ ]]; then
        log "ERROR" "Environment must be one of: dev, staging, prod"
        exit 1
    fi
    
    log "INFO" "Validating parameters: Environment=$env, Location=$location"
}

# Check Azure CLI installation
check_azure_cli() {
    if ! command -v az &> /dev/null; then
        log "ERROR" "Azure CLI is not installed. Please install it from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli"
        exit 1
    fi
    
    local version=$(az version --output json | jq -r '."azure-cli"')
    log "INFO" "Azure CLI version $version detected"
}

# Check Bicep installation
check_bicep() {
    if ! command -v bicep &> /dev/null; then
        log "WARN" "Bicep is not installed. Installing..."
        az bicep install
        if [ $? -ne 0 ]; then
            log "ERROR" "Failed to install Bicep"
            exit 1
        fi
    fi
    
    local version=$(az bicep version --output json | jq -r '."bicep version"')
    log "INFO" "Bicep version $version detected"
}

# Azure login
azure_login() {
    local subscription_id=$1
    
    log "INFO" "Checking Azure login status..."
    
    # Check if already logged in
    if ! az account show &> /dev/null; then
        log "INFO" "Logging into Azure..."
        az login --output none
        if [ $? -ne 0 ]; then
            log "ERROR" "Azure login failed"
            exit 1
        fi
    fi
    
    # Set subscription if provided
    if [ -n "$subscription_id" ]; then
        log "INFO" "Setting subscription to $subscription_id"
        az account set --subscription "$subscription_id"
        if [ $? -ne 0 ]; then
            log "ERROR" "Failed to set subscription"
            exit 1
        fi
    fi
    
    local account_info=$(az account show --output json)
    local user_name=$(echo "$account_info" | jq -r '.user.name')
    local subscription_name=$(echo "$account_info" | jq -r '.name')
    
    log "INFO" "Connected as $user_name to subscription: $subscription_name"
}

# Deploy infrastructure
deploy_infrastructure() {
    local env=$1
    local location=$2
    local subscription_id=$3
    local what_if=$4
    
    local timestamp=$(date '+%Y%m%d%H%M%S')
    local deployment_name="vectrabank-$env-$timestamp"
    local resource_group_name="rg-vectrabank-$location-$env"
    local parameters_file="bicep/parameters.$env.json"
    
    log "INFO" "Starting deployment: $deployment_name"
    log "INFO" "Resource Group: $resource_group_name"
    log "INFO" "Location: $location"
    log "INFO" "Parameters file: $parameters_file"
    
    # Create resource group
    log "INFO" "Creating resource group..."
    az group create \
        --name "$resource_group_name" \
        --location "$location" \
        --tags "project=VectraBank" "environment=$env" \
        --output none
    
    # Validate template
    log "INFO" "Validating Bicep template..."
    az deployment group validate \
        --resource-group "$resource_group_name" \
        --template-file "bicep/main.bicep" \
        --parameters "$parameters_file" \
        --parameters "location=$location" "environment=$env" \
        --output json
    
    if [ $? -ne 0 ]; then
        log "ERROR" "Template validation failed"
        exit 1
    fi
    
    log "INFO" "Template validation successful"
    
    # Execute deployment
    if [ "$what_if" = true ]; then
        log "INFO" "Running What-If analysis..."
        az deployment group what-if \
            --name "$deployment_name" \
            --resource-group "$resource_group_name" \
            --template-file "bicep/main.bicep" \
            --parameters "$parameters_file" \
            --parameters "location=$location" "environment=$env" \
            --output json
    else
        log "INFO" "Deploying infrastructure..."
        local deployment_output=$(az deployment group create \
            --name "$deployment_name" \
            --resource-group "$resource_group_name" \
            --template-file "bicep/main.bicep" \
            --parameters "$parameters_file" \
            --parameters "location=$location" "environment=$env" \
            --output json)
        
        if [ $? -ne 0 ]; then
            log "ERROR" "Deployment failed"
            exit 1
        fi
        
        log "SUCCESS" "Deployment completed successfully!"
        
        # Parse and display outputs
        local outputs=$(echo "$deployment_output" | jq -r '.properties.outputs')
        log "INFO" "Deployment Outputs:"
        echo "$outputs" | jq -r 'to_entries[] | "  \(.key): \(.value.value)"'
        
        # Save outputs to file
        local output_file="deployment-$env-$timestamp.json"
        echo "$deployment_output" > "$output_file"
        log "INFO" "Deployment outputs saved to: $output_file"
        
        echo "$deployment_output"
    fi
}

# Deploy Azure Policies
deploy_policies() {
    local env=$1
    
    log "INFO" "Deploying Azure Policies..."
    
    # Deploy tagging policy
    log "INFO" "Deploying tagging policy..."
    az deployment mg create \
        --location "eastus" \
        --template-file "policy-definitions/enforce-tagging.bicep" \
        --parameters "environment=$env" \
        --output none
    
    # Deploy network security policy
    log "INFO" "Deploying network security policy..."
    az deployment mg create \
        --location "eastus" \
        --template-file "policy-definitions/secure-network-configuration.bicep" \
        --parameters "environment=$env" \
        --output none
    
    log "SUCCESS" "Azure Policies deployed successfully"
}

# Main function
main() {
    local env=""
    local location="eastus"
    local subscription_id=""
    local what_if=false
    
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -e|--environment)
                env="$2"
                shift 2
                ;;
            -l|--location)
                location="$2"
                shift 2
                ;;
            -s|--subscription)
                subscription_id="$2"
                shift 2
                ;;
            --what-if)
                what_if=true
                shift
                ;;
            -h|--help)
                show_help
                exit 0
                ;;
            *)
                log "ERROR" "Unknown parameter: $1"
                show_help
                exit 1
                ;;
        esac
    done
    
    # Validate required parameters
    if [ -z "$env" ]; then
        log "ERROR" "Environment parameter is required"
        show_help
        exit 1
    fi
    
    # Print header
    log "INFO" "=========================================="
    log "INFO" "VectraBank Azure Infrastructure Deployment"
    log "INFO" "Environment: $env"
    log "INFO" "Location: $location"
    log "INFO" "=========================================="
    
    # Validate parameters
    validate_parameters "$env" "$location"
    
    # Check prerequisites
    log "INFO" "Checking prerequisites..."
    check_azure_cli
    check_bicep
    
    # Login to Azure
    azure_login "$subscription_id"
    
    # Deploy infrastructure
    local deployment_output=$(deploy_infrastructure "$env" "$location" "$subscription_id" "$what_if")
    
    if [ "$what_if" = false ]; then
        # Deploy policies
        deploy_policies "$env"
        
        # Show summary
        local account_info=$(az account show --output json)
        local subscription_name=$(echo "$account_info" | jq -r '.name')
        local deployment_name=$(echo "$deployment_output" | jq -r '.name')
        local status=$(echo "$deployment_output" | jq -r '.properties.provisioningState')
        
        log "INFO" "=========================================="
        log "INFO" "DEPLOYMENT SUMMARY"
        log "INFO" "=========================================="
        log "INFO" "Environment: $env"
        log "INFO" "Location: $location"
        log "INFO" "Subscription: $subscription_name"
        log "INFO" "Resource Group: rg-vectrabank-$location-$env"
        log "INFO" "Deployment Name: $deployment_name"
        log "INFO" "Status: $status"
        log "INFO" "=========================================="
        
        log "SUCCESS" "Deployment process completed successfully!"
    fi
}

# Show help
show_help() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Deploy VectraBank Azure infrastructure"
    echo ""
    echo "Options:"
    echo "  -e, --environment ENV   Deployment environment (dev, staging, prod) [REQUIRED]"
    echo "  -l, --location LOC      Azure region (default: eastus)"
    echo "  -s, --subscription ID   Azure subscription ID"
    echo "  --what-if               Perform What-If analysis without deployment"
    echo "  -h, --help              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 --environment dev --location eastus"
    echo "  $0 -e prod -l eastus2 --subscription abc123"
    echo "  $0 -e staging --what-if"
}

# Run main function
main "$@"