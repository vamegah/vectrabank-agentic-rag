
## Step 7: Operations Runbooks (`docs/operations/README.md`)

```markdown
# VectraBank Operations Runbooks

## Table of Contents
1. [Incident Response](#incident-response)
2. [Daily Operations](#daily-operations)
3. [Performance Tuning](#performance-tuning)
4. [Security Operations](#security-operations)
5. [Database Operations](#database-operations)
6. [Agent Management](#agent-management)
7. [Backup and Recovery](#backup-and-recovery)
8. [Capacity Planning](#capacity-planning)

## Incident Response

### 1.1 Incident Severity Levels

| Level | Description | Response Time | Escalation |
|-------|-------------|---------------|------------|
| SEV-1 | Critical - System Down | 15 minutes | Director+ |
| SEV-2 | High - Major Impact | 30 minutes | Manager+ |
| SEV-3 | Medium - Limited Impact | 2 hours | Team Lead |
| SEV-4 | Low - Minor Issue | 8 hours | Engineer |

### 1.2 Incident Response Process

#### 1.2.1 SEV-1: System Outage Runbook

**Symptoms:**
- API returning 5xx errors
- High error rate (>10%)
- Multiple agents failing
- Database connectivity issues

**Immediate Actions:**
1. **Acknowledge Incident**
   ```bash
   # Post to incident channel
   curl -X POST ${SLACK_WEBHOOK} \
     -d '{"text": "🚨 SEV-1 Incident Declared: System Outage"}'
# Create Zoom meeting and share link
python scripts/create_war_room.py --severity SEV-1

Initial Diagnostics

bash
# Check system health
./scripts/diagnostics/check-system-health.sh

# Check key endpoints
./scripts/diagnostics/check-endpoints.sh

# Review recent changes
./scripts/diagnostics/review-changes.sh --hours 24
Mitigation Steps

bash
# Scale up critical components
kubectl scale deployment api-gateway --replicas=10 -n vectrabank
kubectl scale deployment coordinator-agent --replicas=5 -n vectrabank

# Disable non-critical features
kubectl set env deployment/api-gateway -n vectrabank \
  FEATURE_FLAGS='{"experimental_features": false}'

# Implement rate limiting
kubectl apply -f config/emergency-rate-limit.yaml
Communication Template

text
Subject: [SEV-1] VectraBank System Outage - Incident Update

Current Status: Investigating
Impact: All banking services affected
Start Time: [Timestamp]
Next Update: [Timestamp + 15 minutes]

Actions Taken:
1. Incident declared and team notified
2. War room established: [Link]
3. Initial diagnostics in progress
4. Mitigation steps initiated

Next Steps:
1. Identify root cause
2. Implement fix
3. Monitor recovery
4. Post-mortem planning
1.3 Common Incident Scenarios
Scenario: Database Performance Degradation
Symptoms:

High latency on database queries

CPU/Memory saturation on Cosmos DB

Throttling errors

Runbook:

bash
#!/bin/bash
# runbooks/db-performance-degradation.sh

echo "Starting database performance degradation runbook..."

# 1. Check current metrics
echo "Checking database metrics..."
az cosmosdb show \
  --name cosmos-vectrabank-prod \
  --resource-group rg-vectrabank-production \
  --query "properties.metrics"

# 2. Identify top queries
echo "Identifying slow queries..."
python scripts/analyze_slow_queries.py \
  --database vectrabank \
  --hours 1

# 3. Check RU consumption
echo "Checking RU consumption..."
az cosmosdb sql container throughput show \
  --account-name cosmos-vectrabank-prod \
  --database-name vectrabank \
  --name conversations \
  --resource-group rg-vectrabank-production

# 4. Scale up if needed
echo "Scaling database throughput..."
az cosmosdb sql container throughput update \
  --account-name cosmos-vectrabank-prod \
  --database-name vectrabank \
  --name conversations \
  --resource-group rg-vectrabank-production \
  --max-throughput 10000

# 5. Implement query optimizations
echo "Applying query optimizations..."
python scripts/optimize_queries.py \
  --apply-indexes \
  --partition-strategy session_id

# 6. Monitor improvement
echo "Monitoring improvements..."
watch -n 5 'az cosmosdb sql query \
  --account-name cosmos-vectrabank-prod \
  --database-name vectrabank \
  --container-name conversations \
  --query-parameters "@query_params.json" \
  --query "length(@)"'
Scenario: Agent Failure Cascade
Symptoms:

Multiple agents showing as unhealthy

Queue buildup in Service Bus

Error logs showing agent communication failures

Runbook:

bash
#!/bin/bash
# runbooks/agent-failure-cascade.sh

echo "Starting agent failure cascade runbook..."

