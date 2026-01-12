param resourceGroupName string
param location string
param environment string
param openAISku string = (environment == 'prod') ? 'S0' : 'S0'
param cognitiveServicesSku string = 'S0'

// Azure OpenAI
resource openAI 'Microsoft.CognitiveServices/accounts@2023-05-01' = {
  name: 'oai-vectrabank-${environment}'
  location: location
  sku: {
    name: openAISku
  }
  kind: 'OpenAI'
  properties: {
    customSubDomainName: 'oai-vectrabank-${environment}'
    publicNetworkAccess: 'Disabled'
    networkAcls: {
      defaultAction: 'Deny'
      virtualNetworkRules: []
      ipRules: []
    }
    encryption: {
      keySource: 'Microsoft.KeyVault'
      keyVaultProperties: {
        keyVaultUri: keyVaultUri
        keyName: 'openai-encryption-key'
        keyVersion: ''
      }
    }
  }
  identity: {
    type: 'SystemAssigned'
  }
}

// Deploy OpenAI models
resource gpt4Deployment 'Microsoft.CognitiveServices/accounts/deployments@2023-05-01' = {
  parent: openAI
  name: 'gpt-4'
  properties: {
    model: {
      format: 'OpenAI'
      name: 'gpt-4'
      version: '0613'
    }
    scaleSettings: {
      scaleType: 'Standard'
    }
  }
}

resource embeddingDeployment 'Microsoft.CognitiveServices/accounts/deployments@2023-05-01' = {
  parent: openAI
  name: 'text-embedding-ada-002'
  properties: {
    model: {
      format: 'OpenAI'
      name: 'text-embedding-ada-002'
      version: '2'
    }
    scaleSettings: {
      scaleType: 'Standard'
    }
  }
}

// Azure AI Search
resource aiSearch 'Microsoft.Search/searchServices@2023-11-01' = {
  name: 'ais-vectrabank-${environment}'
  location: location
  sku: {
    name: (environment == 'prod') ? 'standard3' : 'basic'
  }
  properties: {
    hostingMode: (environment == 'prod') ? 'default' : 'default'
    partitionCount: (environment == 'prod') ? 3 : 1
    replicaCount: (environment == 'prod') ? 3 : 1
    publicNetworkAccess: 'Disabled'
    networkRuleSet: {
      ipRules: []
    }
    encryptionWithCmk: {
      encryptionComplianceStatus: 'Compliant'
    }
  }
  identity: {
    type: 'SystemAssigned'
  }
}

output openAIEndpoint string = openAI.properties.endpoint
output openAIKey string = listKeys(openAI.id, openAI.apiVersion).key1
output aiSearchEndpoint string = aiSearch.properties.searchEndpoint
output aiSearchAdminKey string = listAdminKeys(aiSearch.id, aiSearch.apiVersion).primaryKey