# Alert rules
# src/monitoring/alerting/alert_rules.py
"""
Alert rules and conditions for monitoring system
"""

from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
import re
import json


class AlertSeverity(Enum):
    """Alert severity levels"""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class AlertCondition(Enum):
    """Alert condition types"""

    GREATER_THAN = "greater_than"
    GREATER_THAN_OR_EQUAL = "greater_than_or_equal"
    LESS_THAN = "less_than"
    LESS_THAN_OR_EQUAL = "less_than_or_equal"
    EQUAL = "equal"
    NOT_EQUAL = "not_equal"
    CONTAINS = "contains"
    NOT_CONTAINS = "not_contains"
    MATCHES_PATTERN = "matches_pattern"
    CHANGED_BY_PERCENT = "changed_by_percent"
    INCREASING_TREND = "increasing_trend"
    DECREASING_TREND = "decreasing_trend"


@dataclass
class AlertRule:
    """Alert rule definition"""

    rule_id: str
    name: str
    description: str
    metric_name: str
    condition: AlertCondition
    threshold: float
    severity: AlertSeverity
    evaluation_window_minutes: int = 5
    cooldown_minutes: int = 15
    enabled: bool = True
    tags: List[str] = field(default_factory=list)
    notification_channels: List[str] = field(default_factory=list)
    custom_properties: Dict[str, Any] = field(default_factory=dict)

    def evaluate(self, current_value: float, previous_value: Optional[float] = None) -> bool:
        """Evaluate if the alert condition is met"""
        if not self.enabled:
            return False

        if self.condition == AlertCondition.GREATER_THAN:
            return current_value > self.threshold
        elif self.condition == AlertCondition.GREATER_THAN_OR_EQUAL:
            return current_value >= self.threshold
        elif self.condition == AlertCondition.LESS_THAN:
            return current_value < self.threshold
        elif self.condition == AlertCondition.LESS_THAN_OR_EQUAL:
            return current_value <= self.threshold
        elif self.condition == AlertCondition.EQUAL:
            return current_value == self.threshold
        elif self.condition == AlertCondition.NOT_EQUAL:
            return current_value != self.threshold
        elif self.condition == AlertCondition.CHANGED_BY_PERCENT and previous_value:
            change_percent = ((current_value - previous_value) / previous_value) * 100
            return abs(change_percent) >= self.threshold
        elif self.condition == AlertCondition.INCREASING_TREND and previous_value:
            return (
                current_value > previous_value
                and (current_value - previous_value) >= self.threshold
            )
        elif self.condition == AlertCondition.DECREASING_TREND and previous_value:
            return (
                current_value < previous_value
                and (previous_value - current_value) >= self.threshold
            )

        return False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "rule_id": self.rule_id,
            "name": self.name,
            "description": self.description,
            "metric_name": self.metric_name,
            "condition": self.condition.value,
            "threshold": self.threshold,
            "severity": self.severity.value,
            "evaluation_window_minutes": self.evaluation_window_minutes,
            "cooldown_minutes": self.cooldown_minutes,
            "enabled": self.enabled,
            "tags": self.tags,
            "notification_channels": self.notification_channels,
            "custom_properties": self.custom_properties,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AlertRule":
        """Create from dictionary"""
        return cls(
            rule_id=data["rule_id"],
            name=data["name"],
            description=data["description"],
            metric_name=data["metric_name"],
            condition=AlertCondition(data["condition"]),
            threshold=data["threshold"],
            severity=AlertSeverity(data["severity"]),
            evaluation_window_minutes=data.get("evaluation_window_minutes", 5),
            cooldown_minutes=data.get("cooldown_minutes", 15),
            enabled=data.get("enabled", True),
            tags=data.get("tags", []),
            notification_channels=data.get("notification_channels", []),
            custom_properties=data.get("custom_properties", {}),
        )


