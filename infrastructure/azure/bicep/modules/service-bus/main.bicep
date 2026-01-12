param resourceGroupName string
param location string
param environment string
param subnetId string

resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: 'sb-vectrabank-${environment}'
  location: location
  sku: {
    name: (environment == 'prod') ? 'Premium' : 'Standard'
    tier: (environment == 'prod') ? 'Premium' : 'Standard'
  }
  properties: {
    zoneRedundant: (environment == 'prod')
    disableLocalAuth: true
    publicNetworkAccess: 'Disabled'
    minimumTlsVersion: '1.2'
  }
  identity: {
    type: 'SystemAssigned'
  }
}

// Topics for different agent communication types
resource agentEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'agent-events'
  properties: {
    defaultMessageTimeToLive: 'P14D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enableBatchedOperations: true
    supportOrdering: true
  }
}

// Subscriptions for different agent types
resource customerServiceSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: agentEventsTopic
  name: 'customer-service-agents'
  properties: {
    lockDuration: 'PT1M'
    requiresSession: true
    defaultMessageTimeToLive: 'P1D'
    maxDeliveryCount: 10
    enableBatchedOperations: true
    status: 'Active'
    forwardDeadLetteredMessagesTo: 'dead-letter'
  }
}

resource orchestrationSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: agentEventsTopic
  name: 'orchestration-agents'
  properties: {
    lockDuration: 'PT30S'
    requiresSession: true
    defaultMessageTimeToLive: 'PT1H'
    maxDeliveryCount: 5
    enableBatchedOperations: true
    status: 'Active'
  }
}

output serviceBusEndpoint string = serviceBus.properties.serviceBusEndpoint
output primaryConnectionString string = listKeys(serviceBus.id, serviceBus.apiVersion, 'RootManageSharedAccessKey').primaryConnectionString