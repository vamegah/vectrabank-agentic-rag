param policyName string = 'SecureVectraBankNetwork'
param policyDisplayName string = 'Secure VectraBank Network Configuration'
param policyDescription string = 'Ensures VectraBank resources follow secure networking practices'

resource networkPolicy 'Microsoft.Authorization/policyDefinitions@2021-06-01' = {
  name: policyName
  properties: {
    displayName: policyDisplayName
    description: policyDescription
    mode: 'Indexed'
    metadata: {
      category: 'Network'
      version: '1.0.0'
    }
    policyRule: {
      if: {
        anyOf: [
          {
            field: 'type'
            equals: 'Microsoft.KeyVault/vaults'
          }
          {
            field: 'type'
            equals: 'Microsoft.CognitiveServices/accounts'
          }
          {
            field: 'type'
            equals: 'Microsoft.ContainerRegistry/registries'
          }
        ]
      }
      then: {
        effect: 'audit'
        details: {
          type: 'Microsoft.Network/privateEndpoints'
          existenceCondition: {
            field: 'Microsoft.Network/privateEndpoints/privateLinkServiceConnections[*].privateLinkServiceId'
            equals: '[field('id')]'
          }
        }
      }
    }
  }
}