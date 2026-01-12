param policyName string = 'EnforceVectraBankTagging'
param policyDisplayName string = 'Enforce VectraBank Tagging Requirements'
param policyDescription string = 'Ensures all resources have required VectraBank tags'

resource taggingPolicy 'Microsoft.Authorization/policyDefinitions@2021-06-01' = {
  name: policyName
  properties: {
    displayName: policyDisplayName
    description: policyDescription
    mode: 'Indexed'
    metadata: {
      category: 'Tags'
      version: '1.0.0'
    }
    parameters: {
      tag1Name: {
        type: 'String'
        metadata: {
          displayName: 'First tag name'
          description: 'Name of the first required tag'
        }
        defaultValue: 'environment'
      }
      tag2Name: {
        type: 'String'
        metadata: {
          displayName: 'Second tag name'
          description: 'Name of the second required tag'
        }
        defaultValue: 'project'
      }
      tag3Name: {
        type: 'String'
        metadata: {
          displayName: 'Third tag name'
          description: 'Name of the third required tag'
        }
        defaultValue: 'costCenter'
      }
    }
    policyRule: {
      if: {
        field: 'type'
        notIn: [
          'Microsoft.Resources/subscriptions'
          'Microsoft.Resources/resourceGroups'
        ]
      }
      then: {
        effect: 'deny'
        details: {
          details: [
            {
              field: "[concat('tags[', parameters('tag1Name'), ']')]"
              exists: 'false'
            }
            {
              field: "[concat('tags[', parameters('tag2Name'), ']')]"
              exists: 'false'
            }
            {
              field: "[concat('tags[', parameters('tag3Name'), ']')]"
              exists: 'false'
            }
          ]
        }
      }
    }
  }
}

resource policyAssignment 'Microsoft.Authorization/policyAssignments@2021-06-01' = {
  name: 'AssignVectraBankTagging'
  properties: {
    displayName: 'Assign VectraBank Tagging Policy'
    description: 'Assignment of VectraBank tagging policy'
    policyDefinitionId: taggingPolicy.id
    scope: subscriptionResourceId('Microsoft.Resources/resourceGroups', resourceGroup().name)
    parameters: {
      tag1Name: {
        value: 'environment'
      }
      tag2Name: {
        value: 'project'
      }
      tag3Name: {
        value: 'costCenter'
      }
    }
  }
}