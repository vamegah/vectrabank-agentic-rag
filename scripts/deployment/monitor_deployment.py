#!/usr/bin/env python3
"""
Deployment Monitoring Script
Monitors deployment status and health
"""
import time
import json
import argparse
from typing import Dict, List
from datetime import datetime
from azure.mgmt.monitor import MonitorManagementClient
from azure.mgmt.resource import ResourceManagementClient
from azure.identity import DefaultAzureCredential
import yaml

class DeploymentMonitor:
    """Monitors deployment health and status"""
    
    def __init__(self, config_path: str):
        self.credential = DefaultAzureCredential()
        self.config = self.load_config(config_path)
        
    def load_config(self, config_path: str) -> Dict:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def check_resource_health(self):
        """Check health of all deployed resources"""
        print("Checking resource health...")
        
        monitor_client = MonitorManagementClient(
            self.credential,
            self.config['azure']['subscription_id']
        )
        
        resource_client = ResourceManagementClient(
            self.credential,
            self.config['azure']['subscription_id']
        )
        
        resources = resource_client.resources.list_by_resource_group(
            self.config['azure']['resource_group']
        )
        
        health_status = {}
        
        for resource in resources:
            # Check each resource's health metrics
            # This is simplified - actual implementation would check specific metrics
            
            health_status[resource.name] = {
                'type': resource.type,
                'status': 'Healthy',  # Placeholder
                'last_check': datetime.now().isoformat()
            }
        
        return health_status
    
    def check_agent_health(self):
        """Check health of deployed agents"""
        print("Checking agent health...")
        
        # This would involve making requests to agent endpoints
        # or checking container/function status
        
        agents = [
            'coordinator-agent',
            'customer-service-agent',
            'fraud-detection-agent',
            'document-retrieval-agent'
        ]
        
        agent_health = {}
        
        for agent in agents:
            # Placeholder health check
            agent_health[agent] = {
                'status': 'Running',
                'response_time': 0.1,  # ms
                'last_ping': datetime.now().isoformat()
            }
        
        return agent_health
    
    def generate_health_report(self, resource_health, agent_health):
        """Generate comprehensive health report"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'environment': self.config['environment'],
            'summary': {
                'total_resources': len(resource_health),
                'healthy_resources': sum(1 for r in resource_health.values() 
                                       if r['status'] == 'Healthy'),
                'total_agents': len(agent_health),
                'healthy_agents': sum(1 for a in agent_health.values() 
                                    if a['status'] == 'Running')
            },
            'resources': resource_health,
            'agents': agent_health
        }
        
        # Save report
        report_path = f"health_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"Health report saved to: {report_path}")
        return report
    
    def monitor_continuously(self, interval: int = 60):
        """Continuously monitor deployment"""
        print(f"Starting continuous monitoring (interval: {interval}s)...")
        
        try:
            while True:
                print(f"\n=== Health Check at {datetime.now().strftime('%H:%M:%S')} ===")
                
                resource_health = self.check_resource_health()
                agent_health = self.check_agent_health()
                
                report = self.generate_health_report(resource_health, agent_health)
                
                # Check for alerts
                self.check_alerts(report)
                
                time.sleep(interval)
                
        except KeyboardInterrupt:
            print("\nMonitoring stopped by user")
    
    def check_alerts(self, report):
        """Check for alert conditions"""
        alerts = []
        
        # Check resource health
        for resource_name, health in report['resources'].items():
            if health['status'] != 'Healthy':
                alerts.append(f"Resource {resource_name} is unhealthy")
        
        # Check agent health
        for agent_name, health in report['agents'].items():
            if health['status'] != 'Running':
                alerts.append(f"Agent {agent_name} is not running")
        
        if alerts:
            print("⚠️  ALERTS:")
            for alert in alerts:
                print(f"  - {alert}")
            
            # Send alert notifications
            self.send_alerts(alerts)

def main():
    parser = argparse.ArgumentParser(description='Monitor VectraBank deployment')
    parser.add_argument('--config', type=str, 
                       default='../config/environments/production.yaml',
                       help='Configuration file path')
    parser.add_argument('--continuous', action='store_true',
                       help='Run continuous monitoring')
    parser.add_argument('--interval', type=int, default=60,
                       help='Monitoring interval in seconds')
    
    args = parser.parse_args()
    
    monitor = DeploymentMonitor(args.config)
    
    if args.continuous:
        monitor.monitor_continuously(args.interval)
    else:
        resource_health = monitor.check_resource_health()
        agent_health = monitor.check_agent_health()
        monitor.generate_health_report(resource_health, agent_health)

if __name__ == "__main__":
    main()