# 1. Identify failed agents
echo "Checking agent health..."
kubectl get pods -n vectrabank -l component=agent \
  --field-selector=status.phase!=Running

# 2. Check Service Bus queues
echo "Checking Service Bus queues..."
az servicebus queue show \
  --namespace-name sb-vectrabank-prod \
  --name agent-requests \
  --resource-group rg-vectrabank-production \
  --query "{activeMessages: countDetails.activeMessageCount, deadLetter: countDetails.deadLetterMessageCount}"

# 3. Restart affected agents
echo "Restarting failed agents..."
kubectl rollout restart deployment -n vectrabank -l component=agent

# 4. Clear dead letter queue if needed
echo "Clearing dead letter queue..."
python scripts/clear_servicebus_dlq.py \
  --queue agent-requests \
  --max-messages 1000

# 5. Implement circuit breaker
echo "Enabling circuit breaker..."
kubectl apply -f config/circuit-breaker-config.yaml

# 6. Monitor recovery
echo "Monitoring recovery..."
watch -n 5 'kubectl get pods -n vectrabank -l component=agent | grep -v Running'
Daily Operations
2.1 Morning Health Check
bash
#!/bin/bash
# scripts/daily/morning-health-check.sh

echo "Starting VectraBank Morning Health Check..."
echo "Timestamp: $(date)"

# 1. Check Kubernetes cluster
echo "1. Checking Kubernetes Cluster..."
kubectl cluster-info
kubectl get nodes
kubectl get pods -n vectrabank --sort-by='.status.startTime'

# 2. Check critical deployments
echo "2. Checking Critical Deployments..."
DEPLOYMENTS=("api-gateway" "coordinator-agent" "rag-service")
for dep in "${DEPLOYMENTS[@]}"; do
  echo "  - $dep:"
  kubectl get deployment $dep -n vectrabank -o json | \
    jq -r '"    Ready: " + (.status.readyReplicas|tostring) + "/" + (.status.replicas|tostring)'
done

# 3. Check database health
echo "3. Checking Database Health..."
az cosmosdb check-name-exists \
  --name cosmos-vectrabank-prod

az cosmosdb show \
  --name cosmos-vectrabank-prod \
  --resource-group rg-vectrabank-production \
  --query "{status: properties.provisioningState, endpoint: properties.documentEndpoint}"

# 4. Check AI services
echo "4. Checking AI Services..."
az cognitiveservices account show \
  --name openai-vectrabank-prod \
  --resource-group rg-vectrabank-production \
  --query "{status: properties.provisioningState, endpoint: properties.endpoint}"

# 5. Check monitoring alerts
echo "5. Checking Monitoring Alerts..."
az monitor metrics alert list \
  --resource-group rg-vectrabank-production \
  --query "[?enabled].{name: name, severity: severity, state: condition.allOf[0].dimensions[0].values[0]}"

# 6. Check error rates
echo "6. Checking Error Rates..."
ERROR_RATE=$(kubectl logs deployment/api-gateway -n vectrabank --since=1h | \
  grep -c "ERROR\|5xx" || true)
TOTAL_REQUESTS=$(kubectl logs deployment/api-gateway -n vectrabank --since=1h | \
  grep -c "HTTP" || true)

if [ $TOTAL_REQUESTS -gt 0 ]; then
  ERROR_PERCENTAGE=$((ERROR_RATE * 100 / TOTAL_REQUESTS))
  echo "  Error Rate: $ERROR_PERCENTAGE% ($ERROR_RATE/$TOTAL_REQUESTS)"
else
  echo "  No requests in the last hour"
fi

# 7. Generate report
echo "7. Generating Health Report..."
REPORT_FILE="/tmp/health-report-$(date +%Y%m%d).txt"
{
  echo "VectraBank Health Report - $(date)"
  echo "================================"
  echo ""
  echo "Cluster Status: $(kubectl cluster-info | grep -o 'is running at')"
  echo "Nodes Ready: $(kubectl get nodes | grep -c Ready)/$(kubectl get nodes | wc -l)"
  echo "Pods Running: $(kubectl get pods -n vectrabank | grep -c Running)/$(kubectl get pods -n vectrabank | wc -l)"
  echo "Error Rate: $ERROR_PERCENTAGE%"
} > $REPORT_FILE

echo "Health check complete. Report saved to $REPORT_FILE"
2.2 Daily Cleanup Tasks
bash
#!/bin/bash
# scripts/daily/daily-cleanup.sh

echo "Starting daily cleanup tasks..."

# 1. Clean up old logs
echo "1. Cleaning up old logs..."
find /var/log/vectrabank -name "*.log" -mtime +7 -delete
find /tmp -name "vectrabank-*" -mtime +1 -delete

