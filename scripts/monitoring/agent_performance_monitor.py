#!/usr/bin/env python3
"""
Agent Performance Monitoring Script
Monitors agent performance metrics and generates reports
"""
import json
import argparse
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from azure.monitor.query import LogsQueryClient
from azure.identity import DefaultAzureCredential
import yaml

class AgentPerformanceMonitor:
    """Monitors agent performance metrics"""
    
    def __init__(self, config_path: str):
        self.config = self.load_config(config_path)
        self.setup_azure_monitor()
        self.metrics_dir = Path("../data/monitoring")
        self.metrics_dir.mkdir(exist_ok=True)
        
    def load_config(self, config_path: str) -> Dict:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def setup_azure_monitor(self):
        """Setup Azure Monitor client"""
        if self.config.get('azure_monitor', {}).get('enabled', False):
            self.credential = DefaultAzureCredential()
            self.logs_client = LogsQueryClient(self.credential)
            self.workspace_id = self.config['azure_monitor']['workspace_id']
        else:
            self.logs_client = None
    
    def collect_agent_metrics(self, time_range: str = "24h") -> Dict[str, Any]:
        """Collect agent performance metrics"""
        print(f"Collecting agent metrics for {time_range}...")
        
        metrics = {
            'timestamp': datetime.now().isoformat(),
            'time_range': time_range,
            'agents': {},
            'summary': {}
        }
        
        # Collect from Azure Monitor if enabled
        if self.logs_client:
            azure_metrics = self.collect_azure_monitor_metrics(time_range)
            metrics['azure_monitor'] = azure_metrics
        
        # Collect from local logs
        local_metrics = self.collect_local_metrics()
        metrics.update(local_metrics)
        
        # Calculate summary statistics
        self.calculate_summary_statistics(metrics)
        
        return metrics
    
    def collect_azure_monitor_metrics(self, time_range: str) -> Dict[str, Any]:
        """Collect metrics from Azure Monitor"""
        try:
            # Query for agent performance logs
            query = """
            AppRequests
            | where TimeGenerated >= ago(24h)
            | where Name contains "agent"
            | summarize 
                RequestCount = count(),
                AvgDuration = avg(DurationMs),
                SuccessRate = (countif(Success == true) * 100.0 / count()),
                ErrorCount = countif(Success == false)
                by bin(TimeGenerated, 1h), Name
            | order by TimeGenerated asc
            """
            
            response = self.logs_client.query_workspace(
                workspace_id=self.workspace_id,
                query=query,
                timespan=timedelta(hours=24)
            )
            
            # Process results
            results = {}
            for table in response.tables:
                for row in table.rows:
                    agent_name = row[table.columns.index('Name')]
                    if agent_name not in results:
                        results[agent_name] = []
                    
                    results[agent_name].append({
                        'timestamp': row[table.columns.index('TimeGenerated')],
                        'request_count': row[table.columns.index('RequestCount')],
                        'avg_duration': row[table.columns.index('AvgDuration')],
                        'success_rate': row[table.columns.index('SuccessRate')],
                        'error_count': row[table.columns.index('ErrorCount')]
                    })
            
            return results
        
        except Exception as e:
            print(f"Error querying Azure Monitor: {e}")
            return {}
    
    def collect_local_metrics(self) -> Dict[str, Any]:
        """Collect metrics from local log files"""
        metrics_dir = self.metrics_dir
        
        # Find all metric files
        metric_files = list(metrics_dir.glob("agent_metrics_*.json"))
        
        all_metrics = {
            'conversation_metrics': [],
            'agent_performance': {},
            'error_logs': []
        }
        
        for file_path in metric_files[-100:]:  # Last 100 files
            try:
                with open(file_path, 'r') as f:
                    metrics_data = json.load(f)
                
                if 'conversation_metrics' in metrics_data:
                    all_metrics['conversation_metrics'].append(
                        metrics_data['conversation_metrics']
                    )
                
                if 'agent_performance' in metrics_data:
                    for agent_name, agent_metrics in metrics_data['agent_performance'].items():
                        if agent_name not in all_metrics['agent_performance']:
                            all_metrics['agent_performance'][agent_name] = []
                        all_metrics['agent_performance'][agent_name].append(agent_metrics)
            
            except Exception as e:
                print(f"Error loading metrics file {file_path}: {e}")
        
        return all_metrics
    
    def calculate_summary_statistics(self, metrics: Dict[str, Any]):
        """Calculate summary statistics from collected metrics"""
        
        # Initialize summary
        metrics['summary'] = {
            'total_conversations': 0,
            'total_queries': 0,
            'avg_response_time': 0,
            'total_errors': 0,
            'success_rate': 0,
            'agent_performance': {}
        }
        
        # Calculate from conversation metrics
        if 'conversation_metrics' in metrics:
            conv_metrics = metrics['conversation_metrics']
            
            if conv_metrics:
                df = pd.DataFrame(conv_metrics)
                
                metrics['summary']['total_conversations'] = len(df)
                metrics['summary']['total_queries'] = df['total_turns'].sum()
                metrics['summary']['avg_response_time'] = df['avg_response_time_ms'].mean()
                metrics['summary']['total_errors'] = df['error_count'].sum()
                metrics['summary']['success_rate'] = (
                    (df['error_count'] == 0).sum() / len(df) * 100
                    if len(df) > 0 else 100
                )
        
        # Calculate agent-specific performance
        if 'agent_performance' in metrics:
            for agent_name, agent_data in metrics['agent_performance'].items():
                if agent_data:
                    df_agent = pd.DataFrame(agent_data)
                    
                    metrics['summary']['agent_performance'][agent_name] = {
                        'invocation_count': len(df_agent),
                        'avg_processing_time': df_agent['processing_time_ms'].mean(),
                        'avg_token_usage': df_agent['tokens_used'].mean(),
                        'success_rate': (
                            df_agent['success'].sum() / len(df_agent) * 100
                            if len(df_agent) > 0 else 100
                        )
                    }
    
    def generate_performance_report(self, metrics: Dict[str, Any]) -> Path:
        """Generate comprehensive performance report"""
        print("Generating performance report...")
        
        report = {
            'report_id': f"perf_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            'generated_at': datetime.now().isoformat(),
            'time_range': metrics['time_range'],
            'summary': metrics['summary'],
            'detailed_metrics': {
                'agent_performance': metrics.get('agent_performance', {}),
                'conversation_metrics': metrics.get('conversation_metrics', [])
            },
            'recommendations': self.generate_recommendations(metrics)
        }
        
        # Save report
        report_path = self.metrics_dir / f"performance_report_{report['report_id']}.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        # Generate visualizations
        self.generate_visualizations(metrics, report_path.parent)
        
        print(f"✅ Performance report saved to: {report_path}")
        return report_path
    
    def generate_recommendations(self, metrics: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on performance metrics"""
        recommendations = []
        
        summary = metrics['summary']
        
        # Check success rate
        if summary['success_rate'] < 95:
            recommendations.append(
                f"Success rate is {summary['success_rate']:.1f}%. "
                "Investigate frequent errors and improve error handling."
            )
        
        # Check response time
        if summary['avg_response_time'] > 5000:  # 5 seconds
            recommendations.append(
                f"Average response time is {summary['avg_response_time']:.0f}ms. "
                "Consider optimizing agent processing or adding caching."
            )
        
        # Check agent performance
        for agent_name, agent_perf in summary.get('agent_performance', {}).items():
            if agent_perf['success_rate'] < 90:
                recommendations.append(
                    f"Agent {agent_name} has low success rate: "
                    f"{agent_perf['success_rate']:.1f}%. Review agent logic."
                )
            
            if agent_perf['avg_processing_time'] > 3000:  # 3 seconds
                recommendations.append(
                    f"Agent {agent_name} is slow: "
                    f"{agent_perf['avg_processing_time']:.0f}ms avg processing time. "
                    "Optimize or consider asynchronous processing."
                )
        
        if not recommendations:
            recommendations.append("All systems performing within acceptable ranges.")
        
        return recommendations
    
    def generate_visualizations(self, metrics: Dict[str, Any], output_dir: Path):
        """Generate visualizations of performance metrics"""
        print("Generating visualizations...")
        
        # Set style
        plt.style.use('seaborn-v0_8-darkgrid')
        
        # 1. Agent Performance Bar Chart
        if metrics['summary'].get('agent_performance'):
            agents = list(metrics['summary']['agent_performance'].keys())
            success_rates = [
                perf['success_rate']
                for perf in metrics['summary']['agent_performance'].values()
            ]
            processing_times = [
                perf['avg_processing_time']
                for perf in metrics['summary']['agent_performance'].values()
            ]
            
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10))
            
            # Success rates
            bars1 = ax1.bar(agents, success_rates, color='skyblue')
            ax1.set_title('Agent Success Rates')
            ax1.set_ylabel('Success Rate (%)')
            ax1.set_ylim(0, 105)
            ax1.axhline(y=95, color='r', linestyle='--', alpha=0.5)
            
            # Add value labels
            for bar in bars1:
                height = bar.get_height()
                ax1.text(bar.get_x() + bar.get_width()/2., height + 1,
                        f'{height:.1f}%', ha='center', va='bottom')
            
            # Processing times
            bars2 = ax2.bar(agents, processing_times, color='lightcoral')
            ax2.set_title('Agent Average Processing Time')
            ax2.set_ylabel('Processing Time (ms)')
            ax2.set_xlabel('Agent')
            ax2.axhline(y=3000, color='r', linestyle='--', alpha=0.5)
            
            plt.tight_layout()
            plt.savefig(output_dir / 'agent_performance.png', dpi=300, bbox_inches='tight')
            plt.close()
        
        # 2. Response Time Distribution
        if 'conversation_metrics' in metrics and metrics['conversation_metrics']:
            conv_df = pd.DataFrame(metrics['conversation_metrics'])
            
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.hist(conv_df['avg_response_time_ms'], bins=30, 
                   color='lightgreen', edgecolor='black')
            ax.set_title('Response Time Distribution')
            ax.set_xlabel('Response Time (ms)')
            ax.set_ylabel('Frequency')
            ax.axvline(x=conv_df['avg_response_time_ms'].mean(), 
                      color='r', linestyle='--', 
                      label=f'Mean: {conv_df["avg_response_time_ms"].mean():.0f}ms')
            ax.legend()
            
            plt.tight_layout()
            plt.savefig(output_dir / 'response_time_distribution.png', 
                       dpi=300, bbox_inches='tight')
            plt.close()
        
        # 3. Error Analysis
        if 'conversation_metrics' in metrics and metrics['conversation_metrics']:
            conv_df = pd.DataFrame(metrics['conversation_metrics'])
            
            error_counts = conv_df['error_count'].value_counts().sort_index()
            
            fig, ax = plt.subplots(figsize=(8, 6))
            error_counts.plot(kind='bar', ax=ax, color='salmon')
            ax.set_title('Error Distribution in Conversations')
            ax.set_xlabel('Number of Errors')
            ax.set_ylabel('Number of Conversations')
            ax.set_xticklabels(ax.get_xticklabels(), rotation=0)
            
            # Add percentage labels
            total = error_counts.sum()
            for i, v in enumerate(error_counts):
                ax.text(i, v + 0.1, f'{v/total*100:.1f}%', 
                       ha='center', va='bottom')
            
            plt.tight_layout()
            plt.savefig(output_dir / 'error_distribution.png', 
                       dpi=300, bbox_inches='tight')
            plt.close()
        
        print(f"Visualizations saved to: {output_dir}")
    
    def run_monitoring(self, time_range: str = "24h", 
                      generate_report: bool = True):
        """Run complete monitoring pipeline"""
        print(f"=== Agent Performance Monitoring ===\n")
        
        # 1. Collect metrics
        metrics = self.collect_agent_metrics(time_range)
        
        # 2. Generate report
        if generate_report:
            report_path = self.generate_performance_report(metrics)
            
            # Print summary
            print(f"\n📊 Performance Summary ({time_range}):")
            print(f"  Total Conversations: {metrics['summary']['total_conversations']}")
            print(f"  Total Queries: {metrics['summary']['total_queries']}")
            print(f"  Average Response Time: {metrics['summary']['avg_response_time']:.0f}ms")
            print(f"  Success Rate: {metrics['summary']['success_rate']:.1f}%")
            print(f"  Total Errors: {metrics['summary']['total_errors']}")
            
            print(f"\n🔧 Recommendations:")
            for rec in metrics['summary'].get('recommendations', []):
                print(f"  • {rec}")
        
        return metrics

def main():
    parser = argparse.ArgumentParser(
        description='Monitor agent performance metrics'
    )
    parser.add_argument('--config', type=str,
                       default='../config/environments/production.yaml',
                       help='Configuration file path')
    parser.add_argument('--time-range', type=str, default='24h',
                       help='Time range for metrics (e.g., 24h, 7d)')
    parser.add_argument('--no-report', action='store_true',
                       help='Skip report generation')
    parser.add_argument('--continuous', action='store_true',
                       help='Run continuous monitoring')
    parser.add_argument('--interval', type=int, default=300,
                       help='Monitoring interval in seconds (for continuous mode)')
    
    args = parser.parse_args()
    
    monitor = AgentPerformanceMonitor(args.config)
    
    if args.continuous:
        import time
        print(f"Starting continuous monitoring (interval: {args.interval}s)...")
        try:
            while True:
                print(f"\n{'='*50}")
                print(f"Monitoring cycle: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                monitor.run_monitoring(args.time_range, not args.no_report)
                time.sleep(args.interval)
        except KeyboardInterrupt:
            print("\nContinuous monitoring stopped")
    else:
        monitor.run_monitoring(args.time_range, not args.no_report)

if __name__ == "__main__":
    main()