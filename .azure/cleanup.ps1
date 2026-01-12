#!/usr/bin/env pwsh
# .azure/cleanup.ps1

param(
    [Parameter(Mandatory=$true)]
    [string]$Environment,
    
    [Parameter(Mandatory=$false)]
    [string]$ResourceGroup = "rg-vectrabank-$Environment",
    
    [Parameter(Mandatory=$false)]
    [switch]$WhatIf
)

# Confirm deletion
$confirmation = Read-Host "Are you sure you want to delete resource group '$ResourceGroup'? This cannot be undone. Type 'yes' to confirm"
if ($confirmation -ne 'yes') {
    Write-Host "Aborted." -ForegroundColor Red
    exit
}

# Remove resource group
Remove-AzResourceGroup -Name $ResourceGroup -Force -WhatIf:$WhatIf

if (-not $WhatIf) {
    # Remove policy assignments
    $assignments = Get-AzPolicyAssignment -Scope "/subscriptions/$(Get-AzContext).Subscription.Id/resourceGroups/$ResourceGroup"
    foreach ($assignment in $assignments) {
        Remove-AzPolicyAssignment -Name $assignment.Name -Scope $assignment.Properties.Scope -WhatIf:$WhatIf
    }
    
    Write-Host "Cleanup completed!" -ForegroundColor Green
}