# 2. Clean up Kubernetes events older than 7 days
echo "2. Cleaning up old Kubernetes events..."
kubectl get events -n vectrabank --sort-by='.lastTimestamp' | \
  awk '$1 ~ /^[0-9]+/ && $2 ~ /^[0-9]+/ {cmd="kubectl delete events -n vectrabank "$2; if(system(cmd)) print "Deleted: "$2}'

# 3. Clean up completed jobs
echo "3. Cleaning up completed jobs..."
kubectl delete job -n vectrabank --field-selector status.successful=1

# 4. Clear Redis cache (optional)
echo "4. Clearing Redis cache (non-critical data)..."
redis-cli -h $REDIS_HOST KEYS "cache:*:temp" | xargs redis-cli -h $REDIS_HOST DEL

# 5. Optimize database
echo "5. Optimizing database..."
python scripts/optimize_database.py \
  --vacuum \
  --analyze \
  --exclude-critical-hours

# 6. Backup verification
echo "6. Verifying backups..."
python scripts/verify_backups.py \
  --check-integrity \
  --check-retention

echo "Daily cleanup tasks completed."
Performance Tuning
3.1 Database Performance Tuning
3.1.1 Cosmos DB Optimization
python
# scripts/performance/database-optimization.py
import asyncio
from azure.cosmos import CosmosClient
from datetime import datetime, timedelta

class CosmosDBOptimizer:
    def __init__(self, endpoint, key):
        self.client = CosmosClient(endpoint, key)
        self.database = self.client.get_database_client('vectrabank')
    
    async def optimize_performance(self):
        """Run comprehensive database optimization"""
        optimizations = []
        
        # 1. Analyze query patterns
        optimizations.append(await self.analyze_query_patterns())
        
        # 2. Optimize indexing policies
        optimizations.append(await self.optimize_indexing())
        
        # 3. Adjust throughput
        optimizations.append(await self.adjust_throughput())
        
        # 4. Partition strategy review
        optimizations.append(await self.review_partition_strategy())
        
        return optimizations
    
    async def analyze_query_patterns(self):
        """Analyze and optimize query patterns"""
        print("Analyzing query patterns...")
        
        containers = ['conversations', 'agent_states', 'audit_logs']
        recommendations = []
        
        for container_name in containers:
            container = self.database.get_container_client(container_name)
            
            # Get query metrics
            queries = await self.get_top_queries(container)
            
            for query in queries[:10]:  # Top 10 queries
                if query['total_rus'] > 1000:  # High RU queries
                    recommendation = {
                        'container': container_name,
                        'query': query['query_text'],
                        'avg_rus': query['avg_rus'],
                        'optimization': self.suggest_optimization(query)
                    }
                    recommendations.append(recommendation)
        
        return recommendations
    
    async def optimize_indexing(self):
        """Optimize indexing policies based on query patterns"""
        print("Optimizing indexing policies...")
        
        indexing_updates = []
        
        # Define optimal indexing for each container
        indexing_configs = {
            'conversations': {
                'includedPaths': [
                    {'path': '/session_id/?', 'indexes': [{'kind': 'Range', 'dataType': 'String'}]},
                    {'path': '/created_at/?', 'indexes': [{'kind': 'Range', 'dataType': 'Number'}]},
                    {'path': '/customer_id/?', 'indexes': [{'kind': 'Hash', 'dataType': 'String'}]}
                ],
                'excludedPaths': [
                    {'path': '/_etag/?'},
                    {'path': '/agent_interactions/*/internal_data/?'}
                ]
            },
            'agent_states': {
                'includedPaths': [
                    {'path': '/agent_id/?', 'indexes': [{'kind': 'Hash', 'dataType': 'String'}]},
                    {'path': '/last_updated/?', 'indexes': [{'kind': 'Range', 'dataType': 'Number'}]}
                ]
            }
        }
        
        for container_name, config in indexing_configs.items():
            try:
                container = self.database.get_container_client(container_name)
                current_policy = await container.read()
                
                # Update if different
                if current_policy['indexingPolicy'] != config:
                    await container.replace(
                        indexing_policy=config,
                        conflict_resolution_policy=current_policy['conflictResolutionPolicy']
                    )
                    indexing_updates.append(f"Updated indexing for {container_name}")
            except Exception as e:
                indexing_updates.append(f"Error updating {container_name}: {str(e)}")
        
        return indexing_updates
3.2 Agent Performance Tuning
3.2.1 Agent Resource Optimization
yaml
# config/performance/agent-resource-optimization.yaml
apiVersion: autoscaling/v2
kind: VerticalPodAutoscaler
metadata:
  name: agent-vpa
  namespace: vectrabank
