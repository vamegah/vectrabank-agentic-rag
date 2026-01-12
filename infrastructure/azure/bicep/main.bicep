param location string = 'eastus'
param environment string = 'dev'
param tags object = {
  project: 'VectraBank'
  environment: environment
  costCenter: 'AI-001'
  managedBy: 'Bicep'
}

// Resource Group
module rg 'modules/resource-group/main.bicep' = {
  name: 'resourceGroup'
  params: {
    location: location
    tags: union(tags, {
      deployment: 'main'
    })
  }
}

// Networking
module network 'modules/network/main.bicep' = {
  name: 'network'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
  }
  dependsOn: [
    rg
  ]
}

// Key Vault
module keyVault 'modules/key-vault/main.bicep' = {
  name: 'keyVault'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
    subnetId: network.outputs.subnetIds.privateEndpoints
    aksPrincipalId: '' // Will be updated after AKS creation
    openAIPrincipalId: '' // Will be updated after OpenAI creation
  }
  dependsOn: [
    network
  ]
}

// AI Services
module aiServices 'modules/ai-services/main.bicep' = {
  name: 'aiServices'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
    keyVaultUri: keyVault.outputs.keyVaultUri
  }
  dependsOn: [
    keyVault
  ]
}

// Cosmos DB
module cosmosDb 'modules/cosmos-db/main.bicep' = {
  name: 'cosmosDb'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
    subnetId: network.outputs.subnetIds.databases
  }
  dependsOn: [
    network
  ]
}

// Service Bus
module serviceBus 'modules/service-bus/main.bicep' = {
  name: 'serviceBus'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
    subnetId: network.outputs.subnetIds.databases
  }
  dependsOn: [
    network
  ]
}

// Container Registry
module acr 'modules/container-registry/main.bicep' = {
  name: 'acr'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
    subnetId: network.outputs.subnetIds.privateEndpoints
  }
  dependsOn: [
    network
  ]
}

// AKS Cluster
module aks 'modules/aks/main.bicep' = {
  name: 'aks'
  params: {
    resourceGroupName: rg.outputs.resourceGroupName
    location: location
    environment: environment
    acrId: acr.outputs.acrId
    subnetId: network.outputs.subnetIds.aks
    workspaceId: '' // Add Log Analytics workspace ID
    appGatewayId: '' // Add Application Gateway ID
    keyVaultKeyId: '' // Add Key Vault Key ID
  }
  dependsOn: [
    acr
    network
  ]
}

// Update Key Vault with principal IDs
resource updateKeyVaultAccess 'Microsoft.KeyVault/vaults/accessPolicies@2023-07-01' = {
  parent: keyVault.outputs.keyVaultName
  name: 'add'
  properties: {
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: aks.outputs.aksPrincipalId
        permissions: {
          keys: [
            'get'
            'list'
            'unwrapKey'
            'wrapKey'
          ]
          secrets: [
            'get'
            'list'
          ]
        }
      }
    ]
  }
  dependsOn: [
    aks
  ]
}

// Output all endpoints and connection strings
output resourceGroupName string = rg.outputs.resourceGroupName
output aiSearchEndpoint string = aiServices.outputs.aiSearchEndpoint
output openAIEndpoint string = aiServices.outputs.openAIEndpoint
output cosmosEndpoint string = cosmosDb.outputs.cosmosEndpoint
output serviceBusEndpoint string = serviceBus.outputs.serviceBusEndpoint
output acrLoginServer string = acr.outputs.acrLoginServer
output aksName string = aks.outputs.aksName
output keyVaultUri string = keyVault.outputs.keyVaultUri