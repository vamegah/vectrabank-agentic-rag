#!/usr/bin/env pwsh
# .azure/deploy.ps1

param(
    [Parameter(Mandatory=$true)]
    [string]$Environment,
    
    [Parameter(Mandatory=$false)]
    [string]$Location = "eastus",
    
    [Parameter(Mandatory=$false)]
    [string]$ResourceGroup = "rg-vectrabank-$Environment",
    
    [Parameter(Mandatory=$false)]
    [switch]$WhatIf,
    
    [Parameter(Mandatory=$false)]
    [switch]$ValidateOnly
)

# Import required modules
Import-Module Az
Import-Module Az.KeyVault
Import-Module Az.Resources

# Check if logged in
$context = Get-AzContext
if (-not $context) {
    Connect-AzAccount
}

# Set subscription if needed
$subscriptionId = "YOUR_SUBSCRIPTION_ID"
if ($context.Subscription.Id -ne $subscriptionId) {
    Set-AzContext -Subscription $subscriptionId
}

# Create resource group if it doesn't exist
$rg = Get-AzResourceGroup -Name $ResourceGroup -ErrorAction SilentlyContinue
if (-not $rg) {
    Write-Host "Creating resource group: $ResourceGroup" -ForegroundColor Green
    New-AzResourceGroup -Name $ResourceGroup -Location $Location -Tag @{
        application = "VectraBank"
        environment = $Environment
    }
}

# Deploy policies
Write-Host "Deploying Azure Policies..." -ForegroundColor Green
$policies = @(
    "$PSScriptRoot/policies/security-policies.json",
    "$PSScriptRoot/policies/compliance-policies.json",
    "$PSScriptRoot/policies/tagging-policy.json",
    "$PSScriptRoot/policies/cost-policy.json"
)

foreach ($policy in $policies) {
    $policyName = [System.IO.Path]::GetFileNameWithoutExtension($policy)
    $policyDef = Get-AzPolicyDefinition -Name $policyName -ErrorAction SilentlyContinue
    
    if (-not $policyDef) {
        Write-Host "Creating policy definition: $policyName" -ForegroundColor Yellow
        New-AzPolicyDefinition -Name $policyName `
            -Policy $policy `
            -Mode Indexed `
            -DisplayName $policyName
    }
    
    # Assign policy to resource group
    $assignment = Get-AzPolicyAssignment -Name "$policyName-Assignment" -Scope $rg.ResourceId -ErrorAction SilentlyContinue
    if (-not $assignment) {
        Write-Host "Assigning policy: $policyName" -ForegroundColor Yellow
        New-AzPolicyAssignment -Name "$policyName-Assignment" `
            -Scope $rg.ResourceId `
            -PolicyDefinition (Get-AzPolicyDefinition -Name $policyName)
    }
}

# Deploy networking
Write-Host "Deploying networking resources..." -ForegroundColor Green
$networkingParams = @{
    environment = $Environment
    location = $Location
}

New-AzResourceGroupDeployment `
    -ResourceGroupName $ResourceGroup `
    -TemplateFile "$PSScriptRoot/templates/networking.bicep" `
    -TemplateParameterObject $networkingParams `
    -WhatIf:$WhatIf `
    -ValidateOnly:$ValidateOnly

# Deploy main infrastructure
Write-Host "Deploying main infrastructure..." -ForegroundColor Green
$mainParams = @{
    environment = $Environment
    location = $Location
}

$deployment = New-AzResourceGroupDeployment `
    -ResourceGroupName $ResourceGroup `
    -TemplateFile "$PSScriptRoot/templates/main.bicep" `
    -TemplateParameterObject $mainParams `
    -WhatIf:$WhatIf `
    -ValidateOnly:$ValidateOnly `
    -DeploymentDebugLogLevel All

if (-not $ValidateOnly -and -not $WhatIf) {
    # Store outputs in Key Vault
    $keyVaultName = $deployment.Outputs.keyVaultUri.Value.Split('/')[-1]
    
    $secrets = @{
        "AiSearch-Endpoint" = $deployment.Outputs.aiSearchEndpoint.Value
        "CosmosDB-Endpoint" = $deployment.Outputs.cosmosEndpoint.Value
        "ServiceBus-Endpoint" = $deployment.Outputs.serviceBusEndpoint.Value
        "AppInsights-ConnectionString" = $deployment.Outputs.appInsightsConnectionString.Value
        "ContainerApp-Url" = $deployment.Outputs.containerAppUrl.Value
    }
    
    foreach ($secret in $secrets.GetEnumerator()) {
        Set-AzKeyVaultSecret `
            -VaultName $keyVaultName `
            -Name $secret.Key `
            -SecretValue (ConvertTo-SecureString $secret.Value -AsPlainText -Force)
    }
    
    Write-Host "Deployment completed successfully!" -ForegroundColor Green
    Write-Host "Outputs stored in Key Vault: $($deployment.Outputs.keyVaultUri.Value)" -ForegroundColor Yellow
}

# Deploy monitoring
Write-Host "Deploying monitoring resources..." -ForegroundColor Green
$monitoringParams = @{
    environment = $Environment
    location = $Location
}

New-AzResourceGroupDeployment `
    -ResourceGroupName $ResourceGroup `
    -TemplateFile "$PSScriptRoot/templates/monitoring.bicep" `
    -TemplateParameterObject $monitoringParams `
    -WhatIf:$WhatIf `
    -ValidateOnly:$ValidateOnly

Write-Host "All deployments completed!" -ForegroundColor Green