# Business metrics
# src/monitoring/metrics/business_metrics.py
"""
Business metrics for banking-specific KPIs
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
import asyncio
from collections import defaultdict
from decimal import Decimal


class MetricType(Enum):
    """Business metric types"""

    CUSTOMER_SATISFACTION = "customer_satisfaction"
    QUERY_VOLUME = "query_volume"
    RESOLUTION_RATE = "resolution_rate"
    FIRST_CONTACT_RESOLUTION = "first_contact_resolution"
    AVERAGE_HANDLE_TIME = "average_handle_time"
    COST_PER_QUERY = "cost_per_query"
    AGENT_UTILIZATION = "agent_utilization"
    CONVERSION_RATE = "conversion_rate"
    RETENTION_RATE = "retention_rate"


@dataclass
class BusinessMetric:
    """Business metric data point"""

    metric_type: MetricType
    value: float
    timestamp: datetime
    dimensions: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CustomerSatisfactionScore:
    """Customer satisfaction score (CSAT)"""

    score: float  # 1-5 scale
    response_count: int
    timestamp: datetime
    channel: str  # chat, voice, email
    agent_id: Optional[str] = None
    feedback_text: Optional[str] = None

    @property
    def percentage(self) -> float:
        """Convert to percentage"""
        return (self.score / 5) * 100


class BusinessMetricsCollector:
    """Collects and analyzes business metrics"""

    def __init__(self):
        self.metrics: Dict[MetricType, List[BusinessMetric]] = defaultdict(list)
        self.csat_scores: List[CustomerSatisfactionScore] = []

        # Initialize storage for time-series data
        self.hourly_metrics: Dict[str, Dict] = defaultdict(dict)
        self.daily_metrics: Dict[str, Dict] = defaultdict(dict)

        # Business rules and thresholds
        self.thresholds = {
            MetricType.CUSTOMER_SATISFACTION: {"warning": 70, "critical": 60},
            MetricType.RESOLUTION_RATE: {"warning": 85, "critical": 75},
            MetricType.FIRST_CONTACT_RESOLUTION: {"warning": 70, "critical": 60},
            # seconds
            MetricType.AVERAGE_HANDLE_TIME: {"warning": 600, "critical": 900},
            # USD
            MetricType.COST_PER_QUERY: {"warning": 5.0, "critical": 10.0},
        }

    def record_csat(
        self,
        score: float,
        channel: str,
        agent_id: Optional[str] = None,
        feedback_text: Optional[str] = None,
    ):
        """Record customer satisfaction score"""
        csat = CustomerSatisfactionScore(
            score=score,
            response_count=1,
            timestamp=datetime.now(timezone.utc),
            channel=channel,
            agent_id=agent_id,
            feedback_text=feedback_text,
        )
        self.csat_scores.append(csat)

        # Also record as business metric
        self.record_metric(
            MetricType.CUSTOMER_SATISFACTION,
            csat.percentage,
            dimensions={"channel": channel, "agent_id": agent_id or "system"},
        )

    def record_metric(
        self,
        metric_type: MetricType,
        value: float,
        dimensions: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Record a business metric"""
        metric = BusinessMetric(
            metric_type=metric_type,
            value=value,
            timestamp=datetime.now(timezone.utc),
            dimensions=dimensions or {},
            metadata=metadata or {},
        )
        self.metrics[metric_type].append(metric)

        # Update aggregated metrics
        self._update_aggregated_metrics(metric)

    def _update_aggregated_metrics(self, metric: BusinessMetric):
        """Update hourly and daily aggregated metrics"""
        hour_key = metric.timestamp.strftime("%Y-%m-%d-%H")
        day_key = metric.timestamp.strftime("%Y-%m-%d")

        # Update hourly
        if hour_key not in self.hourly_metrics:
            self.hourly_metrics[hour_key] = {
                "start_time": metric.timestamp.replace(minute=0, second=0, microsecond=0),
                "end_time": metric.timestamp.replace(minute=59, second=59, microsecond=999999),
                "metrics": defaultdict(list),
            }

        self.hourly_metrics[hour_key]["metrics"][metric.metric_type.value].append(metric.value)

        # Update daily
        if day_key not in self.daily_metrics:
            self.daily_metrics[day_key] = {
                "date": metric.timestamp.date(),
                "metrics": defaultdict(list),
            }

        self.daily_metrics[day_key]["metrics"][metric.metric_type.value].append(metric.value)

    def record_query_metrics(
        self,
        query_type: str,
        resolution_status: str,
        handle_time_seconds: float,
        first_contact_resolution: bool,
        agent_id: Optional[str] = None,
        cost: Optional[float] = None,
    ):
        """Record comprehensive query metrics"""
        # Record query volume
        self.record_metric(
            MetricType.QUERY_VOLUME,
            1,
            dimensions={
                "query_type": query_type,
                "resolution_status": resolution_status,
                "agent_id": agent_id or "system",
            },
        )

        # Record resolution rate if resolved
        if resolution_status == "resolved":
            self.record_metric(
                MetricType.RESOLUTION_RATE,
                100,  # 100% for this query
                dimensions={"query_type": query_type, "agent_id": agent_id or "system"},
            )

        # Record first contact resolution
        if first_contact_resolution:
            self.record_metric(
                MetricType.FIRST_CONTACT_RESOLUTION,
                100,
                dimensions={"query_type": query_type, "agent_id": agent_id or "system"},
            )

        # Record average handle time
        self.record_metric(
            MetricType.AVERAGE_HANDLE_TIME,
            handle_time_seconds,
            dimensions={"query_type": query_type, "agent_id": agent_id or "system"},
        )

        # Record cost if available
        if cost is not None:
            self.record_metric(
                MetricType.COST_PER_QUERY,
                cost,
                dimensions={"query_type": query_type, "agent_id": agent_id or "system"},
            )

    def get_csat_summary(
        self,
        time_window_hours: Optional[int] = None,
        channel: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get CSAT summary"""
        filtered_scores = self.csat_scores

        # Apply filters
        if time_window_hours:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            filtered_scores = [s for s in filtered_scores if s.timestamp >= cutoff]

        if channel:
            filtered_scores = [s for s in filtered_scores if s.channel == channel]

        if agent_id:
            filtered_scores = [s for s in filtered_scores if s.agent_id == agent_id]

        if not filtered_scores:
            return {"total_responses": 0, "average_score": 0, "average_percentage": 0}

        total_score = sum(s.score for s in filtered_scores)
        total_responses = len(filtered_scores)
        average_score = total_score / total_responses
        average_percentage = (average_score / 5) * 100

        # Calculate score distribution
        score_distribution = {i: 0 for i in range(1, 6)}
        for score in filtered_scores:
            rounded_score = round(score.score)
            score_distribution[rounded_score] = score_distribution.get(rounded_score, 0) + 1

        return {
            "total_responses": total_responses,
            "average_score": average_score,
            "average_percentage": average_percentage,
            "score_distribution": score_distribution,
            "threshold_warning": self.thresholds[MetricType.CUSTOMER_SATISFACTION]["warning"],
            "threshold_critical": self.thresholds[MetricType.CUSTOMER_SATISFACTION]["critical"],
            "status": (
                "good"
                if average_percentage >= 70
                else "warning" if average_percentage >= 60 else "critical"
            ),
        }

    def get_metric_summary(
        self, metric_type: MetricType, time_window_hours: Optional[int] = None, **dimensions
    ) -> Dict[str, Any]:
        """Get summary for a specific metric"""
        metrics = self.metrics.get(metric_type, [])

        # Apply filters
        if time_window_hours:
            cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
            metrics = [m for m in metrics if m.timestamp >= cutoff]

        if dimensions:
            metrics = [
                m for m in metrics if all(m.dimensions.get(k) == v for k, v in dimensions.items())
            ]

        if not metrics:
            return {"count": 0, "average": 0, "min": 0, "max": 0, "total": 0}

        values = [m.value for m in metrics]

        return {
            "count": len(metrics),
            "average": sum(values) / len(values),
            "min": min(values),
            "max": max(values),
            "total": sum(values),
            "latest_value": metrics[-1].value,
            "latest_timestamp": metrics[-1].timestamp.isoformat() + "Z",
        }

    def get_business_dashboard(self) -> Dict[str, Any]:
        """Get comprehensive business dashboard"""
        # Get time windows
        last_hour = datetime.now(timezone.utc) - timedelta(hours=1)
        last_24_hours = datetime.now(timezone.utc) - timedelta(hours=24)
        last_7_days = datetime.now(timezone.utc) - timedelta(days=7)

        # Calculate key metrics
        csat_last_hour = self.get_csat_summary(time_window_hours=1)
        csat_last_24h = self.get_csat_summary(time_window_hours=24)

        query_volume_last_hour = self.get_metric_summary(
            MetricType.QUERY_VOLUME, time_window_hours=1
        )
        query_volume_last_24h = self.get_metric_summary(
            MetricType.QUERY_VOLUME, time_window_hours=24
        )

        resolution_rate_last_24h = self.get_metric_summary(
            MetricType.RESOLUTION_RATE, time_window_hours=24
        )

        avg_handle_time_last_24h = self.get_metric_summary(
            MetricType.AVERAGE_HANDLE_TIME, time_window_hours=24
        )

        # Calculate trends
        recent_query_types = self._analyze_query_types(last_24_hours)
        peak_hours = self._identify_peak_hours(last_7_days)

        # Generate insights
        insights = self._generate_business_insights()

        return {
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "time_periods": {
                "last_hour": last_hour.isoformat() + "Z",
                "last_24_hours": last_24_hours.isoformat() + "Z",
                "last_7_days": last_7_days.isoformat() + "Z",
            },
            "key_metrics": {
                "customer_satisfaction": {
                    "last_hour": csat_last_hour,
                    "last_24_hours": csat_last_24h,
                    "trend": (
                        "improving"
                        if csat_last_hour.get("average_percentage", 0)
                        > csat_last_24h.get("average_percentage", 0)
                        else "declining"
                    ),
                },
                "query_volume": {
                    "last_hour": query_volume_last_hour,
                    "last_24_hours": query_volume_last_24h,
                    "average_per_hour": query_volume_last_24h.get("average", 0) / 24,
                },
                "resolution_rate": {
                    "last_24_hours": resolution_rate_last_24h,
                    "status": (
                        "good"
                        if resolution_rate_last_24h.get("average", 0) >= 85
                        else (
                            "warning"
                            if resolution_rate_last_24h.get("average", 0) >= 75
                            else "critical"
                        )
                    ),
                },
                "efficiency": {
                    "average_handle_time_seconds": avg_handle_time_last_24h.get("average", 0),
                    "status": (
                        "good"
                        if avg_handle_time_last_24h.get("average", 0) <= 600
                        else (
                            "warning"
                            if avg_handle_time_last_24h.get("average", 0) <= 900
                            else "critical"
                        )
                    ),
                },
            },
            "analysis": {
                "top_query_types": recent_query_types,
                "peak_hours": peak_hours,
                "agent_performance": self._get_agent_performance_summary(last_24_hours),
            },
            "insights": insights,
            "alerts": self._generate_business_alerts(),
        }

    def _analyze_query_types(self, since: datetime) -> List[Dict[str, Any]]:
        """Analyze query types distribution"""
        recent_metrics = [
            m for m in self.metrics.get(MetricType.QUERY_VOLUME, []) if m.timestamp >= since
        ]

        query_type_counts = defaultdict(int)
        for metric in recent_metrics:
            query_type = metric.dimensions.get("query_type", "unknown")
            query_type_counts[query_type] += int(metric.value)

        total = sum(query_type_counts.values())
        if total == 0:
            return []

        return [
            {"query_type": query_type, "count": count, "percentage": (count / total) * 100}
            for query_type, count in sorted(
                query_type_counts.items(), key=lambda x: x[1], reverse=True
            )[
                :10
            ]  # Top 10 query types
        ]

    def _identify_peak_hours(self, since: datetime) -> List[Dict[str, Any]]:
        """Identify peak activity hours"""
        hourly_counts = defaultdict(int)

        for metric in self.metrics.get(MetricType.QUERY_VOLUME, []):
            if metric.timestamp >= since:
                hour_key = metric.timestamp.strftime("%H:00")
                hourly_counts[hour_key] += int(metric.value)

        if not hourly_counts:
            return []

        # Get top 3 peak hours
        peak_hours = sorted(hourly_counts.items(), key=lambda x: x[1], reverse=True)[:3]

        return [{"hour": hour, "query_count": count, "is_peak": True} for hour, count in peak_hours]

    def _get_agent_performance_summary(self, since: datetime) -> Dict[str, Any]:
        """Get agent performance summary"""
        agent_metrics = defaultdict(
            lambda: {
                "query_count": 0,
                "resolution_rate_sum": 0,
                "resolution_rate_count": 0,
                "handle_time_sum": 0,
                "handle_time_count": 0,
                "csat_sum": 0,
                "csat_count": 0,
            }
        )

        # Collect agent metrics
        for metric_type, metrics_list in self.metrics.items():
            for metric in metrics_list:
                if metric.timestamp >= since:
                    agent_id = metric.dimensions.get("agent_id")
                    if agent_id and agent_id != "system":
                        agent_data = agent_metrics[agent_id]

                        if metric_type == MetricType.QUERY_VOLUME:
                            agent_data["query_count"] += int(metric.value)
                        elif metric_type == MetricType.RESOLUTION_RATE:
                            agent_data["resolution_rate_sum"] += metric.value
                            agent_data["resolution_rate_count"] += 1
                        elif metric_type == MetricType.AVERAGE_HANDLE_TIME:
                            agent_data["handle_time_sum"] += metric.value
                            agent_data["handle_time_count"] += 1

        # Calculate averages
        agent_performance = {}
        for agent_id, data in agent_metrics.items():
            if data["query_count"] > 0:
                agent_performance[agent_id] = {
                    "query_count": data["query_count"],
                    "average_resolution_rate": (
                        data["resolution_rate_sum"] / data["resolution_rate_count"]
                        if data["resolution_rate_count"] > 0
                        else 0
                    ),
                    "average_handle_time": (
                        data["handle_time_sum"] / data["handle_time_count"]
                        if data["handle_time_count"] > 0
                        else 0
                    ),
                }

        return agent_performance

    def _generate_business_insights(self) -> List[Dict[str, Any]]:
        """Generate business insights from metrics"""
        insights = []

        # Check CSAT trend
        csat_last_hour = self.get_csat_summary(time_window_hours=1)
        csat_last_24h = self.get_csat_summary(time_window_hours=24)

        if csat_last_hour.get("average_percentage", 0) < 70:
            insights.append(
                {
                    "type": "customer_satisfaction",
                    "severity": "warning",
                    "message": "Customer satisfaction is below target (70%). Consider reviewing recent interactions.",
                    "suggestion": "Analyze low-scoring interactions for improvement opportunities.",
                }
            )

        # Check resolution rate
        resolution_rate = self.get_metric_summary(MetricType.RESOLUTION_RATE, time_window_hours=24)

        if resolution_rate.get("average", 0) < 85:
            insights.append(
                {
                    "type": "resolution_rate",
                    "severity": "warning",
                    "message": f"Resolution rate is {resolution_rate.get('average', 0):.1f}%, below target of 85%.",
                    "suggestion": "Review unresolved queries and provide additional training to agents.",
                }
            )

        # Check peak hours vs staffing
        peak_hours = self._identify_peak_hours(datetime.now(timezone.utc) - timedelta(days=7))
        if peak_hours:
            busiest_hour = peak_hours[0]
            insights.append(
                {
                    "type": "peak_activity",
                    "severity": "info",
                    "message": f"Peak activity hour is {busiest_hour['hour']} with {busiest_hour['query_count']} queries.",
                    "suggestion": "Ensure adequate agent coverage during peak hours.",
                }
            )

        return insights

    def _generate_business_alerts(self) -> List[Dict[str, Any]]:
        """Generate business alerts based on thresholds"""
        alerts = []

        # Check all thresholds
        for metric_type, threshold_values in self.thresholds.items():
            recent_metrics = self.get_metric_summary(metric_type, time_window_hours=1)
            average_value = recent_metrics.get("average", 0)

            if average_value <= threshold_values["critical"]:
                alerts.append(
                    {
                        "type": f"critical_{metric_type.value}",
                        "severity": "critical",
                        "metric": metric_type.value,
                        "current_value": average_value,
                        "threshold": threshold_values["critical"],
                        "message": f"{metric_type.value.replace('_', ' ').title()} is critically low: {average_value:.1f}",
                    }
                )
            elif average_value <= threshold_values["warning"]:
                alerts.append(
                    {
                        "type": f"warning_{metric_type.value}",
                        "severity": "warning",
                        "metric": metric_type.value,
                        "current_value": average_value,
                        "threshold": threshold_values["warning"],
                        "message": f"{metric_type.value.replace('_', ' ').title()} is below warning threshold: {average_value:.1f}",
                    }
                )

        return alerts
