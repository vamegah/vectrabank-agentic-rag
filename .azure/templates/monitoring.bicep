// .azure/templates/monitoring.bicep
param location string = resourceGroup().location
param environment string = 'dev'
param appName string = 'vectrabank'

var dashboardName = 'dashboard-${appName}-${environment}'
var actionGroupName = 'ag-${appName}-${environment}'

// Dashboard
resource dashboard 'Microsoft.Portal/dashboards@2020-09-01-preview' = {
  name: dashboardName
  location: location
  properties: {
    lenses: {
      '0': {
        order: 0
        parts: [
          {
            position: {
              x: 0
              y: 0
              rowSpan: 4
              colSpan: 6
            }
            metadata: {
              inputs: [
                {
                  name: 'resourceId'
                  value: appInsights.id
                }
              ]
              type: 'Extension/AppInsightsExtension/PartType/OverallResourceMetricsBladePart'
            }
          }
          {
            position: {
              x: 6
              y: 0
              rowSpan: 4
              colSpan: 6
            }
            metadata: {
              inputs: [
                {
                  name: 'query'
                  value: 'requests\n| summarize count() by name, success\n| render barchart'
                }
                {
                  name: 'title'
                  value: 'Request Success Rate'
                }
              ]
              type: 'Extension/Microsoft_OperationsManagementSuite_Workspace/PartType/LogsDashboardPart'
              settings: {
                queryQueries: {
                  'a-query': {
                    query: 'requests\n| summarize count() by name, success'
                    id: 'a-query'
                    headers: []
                    api: {}
                  }
                }
                visibleQueryTitles: [
                  'a-query'
                ]
              }
            }
          }
        ]
      }
    }
  }
}

// Action Group for Alerts
resource actionGroup 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: actionGroupName
  location: 'global'
  properties: {
    groupShortName: 'VectraAlerts'
    enabled: true
    emailReceivers: [
      {
        name: 'DevOpsTeam'
        emailAddress: 'devops@vectrabank.com'
        useCommonAlertSchema: true
      }
      {
        name: 'AITeam'
        emailAddress: 'ai-team@vectrabank.com'
        useCommonAlertSchema: true
      }
    ]
    smsReceivers: [
      {
        name: 'OnCallEngineer'
        countryCode: '1'
        phoneNumber: '5551234567'
      }
    ]
    webhookReceivers: [
      {
        name: 'TeamsWebhook'
        serviceUri: 'https://outlook.office.com/webhook/...'
        useCommonAlertSchema: true
      }
    ]
  }
}

// Metric Alerts
resource highErrorRateAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-high-error-rate-${environment}'
  location: 'global'
  properties: {
    description: 'Alert when error rate exceeds 5%'
    severity: 2
    enabled: true
    scopes: [
      appInsights.id
    ]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          criterionType: 'StaticThresholdCriterion'
          name: 'HighErrorRate'
          metricName: 'requests/failed'
          metricNamespace: 'microsoft.insights/components'
          timeAggregation: 'Average'
          operator: 'GreaterThan'
          threshold: 5
          dimensions: []
        }
      ]
    }
    autoMitigate: true
    actions: [
      {
        actionGroupId: actionGroup.id
        webhookProperties: {
          environment: environment
        }
      }
    ]
  }
}

resource highLatencyAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'alert-high-latency-${environment}'
  location: 'global'
  properties: {
    description: 'Alert when response time exceeds 5 seconds'
    severity: 3
    enabled: true
    scopes: [
      containerApp.id
    ]
    evaluationFrequency: 'PT5M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          criterionType: 'StaticThresholdCriterion'
          name: 'HighLatency'
          metricName: 'httpRequestDuration'
          metricNamespace: 'Microsoft.App/containerApps'
          timeAggregation: 'Average'
          operator: 'GreaterThan'
          threshold: 5000 // 5 seconds in milliseconds
        }
      ]
    }
    actions: [
      {
        actionGroupId: actionGroup.id
      }
    ]
  }
}

// Log Search Alert
resource agentFailureAlert 'Microsoft.Insights/scheduledQueryRules@2023-03-15-preview' = {
  name: 'alert-agent-failures-${environment}'
  location: location
  properties: {
    description: 'Alert when agent failures detected in logs'
    enabled: true
    source: {
      query: '''
        AppTraces
        | where Message contains "AgentError" or SeverityLevel >= 3
        | summarize count() by bin(TimeGenerated, 5m)
        | where count_ > 10
      '''
      dataSourceId: logAnalytics.id
      queryType: 'ResultCount'
    }
    schedule: {
      frequencyInMinutes: 5
      timeWindowInMinutes: 5
    }
    action: {
      odata.type: 'Microsoft.WindowsAzure.Management.Monitoring.Alerts.Models.Microsoft.AppInsights.Nexus.DataContracts.Resources.ScheduledQueryRules.AlertingAction'
      severity: '2'
      aznsAction: {
        actionGroup: [
          actionGroup.id
        ]
        emailSubject: 'Agent Failure Alert'
      }
      trigger: {
        thresholdOperator: 'GreaterThan'
        threshold: 0
      }
    }
  }
}