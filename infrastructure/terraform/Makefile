# VectraBank Infrastructure Makefile

.PHONY: help init validate plan apply destroy kubeconfig monitoring clean

# Environment variables
ENVIRONMENT ?= dev
TF_DIR := $(CURDIR)
ENV_DIR := $(TF_DIR)/environments/$(ENVIRONMENT)

# Colors
RED := \033[0;31m
GREEN := \033[0;32m
YELLOW := \033[1;33m
NC := \033[0m

# Help
help:
	@echo "VectraBank Infrastructure Management"
	@echo ""
	@echo "Usage:"
	@echo "  make init [ENVIRONMENT=dev]           Initialize Terraform for environment"
	@echo "  make validate [ENVIRONMENT=dev]       Validate Terraform configuration"
	@echo "  make plan [ENVIRONMENT=dev]           Plan Terraform changes"
	@echo "  make apply [ENVIRONMENT=dev]          Apply Terraform changes"
	@echo "  make destroy [ENVIRONMENT=dev]        Destroy infrastructure"
	@echo "  make kubeconfig [ENVIRONMENT=dev]     Export kubeconfig for AKS"
	@echo "  make monitoring [ENVIRONMENT=dev]     Setup monitoring"
	@echo "  make clean                            Clean temporary files"
	@echo ""
	@echo "Environments: dev, staging, prod"
	@echo ""

# Check if environment directory exists
check-env:
	@if [ ! -d "$(ENV_DIR)" ]; then \
		echo "$(RED)Error: Environment directory '$(ENVIRONMENT)' not found$(NC)"; \
		exit 1; \
	fi

# Check prerequisites
check-prereqs:
	@echo "$(YELLOW)Checking prerequisites...$(NC)"
	@command -v az >/dev/null 2>&1 || { echo >&2 "$(RED)Azure CLI not found$(NC)"; exit 1; }
	@command -v terraform >/dev/null 2>&1 || { echo >&2 "$(RED)Terraform not found$(NC)"; exit 1; }
	@command -v kubectl >/dev/null 2>&1 || { echo >&2 "$(RED)kubectl not found$(NC)"; exit 1; }
	@az account show >/dev/null 2>&1 || { echo >&2 "$(RED)Not logged into Azure$(NC)"; exit 1; }
	@echo "$(GREEN)All prerequisites validated$(NC)"

# Initialize Terraform
init: check-env check-prereqs
	@echo "$(YELLOW)Initializing Terraform for $(ENVIRONMENT) environment...$(NC)"
	@cd $(ENV_DIR) && \
	terraform init \
		-backend-config="resource_group_name=vectrabank-tfstate-$(ENVIRONMENT)-rg" \
		-backend-config="storage_account_name=vectrabanktfstate$(ENVIRONMENT)" \
		-backend-config="container_name=tfstate" \
		-backend-config="key=vectrabank-$(ENVIRONMENT).terraform.tfstate" \
		-reconfigure
	@echo "$(GREEN)Terraform initialized successfully$(NC)"

# Validate Terraform configuration
validate: check-env check-prereqs init
	@echo "$(YELLOW)Validating Terraform configuration for $(ENVIRONMENT)...$(NC)"
	@cd $(ENV_DIR) && terraform validate
	@echo "$(GREEN)Terraform configuration validated$(NC)"

# Plan Terraform changes
plan: check-env check-prereqs validate
	@echo "$(YELLOW)Planning Terraform changes for $(ENVIRONMENT) environment...$(NC)"
	@cd $(ENV_DIR) && \
	terraform plan \
		-var-file="terraform.tfvars" \
		-out="tfplan-$(ENVIRONMENT).tfplan"
	@echo "$(GREEN)Terraform plan created$(NC)"
	@echo "$(YELLOW)To apply: make apply ENVIRONMENT=$(ENVIRONMENT)$(NC)"

# Apply Terraform changes
apply: check-env check-prereqs
	@echo "$(YELLOW)Applying Terraform changes for $(ENVIRONMENT) environment...$(NC)"
	@cd $(ENV_DIR) && \
	if [ -f "tfplan-$(ENVIRONMENT).tfplan" ]; then \
		terraform apply "tfplan-$(ENVIRONMENT).tfplan" && \
		rm -f "tfplan-$(ENVIRONMENT).tfplan"; \
	else \
		echo "$(RED)Plan file not found. Run 'make plan' first$(NC)"; \
		exit 1; \
	fi
	@echo "$(GREEN)Terraform changes applied$(NC)"
	@make kubeconfig ENVIRONMENT=$(ENVIRONMENT)
	@make monitoring ENVIRONMENT=$(ENVIRONMENT)

# Destroy infrastructure
destroy: check-env check-prereqs
	@echo "$(RED)WARNING: This will destroy all infrastructure in $(ENVIRONMENT)!$(NC)"
	@read -p "Are you sure? (yes/no): " confirmation; \
	if [ "$$confirmation" != "yes" ]; then \
		echo "$(YELLOW)Destruction cancelled$(NC)"; \
		exit 0; \
	fi
	@echo "$(YELLOW)Destroying infrastructure for $(ENVIRONMENT)...$(NC)"
	@cd $(ENV_DIR) && terraform destroy -var-file="terraform.tfvars" -auto-approve
	@echo "$(GREEN)Infrastructure destroyed$(NC)"

# Export kubeconfig
kubeconfig: check-env check-prereqs
	@echo "$(YELLOW)Exporting kubeconfig for $(ENVIRONMENT)...$(NC)"
	@cd $(ENV_DIR) && \
	RG_NAME=$$(terraform output -raw resource_group_name) && \
	CLUSTER_NAME=$$(terraform output -raw aks_cluster_name) && \
	az aks get-credentials \
		--resource-group "$$RG_NAME" \
		--name "$$CLUSTER_NAME" \
		--overwrite-existing
	@echo "$(GREEN)Kubeconfig exported$(NC)"

# Setup monitoring
monitoring: check-env check-prereqs
	@echo "$(YELLOW)Setting up monitoring for $(ENVIRONMENT)...$(NC)"
	@cd $(ENV_DIR) && \
	LOG_ANALYTICS_WORKSPACE_ID=$$(terraform output -raw log_analytics_workspace_id) && \
	az aks enable-addons \
		--addons monitoring \
		--resource-group "$$(terraform output -raw resource_group_name)" \
		--name "$$(terraform output -raw aks_cluster_name)" \
		--workspace-resource-id "$$LOG_ANALYTICS_WORKSPACE_ID"
	@echo "$(GREEN)Monitoring setup completed$(NC)"

# Clean temporary files
clean:
	@echo "$(YELLOW)Cleaning temporary files...$(NC)"
	@find . -name "*.tfstate*" -type f ! -name "*.backup" -delete
	@find . -name "*.tfplan" -type f -delete
	@find . -name ".terraform" -type d -exec rm -rf {} + 2>/dev/null || true
	@find . -name "terraform.tfstate.backup" -type f -delete
	@echo "$(GREEN)Clean completed$(NC)"

# Show outputs
output: check-env check-prereqs
	@echo "$(YELLOW)Showing outputs for $(ENVIRONMENT)...$(NC)"
	@cd $(ENV_DIR) && terraform output

# Format Terraform code
fmt:
	@echo "$(YELLOW)Formatting Terraform code...$(NC)"
	@terraform fmt -recursive
	@echo "$(GREEN)Formatting completed$(NC)"

# Security scan
security-scan:
	@echo "$(YELLOW)Running security scan...$(NC)"
	@if command -v tfsec >/dev/null 2>&1; then \
		tfsec .; \
	else \
		echo "$(RED)tfsec not installed. Install with: brew install tfsec$(NC)"; \
	fi

# Cost estimation
cost: check-env check-prereqs init
	@echo "$(YELLOW)Generating cost estimation for $(ENVIRONMENT)...$(NC)"
	@cd $(ENV_DIR) && \
	if command -v infracost >/dev/null 2>&1; then \
		terraform plan -var-file="terraform.tfvars" -out=tfplan-cost.tfplan && \
		infracost breakdown --path tfplan-cost.tfplan && \
		rm -f tfplan-cost.tfplan; \
	else \
		echo "$(RED)infracost not installed. Install with: brew install infracost$(NC)"; \
	fi