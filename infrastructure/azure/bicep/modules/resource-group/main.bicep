@description('The location for the resource group')
param location string = resourceGroup().location

@description('Tags for the resource group')
param tags object = {
  environment: 'dev'
  application: 'vectrabank'
  costCenter: 'AI-001'
  managedBy: 'IaC'
}

resource rg 'Microsoft.Resources/resourceGroups@2021-04-01' = {
  name: 'rg-vectrabank-${location}-${tags.environment}'
  location: location
  tags: tags
}

output resourceGroupName string = rg.name
output resourceGroupId string = rg.id
output location string = rg.location