spec:
  targetRef:
    apiVersion: "apps/v1"
    kind: Deployment
    name: "*agent*"
  updatePolicy:
    updateMode: "Auto"
  resourcePolicy:
    containerPolicies:
    - containerName: "*"
      minAllowed:
        cpu: "100m"
        memory: "128Mi"
      maxAllowed:
        cpu: "2000m"
        memory: "4Gi"
      controlledResources: ["cpu", "memory"]
python
# scripts/performance/agent-performance-tuning.py
import asyncio
from dataclasses import dataclass
from typing import Dict, List
import statistics

@dataclass
class AgentMetrics:
    name: str
    avg_response_time: float
    success_rate: float
    cpu_usage: float
    memory_usage: float
    request_rate: float

class AgentPerformanceTuner:
    def __init__(self, kube_client, prometheus_client):
        self.kube = kube_client
        self.prom = prometheus_client
    
    async def tune_agents(self):
        """Main tuning function"""
        print("Starting agent performance tuning...")
        
        # 1. Collect metrics for all agents
        agent_metrics = await self.collect_agent_metrics()
        
        # 2. Analyze performance
        analysis = await self.analyze_performance(agent_metrics)
        
        # 3. Apply optimizations
        optimizations = await self.apply_optimizations(analysis)
        
        # 4. Monitor results
        await self.monitor_optimization_results(optimizations)
        
        return optimizations
    
    async def collect_agent_metrics(self) -> Dict[str, AgentMetrics]:
        """Collect performance metrics for all agents"""
        metrics = {}
        
        # Get agent deployments
        deployments = await self.kube.list_deployments(
            label_selector="component=agent"
        )
        
        for dep in deployments:
            agent_name = dep.metadata.name
            
            # Query Prometheus for metrics
            response_time = await self.prom.query(
                f'avg(agent_response_time_seconds{{agent="{agent_name}"}}[1h])'
            )
            
            success_rate = await self.prom.query(
                f'sum(rate(agent_requests_total{{agent="{agent_name}",status="success"}}[1h])) / '
                f'sum(rate(agent_requests_total{{agent="{agent_name}"}}[1h]))'
            )
            
            cpu_usage = await self.prom.query(
                f'avg(container_cpu_usage_seconds_total{{pod=~"{agent_name}-.*"}}[1h])'
            )
            
            memory_usage = await self.prom.query(
                f'avg(container_memory_working_set_bytes{{pod=~"{agent_name}-.*"}}[1h])'
            )
            
            request_rate = await self.prom.query(
                f'sum(rate(agent_requests_total{{agent="{agent_name}"}}[1h]))'
            )
            
            metrics[agent_name] = AgentMetrics(
                name=agent_name,
                avg_response_time=response_time[0]['value'] if response_time else 0,
                success_rate=success_rate[0]['value'] if success_rate else 0,
                cpu_usage=cpu_usage[0]['value'] if cpu_usage else 0,
                memory_usage=memory_usage[0]['value'] if memory_usage else 0,
                request_rate=request_rate[0]['value'] if request_rate else 0
            )
        
        return metrics
    
    async def analyze_performance(self, metrics: Dict[str, AgentMetrics]) -> Dict:
        """Analyze agent performance and identify bottlenecks"""
        analysis = {
            'overloaded': [],
            'underutilized': [],
            'needs_tuning': [],
            'recommendations': []
        }
        
        # Calculate thresholds based on overall system
        avg_response_time = statistics.mean([m.avg_response_time for m in metrics.values()])
        avg_cpu_usage = statistics.mean([m.cpu_usage for m in metrics.values()])
        
        for agent_name, agent_metrics in metrics.items():
            # Check for overloaded agents
            if (agent_metrics.avg_response_time > avg_response_time * 1.5 and 
                agent_metrics.cpu_usage > 70):
                analysis['overloaded'].append(agent_name)
                analysis['recommendations'].append({
                    'agent': agent_name,
                    'action': 'scale_up',
                    'reason': f'High response time ({agent_metrics.avg_response_time:.2f}s) and CPU usage ({agent_metrics.cpu_usage:.1f}%)'
                })
            
            # Check for underutilized agents
            elif (agent_metrics.cpu_usage < 30 and 
                  agent_metrics.request_rate < 10):
                analysis['underutilized'].append(agent_name)
                analysis['recommendations'].append({
                    'agent': agent_name,
                    'action': 'scale_down',
                    'reason': f'Low CPU usage ({agent_metrics.cpu_usage:.1f}%) and request rate ({agent_metrics.request_rate:.1f}/s)'
                })
            
            # Check for tuning needs
            elif agent_metrics.success_rate < 0.95:
                analysis['needs_tuning'].append(agent_name)
                analysis['recommendations'].append({
                    'agent': agent_name,
                    'action': 'tune_parameters',
                    'reason': f'Low success rate ({agent_metrics.success_rate:.2%})'
                })
        
        return analysis
