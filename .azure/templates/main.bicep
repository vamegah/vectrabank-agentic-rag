// .azure/templates/main.bicep
param location string = resourceGroup().location
param environment string = 'dev'
param appName string = 'vectrabank'
param tags object = {
  application: 'VectraBank'
  environment: environment
  department: 'AI-Banking'
}

// Generate unique names
var uniqueAppName = '${appName}-${environment}-${uniqueString(resourceGroup().id)}'
var aiSearchName = 'ais-${uniqueAppName}'
var cosmosDbName = 'cosmos-${uniqueAppName}'
var serviceBusName = 'sb-${uniqueAppName}'
var keyVaultName = 'kv-${uniqueAppName}'
var containerAppName = 'ca-${uniqueAppName}'
var logAnalyticsName = 'log-${uniqueAppName}'
var appInsightsName = 'ai-${uniqueAppName}'

// Environment-specific configurations
var config = {
  dev: {
    sku: 'Basic'
    tier: 'Development'
    nodeCount: 1
    enablePublicAccess: false
    retentionDays: 7
  }
  staging: {
    sku: 'Standard'
    tier: 'Staging'
    nodeCount: 2
    enablePublicAccess: true
    retentionDays: 30
  }
  prod: {
    sku: 'Premium'
    tier: 'Production'
    nodeCount: 3
    enablePublicAccess: true
    retentionDays: 90
  }
}

var envConfig = config[environment]

// Resource Group
resource rg 'Microsoft.Resources/resourceGroups@2021-04-01' existing = {
  name: resourceGroup().name
}

// Log Analytics Workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: logAnalyticsName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: envConfig.retentionDays
    features: {
      searchVersion: 1
    }
  }
}

// Application Insights
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: appInsightsName
  location: location
  tags: tags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
  }
}

// Key Vault
resource keyVault 'Microsoft.KeyVault/vaults@2023-02-01' = {
  name: keyVaultName
  location: location
  tags: tags
  properties: {
    sku: {
      family: 'A'
      name: 'standard'
    }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
    enablePurgeProtection: true
    networkAcls: {
      defaultAction: 'Deny'
      bypass: 'AzureServices'
      ipRules: []
      virtualNetworkRules: []
    }
  }
}

// Store secrets in Key Vault
resource openaiApiKey 'Microsoft.KeyVault/vaults/secrets@2023-02-01' = {
  name: 'OpenAI-ApiKey'
  properties: {
    value: listKeys('OpenAI', subscription().subscriptionId).key1
  }
  parent: keyVault
}

resource cosmosConnectionString 'Microsoft.KeyVault/vaults/secrets@2023-02-01' = {
  name: 'CosmosDB-ConnectionString'
  properties: {
    value: 'Placeholder - will be set after Cosmos DB creation'
  }
  parent: keyVault
}

// Azure AI Search
resource aiSearch 'Microsoft.Search/searchServices@2023-11-01' = {
  name: aiSearchName
  location: location
  tags: tags
  sku: {
    name: envConfig.sku
  }
  properties: {
    replicaCount: envConfig.nodeCount
    partitionCount: 1
    hostingMode: 'default'
    publicNetworkAccess: envConfig.enablePublicAccess ? 'Enabled' : 'Disabled'
  }
}

// Azure Cosmos DB
resource cosmosDb 'Microsoft.DocumentDB/databaseAccounts@2023-11-15' = {
  name: cosmosDbName
  location: location
  tags: tags
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    locations: [
      {
        locationName: location
        failoverPriority: 0
        isZoneRedundant: false
      }
    ]
    consistencyPolicy: {
      defaultConsistencyLevel: 'Session'
    }
    capabilities: [
      {
        name: 'EnableServerless'
      }
    ]
    enableFreeTier: environment == 'dev' ? true : false
    publicNetworkAccess: envConfig.enablePublicAccess ? 'Enabled' : 'Disabled'
  }
}

// Create database and containers
resource cosmosDatabase 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2023-11-15' = {
  name: '${cosmosDb.name}/agent-states'
  properties: {
    resource: {
      id: 'VectraBankDB'
    }
    options: {
      throughput: environment == 'prod' ? 1000 : 400
    }
  }
}

resource agentStatesContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2023-11-15' = {
  name: '${cosmosDatabase.name}/agent-states-container'
  properties: {
    resource: {
      id: 'AgentStates'
      partitionKey: {
        paths: [
          '/conversationId'
        ]
        kind: 'Hash'
      }
      indexingPolicy: {
        automatic: true
        indexingMode: 'consistent'
        includedPaths: [
          {
            path: '/*'
          }
        ]
      }
    }
  }
}