@dataclass
class Alert:
    """Alert instance"""

    alert_id: str
    rule_id: str
    severity: AlertSeverity
    message: str
    metric_name: str
    current_value: float
    threshold: float
    triggered_at: datetime
    resolved_at: Optional[datetime] = None
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    additional_info: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_resolved(self) -> bool:
        """Check if alert is resolved"""
        return self.resolved_at is not None

    @property
    def is_active(self) -> bool:
        """Check if alert is active"""
        return not self.is_resolved

    def resolve(self):
        """Mark alert as resolved"""
        self.resolved_at = datetime.now(timezone.utc)

    def acknowledge(self, user_id: str):
        """Acknowledge the alert"""
        self.acknowledged = True
        self.acknowledged_by = user_id
        self.acknowledged_at = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = {
            "alert_id": self.alert_id,
            "rule_id": self.rule_id,
            "severity": self.severity.value,
            "message": self.message,
            "metric_name": self.metric_name,
            "current_value": self.current_value,
            "threshold": self.threshold,
            "triggered_at": self.triggered_at.isoformat() + "Z",
            "resolved_at": self.resolved_at.isoformat() + "Z" if self.resolved_at else None,
            "acknowledged": self.acknowledged,
            "acknowledged_by": self.acknowledged_by,
            "acknowledged_at": (
                self.acknowledged_at.isoformat() + "Z" if self.acknowledged_at else None
            ),
            "additional_info": self.additional_info,
        }
        return result