Security Operations
4.1 Security Monitoring and Alerting
4.1.1 Daily Security Check
bash
#!/bin/bash
# scripts/security/daily-security-check.sh

echo "Starting daily security check..."

# 1. Check for security updates
echo "1. Checking for security updates..."
kubectl get pods -n vectrabank -o json | \
  jq -r '.items[].spec.containers[].image' | \
  sort -u | while read image; do
    echo "  Scanning: $image"
    trivy image --severity HIGH,CRITICAL $image
  done

# 2. Check access logs for anomalies
echo "2. Checking access logs for anomalies..."
python scripts/security/analyze_access_logs.py \
  --hours 24 \
  --threshold 100 \
  --output /tmp/access-anomalies.json

# 3. Review Azure Security Center alerts
echo "3. Reviewing Azure Security Center alerts..."
az security alert list \
  --resource-group rg-vectrabank-production \
  --query "[?status=='Active']" \
  --output table

# 4. Check for exposed secrets
echo "4. Checking for exposed secrets..."
gitleaks detect --source /app --verbose --report-format json --report-path /tmp/gitleaks-report.json

# 5. Verify firewall rules
echo "5. Verifying firewall rules..."
az network nsg rule list \
  --nsg-name nsg-vectrabank-production \
  --resource-group rg-vectrabank-production \
  --query "[].{name:name, access:access, priority:priority, source:sourceAddressPrefix, dest:destinationAddressPrefix}" \
  --output table

# 6. Check certificate expiry
echo "6. Checking certificate expiry..."
kubectl get certificates -n vectrabank -o json | \
  jq -r '.items[] | "\(.metadata.name): \(.status.notAfter)"' | \
  while read line; do
    cert_name=$(echo $line | cut -d: -f1)
    expiry=$(echo $line | cut -d: -f2)
    days_left=$(( ($(date -d "$expiry" +%s) - $(date +%s)) / 86400 ))
    if [ $days_left -lt 30 ]; then
      echo "  WARNING: $cert_name expires in $days_left days"
    fi
  done

echo "Daily security check complete."
4.1.2 Security Incident Response
python
# scripts/security/incident_response.py
import asyncio
from datetime import datetime
from typing import Dict, List
import aiobotocore
import aiohttp

class SecurityIncidentResponder:
    def __init__(self, config):
        self.config = config
        self.incidents = []
    
    async def handle_security_incident(self, incident: Dict):
        """Handle a security incident"""
        print(f"Handling security incident: {incident['type']}")
        
        # 1. Triage incident
        severity = await self.triage_incident(incident)
        
        # 2. Execute response plan based on type
        response_actions = await self.execute_response_plan(incident, severity)
        
        # 3. Document and notify
        await self.document_incident(incident, response_actions)
        
        # 4. Implement preventive measures
        await self.implement_preventive_measures(incident)
        
        return response_actions
    
    async def triage_incident(self, incident: Dict) -> str:
        """Triage incident severity"""
        severity_mapping = {
            'unauthorized_access': 'SEV-1',
            'data_exfiltration': 'SEV-1',
            'malware_detection': 'SEV-1',
            'dos_attack': 'SEV-2',
            'suspicious_activity': 'SEV-3',
            'vulnerability_scan': 'SEV-4'
        }
        
        return severity_mapping.get(incident['type'], 'SEV-4')
    
    async def execute_response_plan(self, incident: Dict, severity: str) -> List[Dict]:
        """Execute appropriate response plan"""
        actions = []
        
        if severity == 'SEV-1':
            # Immediate containment actions
            actions.extend(await self.sev1_response(incident))
        elif severity == 'SEV-2':
            actions.extend(await self.sev2_response(incident))
        
        return actions
    
    async def sev1_response(self, incident: Dict) -> List[Dict]:
        """SEV-1 response actions"""
        actions = []
        
        if incident['type'] == 'unauthorized_access':
            # 1. Block source IP
            actions.append(await self.block_ip(incident['source_ip']))
            
            # 2. Revoke compromised credentials
            actions.append(await self.revoke_credentials(incident['user_id']))
            
            # 3. Isolate affected systems
            actions.append(await self.isolate_systems(incident['affected_systems']))
            
            # 4. Enable enhanced logging
            actions.append(await self.enable_enhanced_logging())
            
            # 5. Notify security team
            actions.append(await self.notify_security_team(incident))
        
        elif incident['type'] == 'data_exfiltration':
            # 1. Block external connections
            actions.append(await self.block_external_connections())
            
            # 2. Freeze affected accounts
            actions.append(await self.freeze_accounts(incident['affected_accounts']))
            
            # 3. Preserve evidence
            actions.append(await self.preserve_evidence(incident))
            
            # 4. Legal notification
            actions.append(await self.notify_legal(incident))
        
        return actions