resource conversationHistoryContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2023-11-15' = {
  name: '${cosmosDatabase.name}/conversation-history'
  properties: {
    resource: {
      id: 'ConversationHistory'
      partitionKey: {
        paths: [
          '/customerId'
        ]
        kind: 'Hash'
      }
      ttl: envConfig.retentionDays * 86400 // Convert days to seconds
    }
  }
}

// Azure Service Bus
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: serviceBusName
  location: location
  tags: tags
  sku: {
    name: envConfig.sku == 'Premium' ? 'Premium' : 'Standard'
    tier: envConfig.sku == 'Premium' ? 'Premium' : 'Standard'
  }
  properties: {
    zoneRedundant: environment == 'prod'
  }
}

// Service Bus Queues
resource agentQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  name: '${serviceBus.name}/agent-messages'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: true
  }
}

resource eventQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  name: '${serviceBus.name}/system-events'
  properties: {
    maxSizeInMegabytes: 512
    defaultMessageTimeToLive: 'P30D'
    deadLetteringOnMessageExpiration: true
  }
}

// Container App Environment
resource containerAppEnv 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: 'cae-${uniqueAppName}'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
    zoneRedundant: environment == 'prod'
  }
}

// Container App
resource containerApp 'Microsoft.App/containerApps@2023-05-01' = {
  name: containerAppName
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    managedEnvironmentId: containerAppEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 8000
        traffic: [
          {
            weight: 100
            latestRevision: true
          }
        ]
      }
      registries: [
        {
          server: '${acrName}.azurecr.io'
          username: '${acrName}'
          passwordSecretRef: 'acr-password'
        }
      ]
      secrets: [
        {
          name: 'acr-password'
          value: listCredentials(containerRegistry.id).passwords[0].value
        }
      ]
    }
    template: {
      containers: [
        {
          name: 'vectrabank-agentic'
          image: '${acrName}.azurecr.io/vectrabank/agentic-system:latest'
          resources: {
            cpu: environment == 'prod' ? 2 : 1
            memory: environment == 'prod' ? '4Gi' : '2Gi'
          }
          env: [
            {
              name: 'ENVIRONMENT'
              value: environment
            }
            {
              name: 'APPINSIGHTS_INSTRUMENTATIONKEY'
              value: appInsights.properties.InstrumentationKey
            }
            {
              name: 'AZURE_AI_SEARCH_ENDPOINT'
              value: aiSearch.properties.searchEndpoint
            }
            {
              name: 'AZURE_COSMOS_ENDPOINT'
              value: cosmosDb.properties.documentEndpoint
            }
            {
              name: 'SERVICE_BUS_ENDPOINT'
              value: '${serviceBus.name}.servicebus.windows.net'
            }
          ]
          probes: [
            {
              type: 'Liveness'
              httpGet: {
                path: '/health'
                port: 8000
              }
              initialDelaySeconds: 10
              periodSeconds: 5
            }
            {
              type: 'Readiness'
              httpGet: {
                path: '/ready'
                port: 8000
              }
              initialDelaySeconds: 5
              periodSeconds: 5
            }
          ]
        }
      ]
      scale: {
        minReplicas: envConfig.nodeCount
        maxReplicas: environment == 'prod' ? 10 : 5
        rules: [
          {
            name: 'http-rule'
            custom: {
              type: 'http'
              metadata: {
                concurrentRequests: '100'
              }
            }
          }
        ]
      }
    }
  }
}

// Role Assignments
resource keyVaultSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, containerApp.id, 'KeyVaultSecretsUser')
  scope: keyVault
  properties: {
    principalId: containerApp.identity.principalId
    roleDefinitionId: '/subscriptions/${subscription().subscriptionId}/providers/Microsoft.Authorization/roleDefinitions/4633458b-17de-408a-b874-0445c86b69e6' // Key Vault Secrets User
  }
}

// Outputs
output aiSearchEndpoint string = aiSearch.properties.searchEndpoint
output cosmosEndpoint string = cosmosDb.properties.documentEndpoint
output serviceBusEndpoint string = '${serviceBus.name}.servicebus.windows.net'
output containerAppUrl string = containerApp.properties.configuration.ingress.fqdn
output appInsightsConnectionString string = appInsights.properties.ConnectionString
output keyVaultUri string = keyVault.properties.vaultUri