class AlertRuleManager:
    """Manages alert rules and evaluations"""

    def __init__(self):
        self.rules: Dict[str, AlertRule] = {}
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.metric_history: Dict[str, List[tuple[datetime, float]]] = {}

        # Load default rules
        self._load_default_rules()

    def _load_default_rules(self):
        """Load default alert rules for banking system"""
        default_rules = [
            # System performance rules
            AlertRule(
                rule_id="high_cpu_usage",
                name="High CPU Usage",
                description="CPU usage exceeds threshold",
                metric_name="system.cpu.percent",
                condition=AlertCondition.GREATER_THAN,
                threshold=80.0,
                severity=AlertSeverity.WARNING,
                evaluation_window_minutes=2,
                tags=["system", "performance", "cpu"],
            ),
            AlertRule(
                rule_id="critical_cpu_usage",
                name="Critical CPU Usage",
                description="CPU usage critically high",
                metric_name="system.cpu.percent",
                condition=AlertCondition.GREATER_THAN,
                threshold=90.0,
                severity=AlertSeverity.CRITICAL,
                evaluation_window_minutes=1,
                tags=["system", "performance", "cpu"],
            ),
            AlertRule(
                rule_id="high_memory_usage",
                name="High Memory Usage",
                description="Memory usage exceeds threshold",
                metric_name="system.memory.percent",
                condition=AlertCondition.GREATER_THAN,
                threshold=85.0,
                severity=AlertSeverity.WARNING,
                tags=["system", "performance", "memory"],
            ),
            # Application performance rules
            AlertRule(
                rule_id="high_response_time",
                name="High Response Time",
                description="Average response time too high",
                metric_name="application.response.time",
                condition=AlertCondition.GREATER_THAN,
                threshold=5000.0,  # 5 seconds
                severity=AlertSeverity.WARNING,
                tags=["application", "performance", "response-time"],
            ),
            AlertRule(
                rule_id="high_error_rate",
                name="High Error Rate",
                description="Error rate exceeds threshold",
                metric_name="application.error.rate",
                condition=AlertCondition.GREATER_THAN,
                threshold=5.0,  # 5%
                severity=AlertSeverity.CRITICAL,
                tags=["application", "errors", "availability"],
            ),
            # Business metrics rules
            AlertRule(
                rule_id="low_customer_satisfaction",
                name="Low Customer Satisfaction",
                description="Customer satisfaction score below threshold",
                metric_name="business.customer_satisfaction.percentage",
                condition=AlertCondition.LESS_THAN,
                threshold=70.0,  # 70%
                severity=AlertSeverity.WARNING,
                tags=["business", "customer-satisfaction", "csat"],
            ),
            AlertRule(
                rule_id="low_resolution_rate",
                name="Low Resolution Rate",
                description="Query resolution rate below threshold",
                metric_name="business.resolution_rate.percentage",
                condition=AlertCondition.LESS_THAN,
                threshold=85.0,  # 85%
                severity=AlertSeverity.WARNING,
                tags=["business", "resolution-rate", "efficiency"],
            ),
            # Agent-specific rules
            AlertRule(
                rule_id="agent_high_failure_rate",
                name="Agent High Failure Rate",
                description="Agent failure rate exceeds threshold",
                metric_name="agent.failure_rate.percentage",
                condition=AlertCondition.GREATER_THAN,
                threshold=10.0,  # 10%
                severity=AlertSeverity.WARNING,
                tags=["agent", "failure-rate", "reliability"],
            ),
            AlertRule(
                rule_id="agent_unresponsive",
                name="Agent Unresponsive",
                description="Agent not responding to requests",
                metric_name="agent.response.time",
                condition=AlertCondition.GREATER_THAN,
                threshold=30000.0,  # 30 seconds
                severity=AlertSeverity.CRITICAL,
                tags=["agent", "availability", "timeout"],
            ),
            # Security rules
            AlertRule(
                rule_id="high_failed_login",
                name="High Failed Login Attempts",
                description="Multiple failed login attempts detected",
                metric_name="security.failed_logins.count",
                condition=AlertCondition.GREATER_THAN,
                threshold=5.0,  # 5 attempts
                severity=AlertSeverity.ERROR,
                evaluation_window_minutes=1,
                tags=["security", "authentication", "login"],
            ),
            AlertRule(
                rule_id="suspicious_activity",
                name="Suspicious Activity Detected",
                description="Unusual pattern detected in user activity",
                metric_name="security.suspicious_activity.count",
                condition=AlertCondition.GREATER_THAN,
                threshold=3.0,
                severity=AlertSeverity.CRITICAL,
                tags=["security", "fraud", "suspicious"],
            ),
        ]

        for rule in default_rules:
            self.add_rule(rule)

    def add_rule(self, rule: AlertRule):
        """Add an alert rule"""
        self.rules[rule.rule_id] = rule
        print(f"Added alert rule: {rule.name}")

    def remove_rule(self, rule_id: str) -> bool:
        """Remove an alert rule"""
        if rule_id in self.rules:
            del self.rules[rule_id]
            print(f"Removed alert rule: {rule_id}")
            return True
        return False

    def update_rule(self, rule_id: str, **updates) -> bool:
        """Update an alert rule"""
        if rule_id not in self.rules:
            return False

        rule = self.rules[rule_id]

        for key, value in updates.items():
            if hasattr(rule, key):
                setattr(rule, key, value)

        return True

    def get_rule(self, rule_id: str) -> Optional[AlertRule]:
        """Get an alert rule by ID"""
        return self.rules.get(rule_id)

    def get_all_rules(self) -> List[AlertRule]:
        """Get all alert rules"""
        return list(self.rules.values())

    def get_rules_by_tag(self, tag: str) -> List[AlertRule]:
        """Get alert rules by tag"""
        return [rule for rule in self.rules.values() if tag in rule.tags]

    def record_metric(self, metric_name: str, value: float, timestamp: Optional[datetime] = None):
        """Record a metric value for evaluation"""
        if timestamp is None:
            timestamp = datetime.now(timezone.utc)

        if metric_name not in self.metric_history:
            self.metric_history[metric_name] = []

        self.metric_history[metric_name].append((timestamp, value))

        # Keep only last 24 hours of data
        cutoff = timestamp - timedelta(hours=24)
        self.metric_history[metric_name] = [
            (ts, val) for ts, val in self.metric_history[metric_name] if ts >= cutoff
        ]

        # Evaluate rules for this metric
        self._evaluate_metric(metric_name, value, timestamp)

    def _evaluate_metric(self, metric_name: str, current_value: float, timestamp: datetime):
        """Evaluate all rules for a metric"""
        relevant_rules = [
            rule for rule in self.rules.values() if rule.metric_name == metric_name and rule.enabled
        ]

        for rule in relevant_rules:
            # Check cooldown for this rule
            if self._is_in_cooldown(rule.rule_id, timestamp):
                continue

            # Get previous value for trend analysis
            previous_value = self._get_previous_value(
                metric_name, rule.evaluation_window_minutes, timestamp
            )

            # Evaluate rule
            if rule.evaluate(current_value, previous_value):
                self._trigger_alert(rule, current_value, timestamp)

    def _get_previous_value(
        self, metric_name: str, window_minutes: int, current_time: datetime
    ) -> Optional[float]:
        """Get previous metric value within time window"""
        if metric_name not in self.metric_history:
            return None

        cutoff = current_time - timedelta(minutes=window_minutes)

        # Find values within the window
        window_values = [
            value
            for timestamp, value in self.metric_history[metric_name]
            if cutoff <= timestamp < current_time
        ]

        if not window_values:
            return None

        # Return average of values in window
        return sum(window_values) / len(window_values)

    def _is_in_cooldown(self, rule_id: str, current_time: datetime) -> bool:
        """Check if rule is in cooldown period"""
        # Check active alerts for this rule
        for alert in self.active_alerts.values():
            if alert.rule_id == rule_id and alert.is_active:
                # Check if within cooldown period
                rule = self.rules.get(rule_id)
                if rule:
                    cooldown_end = alert.triggered_at + timedelta(minutes=rule.cooldown_minutes)
                    if current_time < cooldown_end:
                        return True

        return False

    def _trigger_alert(self, rule: AlertRule, current_value: float, timestamp: datetime):
        """Trigger a new alert"""
        import uuid

        alert_id = f"alert_{uuid.uuid4().hex}"

        # Create alert message
        message = self._create_alert_message(rule, current_value)

        alert = Alert(
            alert_id=alert_id,
            rule_id=rule.rule_id,
            severity=rule.severity,
            message=message,
            metric_name=rule.metric_name,
            current_value=current_value,
            threshold=rule.threshold,
            triggered_at=timestamp,
            additional_info={
                "condition": rule.condition.value,
                "evaluation_window": rule.evaluation_window_minutes,
                "tags": rule.tags,
                "custom_properties": rule.custom_properties,
            },
        )

        self.active_alerts[alert_id] = alert
        self.alert_history.append(alert)

        print(f"ALERT TRIGGERED: {alert.severity.value.upper()} - {alert.message}")

        # Return alert for notification handling
        return alert

    def _create_alert_message(self, rule: AlertRule, current_value: float) -> str:
        """Create alert message from rule and value"""
        metric_display = rule.metric_name.replace("_", " ").title()

        if rule.condition == AlertCondition.GREATER_THAN:
            return (
                f"{metric_display} is {current_value:.1f}, above threshold of {rule.threshold:.1f}"
            )
        elif rule.condition == AlertCondition.LESS_THAN:
            return (
                f"{metric_display} is {current_value:.1f}, below threshold of {rule.threshold:.1f}"
            )
        elif rule.condition == AlertCondition.CHANGED_BY_PERCENT:
            return f"{metric_display} changed by {current_value:.1f}%, exceeding threshold of {rule.threshold:.1f}%"
        else:
            return f"{metric_display} condition met: {rule.condition.value} {rule.threshold}"

    def resolve_alert(self, alert_id: str) -> bool:
        """Resolve an active alert"""
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.resolve()
            del self.active_alerts[alert_id]
            print(f"Alert resolved: {alert_id}")
            return True
        return False

    def acknowledge_alert(self, alert_id: str, user_id: str) -> bool:
        """Acknowledge an alert"""
        if alert_id in self.active_alerts:
            alert = self.active_alerts[alert_id]
            alert.acknowledge(user_id)
            return True
        return False

    def get_active_alerts(self) -> List[Alert]:
        """Get all active alerts"""
        return list(self.active_alerts.values())

    def get_alert_history(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        rule_id: Optional[str] = None,
        severity: Optional[AlertSeverity] = None,
    ) -> List[Alert]:
        """Get alert history with filters"""
        filtered = self.alert_history

        if start_time:
            filtered = [alert for alert in filtered if alert.triggered_at >= start_time]

        if end_time:
            filtered = [alert for alert in filtered if alert.triggered_at <= end_time]

        if rule_id:
            filtered = [alert for alert in filtered if alert.rule_id == rule_id]

        if severity:
            filtered = [alert for alert in filtered if alert.severity == severity]

        return sorted(filtered, key=lambda a: a.triggered_at, reverse=True)

    def get_alert_statistics(self, time_window_hours: int = 24) -> Dict[str, Any]:
        """Get alert statistics"""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)

        recent_alerts = [alert for alert in self.alert_history if alert.triggered_at >= cutoff]

        active_alerts = self.get_active_alerts()

        # Count by severity
        severity_counts = {}
        for alert in recent_alerts:
            severity = alert.severity.value
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        # Count by rule
        rule_counts = {}
        for alert in recent_alerts:
            rule_id = alert.rule_id
            rule_counts[rule_id] = rule_counts.get(rule_id, 0) + 1

        # Average resolution time
        resolved_alerts = [alert for alert in recent_alerts if alert.is_resolved]
        resolution_times = []

        for alert in resolved_alerts:
            if alert.resolved_at:
                resolution_time = (alert.resolved_at - alert.triggered_at).total_seconds()
                resolution_times.append(resolution_time)

        avg_resolution_time = (
            sum(resolution_times) / len(resolution_times) if resolution_times else 0
        )

        return {
            "time_window_hours": time_window_hours,
            "total_alerts": len(recent_alerts),
            "active_alerts": len(active_alerts),
            "severity_distribution": severity_counts,
            "rule_distribution": rule_counts,
            "average_resolution_time_seconds": avg_resolution_time,
            "acknowledgement_rate": (
                len([a for a in recent_alerts if a.acknowledged]) / len(recent_alerts) * 100
                if recent_alerts
                else 0
            ),
            "top_rules": sorted(rule_counts.items(), key=lambda x: x[1], reverse=True)[:5],
        }

    def export_rules(self, file_path: str) -> bool:
        """Export rules to JSON file"""
        try:
            rules_data = [rule.to_dict() for rule in self.rules.values()]

            with open(file_path, "w") as f:
                json.dump(rules_data, f, indent=2)

            print(f"Exported {len(rules_data)} rules to {file_path}")
            return True
        except Exception as e:
            print(f"Failed to export rules: {e}")
            return False

    def import_rules(self, file_path: str) -> bool:
        """Import rules from JSON file"""
        try:
            with open(file_path, "r") as f:
                rules_data = json.load(f)

            imported_count = 0
            for rule_data in rules_data:
                try:
                    rule = AlertRule.from_dict(rule_data)
                    self.add_rule(rule)
                    imported_count += 1
                except Exception as e:
                    print(f"Failed to import rule: {e}")
                    continue

            print(f"Imported {imported_count} rules from {file_path}")
            return True
        except Exception as e:
            print(f"Failed to import rules: {e}")
            return False