Database Operations
5.1 Database Maintenance
5.1.1 Weekly Maintenance Tasks
bash
#!/bin/bash
# scripts/database/weekly-maintenance.sh

echo "Starting weekly database maintenance..."

# 1. Update statistics
echo "1. Updating database statistics..."
python scripts/database/update_statistics.py \
  --all-containers \
  --sample-percentage 20

# 2. Check for fragmentation
echo "2. Checking for fragmentation..."
python scripts/database/check_fragmentation.py \
  --threshold 30 \
  --output /tmp/fragmentation-report.json

# 3. Perform index maintenance
echo "3. Performing index maintenance..."
python scripts/database/index_maintenance.py \
  --rebuild-fragmented \
  --reorganize-moderate

# 4. Clean up old data
echo "4. Cleaning up old data..."
python scripts/database/cleanup_old_data.py \
  --retention-days 90 \
  --archive-before-delete

# 5. Backup verification
echo "5. Verifying backups..."
python scripts/database/verify_backups.py \
  --check-consistency \
  --test-restore

# 6. Performance tuning
echo "6. Running performance tuning..."
python scripts/database/performance_tuning.py \
  --analyze-queries \
  --suggest-indexes \
  --apply-safe-changes

echo "Weekly database maintenance complete."
5.1.2 Database Migration Script
python
# scripts/database/migrate_schema.py
import asyncio
from azure.cosmos import CosmosClient
from datetime import datetime
import json

class DatabaseMigrator:
    def __init__(self, source_client, target_client):
        self.source_client = source_client
        self.target_client = target_client
    
    async def migrate_schema(self, version: str):
        """Migrate database schema to new version"""
        print(f"Starting migration to schema version {version}")
        
        # 1. Backup current schema
        await self.backup_schema()
        
        # 2. Apply migration steps
        migration_steps = self.get_migration_steps(version)
        
        for step in migration_steps:
            print(f"  Applying step: {step['name']}")
            await self.apply_migration_step(step)
        
        # 3. Validate migration
        await self.validate_migration(version)
        
        # 4. Update migration tracking
        await self.update_migration_history(version)
        
        print(f"Migration to version {version} complete")
    
    async def apply_migration_step(self, step: dict):
        """Apply a single migration step"""
        step_type = step['type']
        
        if step_type == 'add_container':
            await self.add_container(step['config'])
        elif step_type == 'modify_container':
            await self.modify_container(step['container'], step['changes'])
        elif step_type == 'data_migration':
            await self.migrate_data(step['source'], step['target'], step['transform'])
        elif step_type == 'index_update':
            await self.update_indexes(step['container'], step['indexes'])
    
    async def migrate_data(self, source_container: str, target_container: str, transform_func):
        """Migrate data between containers"""
        source = self.source_client.get_container_client(source_container)
        target = self.target_client.get_container_client(target_container)
        
        # Read all items from source
        items = source.read_all_items()
        
        async for item in items:
            # Apply transformation
            transformed_item = transform_func(item)
            
            # Write to target
            await target.upsert_item(transformed_item)
            
            # Log progress
            if item['id'] % 1000 == 0:
                print(f"    Migrated {item['id']} items...")
Agent Management
6.1 Agent Deployment and Updates
6.1.1 Agent Rolling Update
bash
#!/bin/bash
# scripts/agents/rolling-update.sh

AGENT_TYPE=${1}
VERSION=${2}
BATCH_SIZE=${3:-1}
WAIT_TIME=${4:-60}

echo "Starting rolling update for $AGENT_TYPE to version $VERSION"

# 1. Get current deployment
CURRENT_VERSION=$(kubectl get deployment $AGENT_TYPE -n vectrabank \
  -o jsonpath='{.spec.template.spec.containers[0].image}' | cut -d: -f2)

echo "Current version: $CURRENT_VERSION"
echo "Target version: $VERSION"

# 2. Create backup
echo "Creating deployment backup..."
kubectl get deployment $AGENT_TYPE -n vectrabank -o yaml > \
  /tmp/$AGENT_TYPE-backup-$(date +%Y%m%d-%H%M%S).yaml

# 3. Update image
echo "Updating deployment image..."
kubectl set image deployment/$AGENT_TYPE \
  -n vectrabank \
  *=acrvectrabankprod.azurecr.io/vectrabank-$AGENT_TYPE:$VERSION

# 4. Configure rolling update
echo "Configuring rolling update parameters..."
kubectl patch deployment $AGENT_TYPE -n vectrabank \
  --type='json' \
  -p='[
    {
      "op": "replace",
      "path": "/spec/strategy",
      "value": {
        "type": "RollingUpdate",
        "rollingUpdate": {
          "maxSurge": "25%",
          "maxUnavailable": "0"
        }
      }
    }
  ]'

