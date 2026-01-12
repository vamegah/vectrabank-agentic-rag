# Generate ARM templates from Bicep files

param(
    [string]$OutputDirectory = "arm-templates/generated",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"

# Create output directory
if (Test-Path $OutputDirectory -PathType Container) {
    if ($Clean) {
        Write-Host "Cleaning output directory: $OutputDirectory"
        Remove-Item "$OutputDirectory\*" -Recurse -Force
    }
} else {
    New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
}

# Get all Bicep files
$bicepFiles = Get-ChildItem -Path "bicep" -Filter "*.bicep" -Recurse

foreach ($file in $bicepFiles) {
    $relativePath = $file.FullName.Substring((Get-Location).Path.Length + 1)
    $outputFile = Join-Path $OutputDirectory ($relativePath -replace '\.bicep$', '.json')
    
    # Create directory structure
    $outputDir = Split-Path $outputFile -Parent
    if (!(Test-Path $outputDir)) {
        New-Item -ItemType Directory -Path $outputDir -Force | Out-Null
    }
    
    Write-Host "Generating ARM template for: $relativePath"
    
    # Generate ARM template
    az bicep build --file $file.FullName --outfile $outputFile
    
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Failed to generate ARM template for: $relativePath"
        continue
    }
    
    # Format JSON for readability
    $json = Get-Content $outputFile -Raw | ConvertFrom-Json
    $json | ConvertTo-Json -Depth 20 | Set-Content $outputFile
}

Write-Host "ARM templates generated in: $OutputDirectory"