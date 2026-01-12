# VectraBank Azure Infrastructure Deployment Script

param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('dev', 'staging', 'prod')]
    [string]$Environment,
    
    [Parameter(Mandatory=$false)]
    [string]$Location = "eastus",
    
    [Parameter(Mandatory=$false)]
    [string]$SubscriptionId = "",
    
    [Parameter(Mandatory=$false)]
    [switch]$WhatIf
)

# Set error action preference
$ErrorActionPreference = "Stop"

# Function to log messages
function Write-Log {
    param([string]$Message, [string]$Level = "INFO")
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    Write-Host "[$timestamp] [$Level] $Message"
}

# Function to validate Azure CLI installation
function Test-AzureCli {
    try {
        $azVersion = az version --output json | ConvertFrom-Json
        Write-Log "Azure CLI version $($azVersion.'azure-cli') detected"
        return $true
    }
    catch {
        Write-Log "Azure CLI is not installed or not in PATH" "ERROR"
        return $false
    }
}

# Function to login to Azure
function Connect-Azure {
    param([string]$SubscriptionId)
    
    Write-Log "Connecting to Azure..."
    
    # Check if already logged in
    $account = az account show --output json 2>$null | ConvertFrom-Json
    if (-not $account) {
        Write-Log "Not logged in. Starting interactive login..."
        az login --output none
        if ($LASTEXITCODE -ne 0) {
            throw "Azure login failed"
        }
    }
    
    # Set subscription if specified
    if ($SubscriptionId) {
        Write-Log "Setting subscription to $SubscriptionId"
        az account set --subscription $SubscriptionId
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to set subscription"
        }
    }
    
    $currentAccount = az account show --output json | ConvertFrom-Json
    Write-Log "Connected to Azure as $($currentAccount.user.name) in subscription $($currentAccount.name)"
    
    return $currentAccount
}

# Function to validate Bicep installation
function Test-Bicep {
    try {
        $bicepVersion = az bicep version --output json | ConvertFrom-Json
        Write-Log "Bicep version $($bicepVersion.'bicep version') detected"
        return $true
    }
    catch {
        Write-Log "Bicep is not installed or not in PATH" "ERROR"
        Write-Log "Installing Bicep..."
        az bicep install
        if ($LASTEXITCODE -ne 0) {
            throw "Failed to install Bicep"
        }
        return $true
    }
}

# Function to deploy Bicep template
function Deploy-Bicep {
    param(
        [string]$Environment,
        [string]$Location,
        [string]$SubscriptionId,
        [switch]$WhatIf
    )
    
    $timestamp = Get-Date -Format "yyyyMMddHHmmss"
    $deploymentName = "vectrabank-$Environment-$timestamp"
    $resourceGroupName = "rg-vectrabank-$Location-$Environment"
    $parametersFile = "bicep/parameters.$Environment.json"
    
    Write-Log "Starting deployment: $deploymentName"
    Write-Log "Resource Group: $resourceGroupName"
    Write-Log "Location: $Location"
    Write-Log "Parameters file: $parametersFile"
    
    # Create resource group if it doesn't exist
    Write-Log "Checking/Creating resource group..."
    az group create --name $resourceGroupName --location $Location --tags "project=VectraBank" "environment=$Environment" --output none
    
    # Validate Bicep template
    Write-Log "Validating Bicep template..."
    az deployment group validate `
        --resource-group $resourceGroupName `
        --template-file "bicep/main.bicep" `
        --parameters $parametersFile `
        --parameters location=$Location environment=$Environment `
        --output json | ConvertFrom-Json
    
    if ($LASTEXITCODE -ne 0) {
        throw "Bicep template validation failed"
    }
    
    Write-Log "Template validation successful"
    
    if ($WhatIf) {
        Write-Log "Running What-If deployment..."
        az deployment group what-if `
            --name $deploymentName `
            --resource-group $resourceGroupName `
            --template-file "bicep/main.bicep" `
            --parameters $parametersFile `
            --parameters location=$Location environment=$Environment `
            --output json | ConvertFrom-Json
    }
    else {
        # Deploy the template
        Write-Log "Deploying infrastructure..."
        $deployment = az deployment group create `
            --name $deploymentName `
            --resource-group $resourceGroupName `
            --template-file "bicep/main.bicep" `
            --parameters $parametersFile `
            --parameters location=$Location environment=$Environment `
            --output json | ConvertFrom-Json
        
        if ($LASTEXITCODE -ne 0) {
            throw "Deployment failed"
        }
        
        Write-Log "Deployment completed successfully!"
        
        # Output deployment results
        Write-Log "Deployment Outputs:" "INFO"
        if ($deployment.properties.outputs) {
            foreach ($output in $deployment.properties.outputs.PSObject.Properties) {
                Write-Log "  $($output.Name): $($output.Value.value)" "INFO"
            }
        }
        
        return $deployment
    }
}

# Function to deploy Azure Policies
function Deploy-Policies {
    param([string]$Environment)
    
    Write-Log "Deploying Azure Policies..."
    
    # Deploy tagging policy
    Write-Log "Deploying tagging policy..."
    az deployment mg create `
        --location "eastus" `
        --template-file "policy-definitions/enforce-tagging.bicep" `
        --parameters environment=$Environment `
        --output none
    
    # Deploy network security policy
    Write-Log "Deploying network security policy..."
    az deployment mg create `
        --location "eastus" `
        --template-file "policy-definitions/secure-network-configuration.bicep" `
        --parameters environment=$Environment `
        --output none
    
    Write-Log "Azure Policies deployed successfully"
}

# Main execution
try {
    Write-Log "=========================================="
    Write-Log "VectraBank Azure Infrastructure Deployment"
    Write-Log "Environment: $Environment"
    Write-Log "Location: $Location"
    Write-Log "=========================================="
    
    # Validate prerequisites
    Write-Log "Validating prerequisites..."
    if (-not (Test-AzureCli)) {
        throw "Azure CLI is required"
    }
    
    if (-not (Test-Bicep)) {
        throw "Bicep installation failed"
    }
    
    # Connect to Azure
    $account = Connect-Azure -SubscriptionId $SubscriptionId
    
    # Deploy infrastructure
    $deployment = Deploy-Bicep -Environment $Environment -Location $Location -SubscriptionId $SubscriptionId -WhatIf:$WhatIf
    
    if (-not $WhatIf) {
        # Deploy policies
        Deploy-Policies -Environment $Environment
        
        # Generate deployment summary
        Write-Log "==========================================" "INFO"
        Write-Log "DEPLOYMENT SUMMARY" "INFO"
        Write-Log "==========================================" "INFO"
        Write-Log "Environment: $Environment" "INFO"
        Write-Log "Location: $Location" "INFO"
        Write-Log "Subscription: $($account.name)" "INFO"
        Write-Log "Resource Group: rg-vectrabank-$Location-$Environment" "INFO"
        Write-Log "Deployment Name: $($deployment.name)" "INFO"
        Write-Log "Status: $($deployment.properties.provisioningState)" "INFO"
        Write-Log "==========================================" "INFO"
        
        # Save deployment outputs to file
        $outputFile = "deployment-$Environment-$timestamp.json"
        $deployment | ConvertTo-Json -Depth 10 | Out-File $outputFile
        Write-Log "Deployment outputs saved to: $outputFile"
    }
    
    Write-Log "Deployment process completed successfully!" "SUCCESS"
}
catch {
    Write-Log "Deployment failed: $($_.Exception.Message)" "ERROR"
    Write-Log "Stack Trace: $($_.ScriptStackTrace)" "ERROR"
    exit 1
}