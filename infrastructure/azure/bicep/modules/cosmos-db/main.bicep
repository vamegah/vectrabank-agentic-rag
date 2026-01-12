param resourceGroupName string
param location string
param environment string
param subnetId string

resource cosmosDb 'Microsoft.DocumentDB/databaseAccounts@2023-04-15' = {
  name: 'cosmos-vectrabank-${environment}'
  location: location
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    consistencyPolicy: {
      defaultConsistencyLevel: 'Session'
      maxStalenessPrefix: 100
      maxIntervalInSeconds: 5
    }
    locations: [
      {
        locationName: location
        failoverPriority: 0
        isZoneRedundant: (environment == 'prod')
      }
    ]
    cors: []
    capabilities: [
      {
        name: 'EnableMongo'
      }
    ]
    virtualNetworkRules: [
      {
        id: subnetId
        ignoreMissingVNetServiceEndpoint: false
      }
    ]
    publicNetworkAccess: 'Disabled'
    enableFreeTier: false
    apiProperties: {
      serverVersion: '4.2'
    }
    backupPolicy: {
      type: 'Periodic'
      periodicModeProperties: {
        backupIntervalInMinutes: 240
        backupRetentionIntervalInHours: 8
      }
    }
    diagnosticLogSettings: {
      enableFullTextQuery: true
    }
  }
  identity: {
    type: 'SystemAssigned'
  }
}

// Create databases and containers
resource agentStateDb 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2023-04-15' = {
  parent: cosmosDb
  name: 'agent-state'
  properties: {
    resource: {
      id: 'agent-state'
    }
    options: {
      throughput: (environment == 'prod') ? 1000 : 400
    }
  }
}

resource agentStateContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2023-04-15' = {
  parent: agentStateDb
  name: 'conversations'
  properties: {
    resource: {
      id: 'conversations'
      partitionKey: {
        paths: [
          '/customerId'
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
        excludedPaths: [
          {
            path: '/_etag/?'
          }
        ]
      }
      uniqueKeyPolicy: {
        uniqueKeys: [
          {
            paths: [
              '/conversationId'
            ]
          }
        ]
      }
    }
  }
}

output cosmosEndpoint string = cosmosDb.properties.documentEndpoint
output cosmosConnectionString string = listConnectionStrings(cosmosDb.id, cosmosDb.apiVersion).connectionStrings[0].connectionString