class LogAlertRule(AlertRule):
    """Specialized alert rule for log patterns"""

    def __init__(
        self,
        rule_id: str,
        name: str,
        description: str,
        log_pattern: str,
        severity: AlertSeverity,
        log_source: str = "application",
        count_threshold: int = 1,
        evaluation_window_minutes: int = 5,
        **kwargs,
    ):
        super().__init__(
            rule_id=rule_id,
            name=name,
            description=description,
            metric_name=f"log.{log_source}.pattern_matches",
            condition=AlertCondition.GREATER_THAN_OR_EQUAL,
            threshold=count_threshold,
            severity=severity,
            evaluation_window_minutes=evaluation_window_minutes,
            **kwargs,
        )
        self.log_pattern = log_pattern
        self.log_source = log_source

    def evaluate_log(self, log_message: str) -> bool:
        """Check if log message matches the pattern"""
        try:
            return bool(re.search(self.log_pattern, log_message, re.IGNORECASE))
        except re.error:
            # If pattern is invalid, treat as string contains
            return self.log_pattern.lower() in log_message.lower()


class CompositeAlertRule(AlertRule):
    """Alert rule that combines multiple conditions"""

    def __init__(
        self,
        rule_id: str,
        name: str,
        description: str,
        sub_rules: List[AlertRule],
        operator: str = "AND",  # "AND" or "OR"
        severity: AlertSeverity = AlertSeverity.WARNING,
        **kwargs,
    ):
        super().__init__(
            rule_id=rule_id,
            name=name,
            description=description,
            metric_name="composite",  # Will be evaluated differently
            condition=AlertCondition.EQUAL,  # Not used directly
            threshold=1.0,
            severity=severity,
            **kwargs,
        )
        self.sub_rules = sub_rules
        self.operator = operator

    def evaluate(self, metric_values: Dict[str, float]) -> bool:
        """Evaluate composite rule"""
        if not self.enabled:
            return False

        results = []
        for sub_rule in self.sub_rules:
            metric_name = sub_rule.metric_name
            if metric_name in metric_values:
                result = sub_rule.evaluate(metric_values[metric_name])
                results.append(result)

        if self.operator == "AND":
            return all(results)
        elif self.operator == "OR":
            return any(results)
        else:
            return False