# 5. Monitor update
echo "Monitoring rolling update..."
while true; do
  READY=$(kubectl get deployment $AGENT_TYPE -n vectrabank \
    -o jsonpath='{.status.readyReplicas}')
  TOTAL=$(kubectl get deployment $AGENT_TYPE -n vectrabank \
    -o jsonpath='{.status.replicas}')
  
  echo "Ready: $READY/$TOTAL"
  
  if [ "$READY" -eq "$TOTAL" ]; then
    echo "Rolling update complete!"
    break
  fi
  
  sleep 10
done

# 6. Verify update
echo "Verifying update..."
kubectl rollout status deployment/$AGENT_TYPE -n vectrabank --timeout=300s

# 7. Health check
echo "Performing health check..."
./scripts/health-check.sh --agent $AGENT_TYPE --timeout 120

echo "Rolling update for $AGENT_TYPE completed successfully"
6.1.2 Agent Configuration Update
python
# scripts/agents/update_config.py
import asyncio
import yaml
from kubernetes import client, config

class AgentConfigUpdater:
    def __init__(self, namespace='vectrabank'):
        config.load_kube_config()
        self.v1 = client.CoreV1Api()
        self.apps_v1 = client.AppsV1Api()
        self.namespace = namespace
    
    async def update_agent_config(self, agent_name: str, config_updates: dict):
        """Update configuration for a specific agent"""
        print(f"Updating config for agent: {agent_name}")
        
        # 1. Get current config
        current_config = await self.get_current_config(agent_name)
        
        # 2. Merge updates
        new_config = self.merge_configs(current_config, config_updates)
        
        # 3. Validate new config
        if not await self.validate_config(new_config):
            raise ValueError("Invalid configuration")
        
        # 4. Update ConfigMap
        await self.update_configmap(agent_name, new_config)
        
        # 5. Restart agent to pick up new config
        await self.restart_agent(agent_name)
        
        # 6. Verify config is applied
        await self.verify_config_application(agent_name, new_config)
        
        print(f"Config update for {agent_name} completed")
    
    async def update_configmap(self, agent_name: str, config_data: dict):
        """Update the ConfigMap for the agent"""
        configmap_name = f"{agent_name}-config"
        
        # Create or update ConfigMap
        configmap = client.V1ConfigMap(
            metadata=client.V1ObjectMeta(name=configmap_name),
            data=config_data
        )
        
        try:
            # Try to update existing ConfigMap
            self.v1.replace_namespaced_config_map(
                name=configmap_name,
                namespace=self.namespace,
                body=configmap
            )
        except client.exceptions.ApiException:
            # Create new ConfigMap if it doesn't exist
            self.v1.create_namespaced_config_map(
                namespace=self.namespace,
                body=configmap
            )
Backup and Recovery
7.1 Automated Backup Procedures
bash
#!/bin/bash
# scripts/backup/automated-backup.sh

echo "Starting automated backup procedure..."
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
BACKUP_DIR="/backups/vectrabank/$TIMESTAMP"

# Create backup directory
mkdir -p $BACKUP_DIR

# 1. Backup Cosmos DB
echo "1. Backing up Cosmos DB..."
az cosmosdb sql database backup \
  --account-name cosmos-vectrabank-prod \
  --name vectrabank \
  --resource-group rg-vectrabank-production \
  --backup-retention 7

# 2. Backup Azure AI Search indexes
echo "2. Backing up Azure AI Search indexes..."
python scripts/backup/backup_search_indexes.py \
  --service search-vectrabank-prod \
  --output $BACKUP_DIR/search-indexes

# 3. Backup configuration files
echo "3. Backing up configuration files..."
tar -czf $BACKUP_DIR/config.tar.gz \
  config/ \
  infrastructure/kubernetes/

# 4. Backup secrets (encrypted)
echo "4. Backing up secrets..."
python scripts/backup/backup_secrets.py \
  --key-vault kv-vectrabank-prod \
  --output $BACKUP_DIR/secrets.enc

# 5. Backup agent models and embeddings
echo "5. Backing up agent models..."
az storage blob copy start-batch \
  --source-container agent-models \
  --destination-container agent-models-backup \
  --account-name vectrabankstorage

