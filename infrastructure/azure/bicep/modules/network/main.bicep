param resourceGroupName string
param location string
param environment string
param vnetName string = 'vnet-vectrabank-${environment}'
param vnetAddressPrefix string = '10.0.0.0/16'

// Subnets configuration
param subnets array = [
  {
    name: 'snet-aks'
    addressPrefix: '10.0.0.0/22'
    serviceEndpoints: [
      'Microsoft.Sql'
      'Microsoft.Storage'
      'Microsoft.KeyVault'
      'Microsoft.ContainerRegistry'
    ]
  }
  {
    name: 'snet-databases'
    addressPrefix: '10.0.4.0/24'
    privateEndpointNetworkPolicies: 'Enabled'
  }
  {
    name: 'snet-private-endpoints'
    addressPrefix: '10.0.5.0/24'
    privateEndpointNetworkPolicies: 'Enabled'
  }
  {
    name: 'snet-management'
    addressPrefix: '10.0.6.0/24'
  }
]

// Network Security Groups
resource nsg 'Microsoft.Network/networkSecurityGroups@2023-05-01' = {
  name: 'nsg-vectrabank-${environment}'
  location: location
  properties: {
    securityRules: [
      {
        name: 'AllowAzureLoadBalancerInbound'
        properties: {
          protocol: '*'
          sourceAddressPrefix: 'AzureLoadBalancer'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
          access: 'Allow'
          priority: 100
          direction: 'Inbound'
        }
      }
      {
        name: 'DenyAllInbound'
        properties: {
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
          access: 'Deny'
          priority: 4096
          direction: 'Inbound'
        }
      }
    ]
  }
}

// Virtual Network
resource vnet 'Microsoft.Network/virtualNetworks@2023-05-01' = {
  name: vnetName
  location: location
  properties: {
    addressSpace: {
      addressPrefixes: [
        vnetAddressPrefix
      ]
    }
    subnets: [
      for subnet in subnets: {
        name: subnet.name
        properties: {
          addressPrefix: subnet.addressPrefix
          networkSecurityGroup: {
            id: nsg.id
          }
          serviceEndpoints: subnet.serviceEndpoints
          privateEndpointNetworkPolicies: subnet.privateEndpointNetworkPolicies
        }
      }
    ]
  }
}

// Private DNS Zones
resource privateDnsZoneKeyVault 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.vaultcore.azure.net'
  location: 'global'
}

resource privateDnsZoneCosmos 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.documents.azure.com'
  location: 'global'
}

resource privateDnsZoneServiceBus 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.servicebus.windows.net'
  location: 'global'
}

output vnetId string = vnet.id
output subnetIds object = {
  aks: vnet.properties.subnets[0].id
  databases: vnet.properties.subnets[1].id
  privateEndpoints: vnet.properties.subnets[2].id
}