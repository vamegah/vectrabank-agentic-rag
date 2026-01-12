param resourceGroupName string
param location string
param environment string
param acrId string
param subnetId string
param nodeCount int = (environment == 'prod') ? 3 : 2
param vmSize string = (environment == 'prod') ? 'Standard_D8s_v4' : 'Standard_D4s_v4'

resource aks 'Microsoft.ContainerService/managedClusters@2023-05-01' = {
  name: 'aks-vectrabank-${environment}'
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    dnsPrefix: 'aks-vectrabank-${environment}'
    kubernetesVersion: '1.27'
    disableLocalAccounts: true
    enableRBAC: true
    
    agentPoolProfiles: [
      {
        name: 'agentpool'
        count: nodeCount
        vmSize: vmSize
        osType: 'Linux'
        osDiskSizeGB: 128
        type: 'VirtualMachineScaleSets'
        mode: 'System'
        enableAutoScaling: true
        minCount: 2
        maxCount: (environment == 'prod') ? 10 : 5
        maxPods: 50
        vnetSubnetID: subnetId
        nodeLabels: {
          workload: 'ai-agents'
          environment: environment
        }
        nodeTaints: []
      }
      {
        name: 'gpuagentpool'
        count: (environment == 'prod') ? 1 : 0
        vmSize: 'Standard_NC6s_v3'
        osType: 'Linux'
        osDiskSizeGB: 256
        type: 'VirtualMachineScaleSets'
        mode: 'User'
        enableAutoScaling: true
        minCount: 0
        maxCount: (environment == 'prod') ? 3 : 1
        maxPods: 30
        vnetSubnetID: subnetId
        nodeLabels: {
          workload: 'ai-inference'
          accelerator: 'gpu'
          environment: environment
        }
        nodeTaints: [
          'nvidia.com/gpu=true:NoSchedule'
        ]
      }
    ]
    
    networkProfile: {
      networkPlugin: 'azure'
      networkPolicy: 'calico'
      serviceCidr: '10.10.0.0/16'
      dnsServiceIP: '10.10.0.10'
      dockerBridgeCidr: '172.17.0.1/16'
    }
    
    autoScalerProfile: {
      balance-similar-node-groups: 'true'
      expander: 'least-waste'
      max-empty-bulk-delete: '10'
      max-graceful-termination-sec: '600'
      max-node-provision-time: '15m'
      max-total-unready-percentage: '45'
      new-pod-scale-up-delay: '0s'
      ok-total-unready-count: '3'
      scale-down-delay-after-add: '10m'
      scale-down-delay-after-delete: '20s'
      scale-down-delay-after-failure: '3m'
      scale-down-unneeded-time: '10m'
      scale-down-unready-time: '20m'
      scale-down-utilization-threshold: '0.5'
      skip-nodes-with-local-storage: 'false'
      skip-nodes-with-system-pods: 'false'
    }
    
    addonProfiles: {
      azurepolicy: {
        enabled: true
      }
      httpApplicationRouting: {
        enabled: false
      }
      omsagent: {
        enabled: true
        config: {
          logAnalyticsWorkspaceResourceID: workspaceId
        }
      }
      ingressApplicationGateway: {
        enabled: true
        config: {
          applicationGatewayId: appGatewayId
        }
      }
    }
    
    securityProfile: {
      azureKeyVaultKms: {
        enabled: true
        keyId: keyVaultKeyId
        keyVaultNetworkAccess: 'Private'
      }
    }
  }
}

// Grant AKS pull access to ACR
resource acrPullRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: acrId
  name: guid(acrId, aks.identity.principalId, 'AcrPull')
  properties: {
    principalId: aks.identity.principalId
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '7f951dda-4ed3-4680-a7ca-43fe172d538d') // AcrPull
    principalType: 'ServicePrincipal'
  }
}

output aksName string = aks.name
output aksFqdn string = aks.properties.fqdn
output aksPrincipalId string = aks.identity.principalId