# 6. Create backup manifest
echo "6. Creating backup manifest..."
cat > $BACKUP_DIR/manifest.json << EOF
{
  "timestamp": "$TIMESTAMP",
  "components": {
    "cosmos_db": true,
    "search_indexes": true,
    "configuration": true,
    "secrets": true,
    "agent_models": true
  },
  "checksums": {
    "config": "$(md5sum $BACKUP_DIR/config.tar.gz | cut -d' ' -f1)",
    "secrets": "$(md5sum $BACKUP_DIR/secrets.enc | cut -d' ' -f1)"
  },
  "size_bytes": $(du -sb $BACKUP_DIR | cut -f1)
}
EOF

# 7. Upload to cold storage
echo "7. Uploading to cold storage..."
az storage blob upload \
  --container-name backups \
  --file $BACKUP_DIR/manifest.json \
  --name $TIMESTAMP/manifest.json \
  --account-name vectrabankcoldstorage

# 8. Clean up old backups (keep 30 days)
echo "8. Cleaning up old backups..."
find /backups/vectrabank -type d -mtime +30 -exec rm -rf {} \;

echo "Backup procedure completed: $BACKUP_DIR"
Capacity Planning
8.1 Capacity Analysis and Planning
python
# scripts/capacity/capacity_planning.py
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List
import pandas as pd
import matplotlib.pyplot as plt

class CapacityPlanner:
    def __init__(self, prometheus_client, azure_client):
        self.prom = prometheus_client
        self.azure = azure_client
    
    async def analyze_capacity(self, days: int = 30):
        """Analyze capacity usage and plan for future needs"""
        print(f"Analyzing capacity for the last {days} days...")
        
        analysis = {}
        
        # 1. Analyze resource usage trends
        analysis['resource_usage'] = await self.analyze_resource_usage(days)
        
        # 2. Analyze growth trends
        analysis['growth_trends'] = await self.analyze_growth_trends(days)
        
        # 3. Predict future needs
        analysis['predictions'] = await self.predict_future_needs(
            analysis['resource_usage'],
            analysis['growth_trends'],
            days
        )
        
        # 4. Generate recommendations
        analysis['recommendations'] = await self.generate_recommendations(
            analysis['predictions']
        )
        
        # 5. Create capacity report
        await self.generate_capacity_report(analysis)
        
        return analysis
    
    async def analyze_resource_usage(self, days: int) -> Dict:
        """Analyze resource usage patterns"""
        end_time = datetime.now()
        start_time = end_time - timedelta(days=days)
        
        metrics = [
            'container_cpu_usage_seconds_total',
            'container_memory_working_set_bytes',
            'node_cpu_usage',
            'node_memory_usage',
            'cosmos_db_rus',
            'service_bus_messages'
        ]
        
        usage_data = {}
        
        for metric in metrics:
            query = f'avg_over_time({metric}[{days}d])'
            result = await self.prom.query_range(
                query=query,
                start=start_time,
                end=end_time,
                step='1h'
            )
            
            if result:
                usage_data[metric] = {
                    'avg': self.calculate_average(result),
                    'p95': self.calculate_percentile(result, 95),
                    'p99': self.calculate_percentile(result, 99),
                    'max': self.calculate_max(result)
                }
        
        return usage_data
    
    async def predict_future_needs(self, usage: Dict, trends: Dict, days: int) -> Dict:
        """Predict future capacity needs"""
        predictions = {}
        
        # Predict for 30, 60, 90 days
        for horizon in [30, 60, 90]:
            horizon_predictions = {}
            
            for resource, trend in trends.items():
                if trend['growth_rate'] > 0:
                    # Calculate predicted usage
                    current = usage.get(resource, {}).get('avg', 0)
                    growth = trend['growth_rate'] * horizon
                    predicted = current * (1 + growth / 100)
                    
                    horizon_predictions[resource] = {
                        'current': current,
                        'predicted': predicted,
                        'growth_percent': growth,
                        'recommended_action': self.get_action_for_growth(growth)
                    }
            
            predictions[f'{horizon}_days'] = horizon_predictions
        
        return predictions
    
    async def generate_recommendations(self, predictions: Dict) -> List[Dict]:
        """Generate capacity planning recommendations"""
        recommendations = []
        
        for horizon, horizon_predictions in predictions.items():
            for resource, prediction in horizon_predictions.items():
                if prediction['growth_percent'] > 20:  # Significant growth
                    recommendation = {
                        'resource': resource,
                        'horizon': horizon,
                        'current_usage': prediction['current'],
                        'predicted_usage': prediction['predicted'],
                        'growth_percent': prediction['growth_percent'],
                        'action': prediction['recommended_action'],
                        'priority': 'high' if prediction['growth_percent'] > 50 else 'medium'
                    }
                    recommendations.append(recommendation)
        
        # Sort by priority and growth
        recommendations.sort(key=lambda x: (x['priority'], x['growth_percent']), reverse=True)
        
        return recommendations
Version: 1.0
Last Updated: [Current Date]
Owner: Site Reliability Engineering Team