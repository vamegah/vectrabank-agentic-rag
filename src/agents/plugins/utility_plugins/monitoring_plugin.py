# Monitoring plugin
"""
Monitoring plugin for real-time system monitoring, health checks, and alerting.
"""
from typing import Dict, List, Optional, Any, Union
import logging
import time
import threading
import psutil
import socket
import asyncio
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import json
import statistics
from concurrent.futures import ThreadPoolExecutor

from pydantic import Field
from agents.plugins import BasePlugin, BasePluginConfig, PluginResult
from semantic_kernel.functions.kernel_function_decorator import kernel_function

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    """Health status enumeration."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class AlertSeverity(Enum):
    """Alert severity levels."""

    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class HealthCheckResult:
    """Health check result."""

    component: str
    status: HealthStatus
    response_time_ms: float
    timestamp: str
    details: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


@dataclass
class SystemMetrics:
    """System metrics."""

    timestamp: str
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    network_io: Dict[str, float]
    process_count: int
    system_load: List[float]
    uptime_seconds: float


@dataclass
class Alert:
    """Alert definition."""

    alert_id: str
    severity: AlertSeverity
    title: str
    description: str
    component: str
    timestamp: str
    acknowledged: bool = False
    acknowledged_by: Optional[str] = None
    acknowledged_at: Optional[str] = None
    resolution: Optional[str] = None
    resolved_at: Optional[str] = None


class MonitoringConfig(BasePluginConfig):
    """Configuration for monitoring plugin."""

    health_check_interval_seconds: int = Field(default=30, description="Health check interval")
    metrics_collection_interval_seconds: int = Field(
        default=60, description="Metrics collection interval"
    )
    alert_check_interval_seconds: int = Field(default=10, description="Alert check interval")
    cpu_threshold_percent: float = Field(default=80.0, description="CPU usage threshold")
    memory_threshold_percent: float = Field(default=85.0, description="Memory usage threshold")
    disk_threshold_percent: float = Field(default=90.0, description="Disk usage threshold")
    response_time_threshold_ms: float = Field(default=1000.0, description="Response time threshold")
    error_rate_threshold_percent: float = Field(default=5.0, description="Error rate threshold")
    enable_agent_monitoring: bool = Field(default=True, description="Enable agent monitoring")
    enable_system_monitoring: bool = Field(default=True, description="Enable system monitoring")
    enable_alerting: bool = Field(default=True, description="Enable alerting")
    alert_retention_days: int = Field(default=90, description="Alert retention period")
    metrics_retention_days: int = Field(default=30, description="Metrics retention period")
    notification_channels: List[str] = Field(
        default=["log", "email"], description="Notification channels for alerts"
    )


class MonitoringPlugin(BasePlugin):
    """Plugin for system and agent monitoring."""

    def __init__(self, config: Optional[MonitoringConfig] = None):
        if config is None:
            config = MonitoringConfig(
                name="monitoring", description="System and agent monitoring with alerting"
            )
        super().__init__(config)

        self._health_checks = {}
        self._system_metrics = []
        self._alerts = []
        self._agent_status = {}
        self._alert_rules = self._initialize_alert_rules()
        self._notification_handlers = self._initialize_notification_handlers()

        # Start monitoring threads
        self._running = True
        self._start_monitoring_threads()

        logger.info("Monitoring plugin initialized")

    def _initialize_alert_rules(self) -> Dict[str, Dict[str, Any]]:
        """Initialize alert rules."""
        return {
            "high_cpu": {
                "description": "CPU usage above threshold",
                "condition": lambda metrics: metrics.cpu_percent
                > self.config.cpu_threshold_percent,
                "severity": AlertSeverity.WARNING,
                "component": "system",
            },
            "high_memory": {
                "description": "Memory usage above threshold",
                "condition": lambda metrics: metrics.memory_percent
                > self.config.memory_threshold_percent,
                "severity": AlertSeverity.WARNING,
                "component": "system",
            },
            "high_disk": {
                "description": "Disk usage above threshold",
                "condition": lambda metrics: metrics.disk_percent
                > self.config.disk_threshold_percent,
                "severity": AlertSeverity.ERROR,
                "component": "system",
            },
            "agent_unhealthy": {
                "description": "Agent health check failed",
                "condition": lambda agent_id, status: status == "unhealthy",
                "severity": AlertSeverity.ERROR,
                "component": "agent",
            },
            "slow_response": {
                "description": "Response time above threshold",
                "condition": lambda response_time: response_time
                > self.config.response_time_threshold_ms,
                "severity": AlertSeverity.WARNING,
                "component": "performance",
            },
        }

    def _initialize_notification_handlers(self) -> Dict[str, Any]:
        """Initialize notification handlers."""
        handlers = {}

        for channel in self.config.notification_channels:
            if channel == "log":
                handlers[channel] = LogNotificationHandler()
            elif channel == "email":
                handlers[channel] = EmailNotificationHandler()
            elif channel == "slack":
                handlers[channel] = SlackNotificationHandler()
            elif channel == "webhook":
                handlers[channel] = WebhookNotificationHandler()

        return handlers

    def _start_monitoring_threads(self):
        """Start monitoring threads."""

        # Health check thread
        def health_check_loop():
            while self._running:
                try:
                    self._perform_health_checks()
                except Exception as e:
                    logger.error(f"Health check error: {str(e)}")
                time.sleep(self.config.health_check_interval_seconds)

        # Metrics collection thread
        def metrics_collection_loop():
            while self._running:
                try:
                    self._collect_system_metrics()
                except Exception as e:
                    logger.error(f"Metrics collection error: {str(e)}")
                time.sleep(self.config.metrics_collection_interval_seconds)

        # Alert check thread
        def alert_check_loop():
            while self._running:
                try:
                    self._check_alerts()
                except Exception as e:
                    logger.error(f"Alert check error: {str(e)}")
                time.sleep(self.config.alert_check_interval_seconds)

        # Start threads
        threads = [
            threading.Thread(target=health_check_loop, daemon=True),
            threading.Thread(target=metrics_collection_loop, daemon=True),
            threading.Thread(target=alert_check_loop, daemon=True),
        ]

        for thread in threads:
            thread.start()

    def _register_functions(self) -> Dict[str, Any]:
        """Register monitoring functions."""
        return {
            "get_system_health": self.get_system_health,
            "get_agent_health": self.get_agent_health,
            "get_system_metrics": self.get_system_metrics,
            "register_health_check": self.register_health_check,
            "unregister_health_check": self.unregister_health_check,
            "perform_health_check": self.perform_health_check,
            "get_alerts": self.get_alerts,
            "acknowledge_alert": self.acknowledge_alert,
            "resolve_alert": self.resolve_alert,
            "get_performance_metrics": self.get_performance_metrics,
            "get_monitoring_dashboard": self.get_monitoring_dashboard,
            "set_agent_status": self.set_agent_status,
            "trigger_custom_alert": self.trigger_custom_alert,
            "get_monitoring_config": self.get_monitoring_config,
            "clear_old_data": self.clear_old_data,
        }

    @kernel_function(name="get_system_health", description="Get overall system health status")
    async def get_system_health(self, include_details: bool = False) -> PluginResult:
        """Get overall system health status."""
        try:
            # Check system metrics
            system_status = HealthStatus.HEALTHY
            degraded_components = []
            unhealthy_components = []

            # Check CPU
            cpu_percent = psutil.cpu_percent(interval=1)
            if cpu_percent > self.config.cpu_threshold_percent:
                if cpu_percent > 95:
                    unhealthy_components.append(f"CPU: {cpu_percent:.1f}%")
                    system_status = HealthStatus.UNHEALTHY
                else:
                    degraded_components.append(f"CPU: {cpu_percent:.1f}%")
                    if system_status != HealthStatus.UNHEALTHY:
                        system_status = HealthStatus.DEGRADED

            # Check memory
            memory_percent = psutil.virtual_memory().percent
            if memory_percent > self.config.memory_threshold_percent:
                if memory_percent > 95:
                    unhealthy_components.append(f"Memory: {memory_percent:.1f}%")
                    system_status = HealthStatus.UNHEALTHY
                else:
                    degraded_components.append(f"Memory: {memory_percent:.1f}%")
                    if system_status != HealthStatus.UNHEALTHY:
                        system_status = HealthStatus.DEGRADED

            # Check disk
            disk_percent = psutil.disk_usage("/").percent
            if disk_percent > self.config.disk_threshold_percent:
                if disk_percent > 98:
                    unhealthy_components.append(f"Disk: {disk_percent:.1f}%")
                    system_status = HealthStatus.UNHEALTHY
                else:
                    degraded_components.append(f"Disk: {disk_percent:.1f}%")
                    if system_status != HealthStatus.UNHEALTHY:
                        system_status = HealthStatus.DEGRADED

            # Check agent health
            if self.config.enable_agent_monitoring:
                unhealthy_agents = [
                    agent_id
                    for agent_id, status in self._agent_status.items()
                    if status.get("health") == "unhealthy"
                ]

                if unhealthy_agents:
                    unhealthy_components.append(f"Agents: {len(unhealthy_agents)} unhealthy")
                    system_status = (
                        HealthStatus.DEGRADED
                        if len(unhealthy_agents) < 3
                        else HealthStatus.UNHEALTHY
                    )

            response_data = {
                "overall_status": system_status.value,
                "timestamp": datetime.now().isoformat(),
                "summary": {
                    "degraded_components": len(degraded_components),
                    "unhealthy_components": len(unhealthy_components),
                    "total_components": 4,  # CPU, Memory, Disk, Agents
                },
            }

            if include_details:
                response_data["details"] = {
                    "cpu_usage_percent": cpu_percent,
                    "memory_usage_percent": memory_percent,
                    "disk_usage_percent": disk_percent,
                    "degraded_components": degraded_components,
                    "unhealthy_components": unhealthy_components,
                    "agent_health_summary": self._get_agent_health_summary(),
                }

            return PluginResult(success=True, data=response_data)

        except Exception as e:
            logger.error(f"Error getting system health: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get system health: {str(e)}")

    @kernel_function(name="get_agent_health", description="Get health status for all agents")
    async def get_agent_health(
        self, agent_id: Optional[str] = None, include_history: bool = False
    ) -> PluginResult:
        """Get health status for agents."""
        try:
            if not self.config.enable_agent_monitoring:
                return PluginResult(
                    success=True,
                    data={
                        "agent_monitoring_disabled": True,
                        "message": "Agent monitoring is disabled in configuration",
                    },
                )

            if agent_id:
                # Get specific agent health
                if agent_id not in self._agent_status:
                    return PluginResult(
                        success=False, error=f"Agent {agent_id} not found in monitoring"
                    )

                agent_data = self._agent_status[agent_id]
                health_data = {
                    "agent_id": agent_id,
                    "current_health": agent_data.get("health", "unknown"),
                    "last_check": agent_data.get("last_check"),
                    "response_time_ms": agent_data.get("response_time_ms"),
                    "uptime_seconds": agent_data.get("uptime_seconds", 0),
                    "error_count": agent_data.get("error_count", 0),
                    "success_count": agent_data.get("success_count", 0),
                }

                if include_history:
                    health_data["health_history"] = agent_data.get("health_history", [])[
                        -10:
                    ]  # Last 10 entries

                return PluginResult(success=True, data=health_data)

            else:
                # Get all agents health
                agents_health = []
                health_summary = {
                    "total_agents": len(self._agent_status),
                    "healthy": 0,
                    "degraded": 0,
                    "unhealthy": 0,
                    "unknown": 0,
                }

                for agent_id, agent_data in self._agent_status.items():
                    health = agent_data.get("health", "unknown")
                    agents_health.append(
                        {
                            "agent_id": agent_id,
                            "health": health,
                            "last_check": agent_data.get("last_check"),
                            "response_time_ms": agent_data.get("response_time_ms"),
                        }
                    )

                    # Update summary
                    if health in health_summary:
                        health_summary[health] += 1

                return PluginResult(
                    success=True,
                    data={
                        "agents": agents_health,
                        "summary": health_summary,
                        "timestamp": datetime.now().isoformat(),
                    },
                )

        except Exception as e:
            logger.error(f"Error getting agent health: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agent health: {str(e)}")

    @kernel_function(
        name="get_system_metrics", description="Get system metrics with time range filtering"
    )
    async def get_system_metrics(
        self, time_range_minutes: int = 60, aggregation: str = "raw"
    ) -> PluginResult:
        """Get system metrics."""
        try:
            if not self.config.enable_system_monitoring:
                return PluginResult(
                    success=True,
                    data={
                        "system_monitoring_disabled": True,
                        "message": "System monitoring is disabled in configuration",
                    },
                )

            cutoff_time = datetime.now() - timedelta(minutes=time_range_minutes)

            # Filter metrics by time range
            recent_metrics = [
                metric
                for metric in self._system_metrics
                if datetime.fromisoformat(metric.timestamp) >= cutoff_time
            ]

            if not recent_metrics:
                return PluginResult(
                    success=True,
                    data={
                        "metrics_available": False,
                        "message": f"No metrics found in last {time_range_minutes} minutes",
                    },
                )

            if aggregation == "raw":
                # Return raw metrics
                return PluginResult(
                    success=True,
                    data={
                        "metrics": recent_metrics[-100:],  # Last 100 metrics
                        "count": len(recent_metrics),
                        "time_range_minutes": time_range_minutes,
                    },
                )

            elif aggregation == "hourly":
                # Aggregate by hour
                aggregated = self._aggregate_metrics_by_hour(recent_metrics)
                return PluginResult(
                    success=True,
                    data={
                        "aggregated_metrics": aggregated,
                        "aggregation": "hourly",
                        "time_range_minutes": time_range_minutes,
                    },
                )

            elif aggregation == "summary":
                # Calculate summary statistics
                summary = self._calculate_metrics_summary(recent_metrics)
                return PluginResult(
                    success=True,
                    data={
                        "summary": summary,
                        "aggregation": "summary",
                        "time_range_minutes": time_range_minutes,
                        "metrics_count": len(recent_metrics),
                    },
                )

            else:
                return PluginResult(success=False, error=f"Unknown aggregation type: {aggregation}")

        except Exception as e:
            logger.error(f"Error getting system metrics: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get system metrics: {str(e)}")

    @kernel_function(name="register_health_check", description="Register a custom health check")
    async def register_health_check(
        self,
        component: str,
        check_function: Any,
        interval_seconds: int = 30,
        timeout_seconds: int = 10,
    ) -> PluginResult:
        """Register a custom health check."""
        try:
            if component in self._health_checks:
                return PluginResult(
                    success=False,
                    error=f"Health check already registered for component: {component}",
                )

            self._health_checks[component] = {
                "check_function": check_function,
                "interval_seconds": interval_seconds,
                "timeout_seconds": timeout_seconds,
                "last_check": None,
                "last_status": HealthStatus.UNKNOWN,
                "response_time_ms": 0,
            }

            return PluginResult(
                success=True,
                data={
                    "registered": True,
                    "component": component,
                    "interval_seconds": interval_seconds,
                    "timeout_seconds": timeout_seconds,
                    "total_health_checks": len(self._health_checks),
                },
            )

        except Exception as e:
            logger.error(f"Error registering health check: {str(e)}")
            return PluginResult(success=False, error=f"Failed to register health check: {str(e)}")

    @kernel_function(name="unregister_health_check", description="Unregister a health check")
    async def unregister_health_check(self, component: str) -> PluginResult:
        """Unregister a health check."""
        try:
            if component not in self._health_checks:
                return PluginResult(
                    success=False, error=f"No health check found for component: {component}"
                )

            del self._health_checks[component]

            return PluginResult(
                success=True,
                data={
                    "unregistered": True,
                    "component": component,
                    "remaining_health_checks": len(self._health_checks),
                },
            )

        except Exception as e:
            logger.error(f"Error unregistering health check: {str(e)}")
            return PluginResult(success=False, error=f"Failed to unregister health check: {str(e)}")

    @kernel_function(
        name="perform_health_check", description="Perform health check for a component"
    )
    async def perform_health_check(
        self, component: str, timeout_seconds: Optional[int] = None
    ) -> PluginResult:
        """Perform health check for a component."""
        try:
            if component not in self._health_checks:
                # Check if it's a system component
                if component == "system":
                    return await self.get_system_health(include_details=True)
                else:
                    return PluginResult(
                        success=False,
                        error=f"No health check registered for component: {component}",
                    )

            health_check = self._health_checks[component]
            timeout = timeout_seconds or health_check["timeout_seconds"]

            start_time = time.time()

            try:
                # Execute health check function with timeout
                if asyncio.iscoroutinefunction(health_check["check_function"]):
                    # Async function
                    result = await asyncio.wait_for(
                        health_check["check_function"](), timeout=timeout
                    )
                else:
                    # Sync function - run in thread pool
                    loop = asyncio.get_event_loop()
                    result = await loop.run_in_executor(None, health_check["check_function"])

                response_time = (time.time() - start_time) * 1000

                # Determine status from result
                if isinstance(result, HealthCheckResult):
                    status = result
                elif isinstance(result, dict):
                    status = HealthCheckResult(
                        component=component,
                        status=HealthStatus(result.get("status", "unknown")),
                        response_time_ms=response_time,
                        timestamp=datetime.now().isoformat(),
                        details=result.get("details"),
                        error_message=result.get("error_message"),
                    )
                else:
                    # Assume healthy if no exception
                    status = HealthCheckResult(
                        component=component,
                        status=HealthStatus.HEALTHY,
                        response_time_ms=response_time,
                        timestamp=datetime.now().isoformat(),
                    )

            except asyncio.TimeoutError:
                response_time = (time.time() - start_time) * 1000
                status = HealthCheckResult(
                    component=component,
                    status=HealthStatus.UNHEALTHY,
                    response_time_ms=response_time,
                    timestamp=datetime.now().isoformat(),
                    error_message=f"Health check timeout after {timeout} seconds",
                )
            except Exception as e:
                response_time = (time.time() - start_time) * 1000
                status = HealthCheckResult(
                    component=component,
                    status=HealthStatus.UNHEALTHY,
                    response_time_ms=response_time,
                    timestamp=datetime.now().isoformat(),
                    error_message=str(e),
                )

            # Update health check status
            health_check["last_check"] = datetime.now().isoformat()
            health_check["last_status"] = status.status
            health_check["response_time_ms"] = status.response_time_ms

            return PluginResult(success=True, data=asdict(status))

        except Exception as e:
            logger.error(f"Error performing health check: {str(e)}")
            return PluginResult(success=False, error=f"Health check failed: {str(e)}")

    @kernel_function(name="get_alerts", description="Get current alerts with filtering")
    async def get_alerts(
        self,
        severity: Optional[str] = None,
        component: Optional[str] = None,
        acknowledged: Optional[bool] = None,
        resolved: Optional[bool] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> PluginResult:
        """Get current alerts with filtering."""
        try:
            if not self.config.enable_alerting:
                return PluginResult(
                    success=True,
                    data={
                        "alerting_disabled": True,
                        "message": "Alerting is disabled in configuration",
                    },
                )

            filtered_alerts = []

            for alert in self._alerts:
                # Apply filters
                if severity and alert.severity.value != severity:
                    continue
                if component and alert.component != component:
                    continue
                if acknowledged is not None and alert.acknowledged != acknowledged:
                    continue
                if resolved is not None:
                    is_resolved = alert.resolved_at is not None
                    if resolved != is_resolved:
                        continue

                filtered_alerts.append(alert)

            # Sort by timestamp (newest first)
            filtered_alerts.sort(key=lambda x: datetime.fromisoformat(x.timestamp), reverse=True)

            # Apply pagination
            total_count = len(filtered_alerts)
            paginated_alerts = filtered_alerts[offset : offset + limit]

            # Calculate statistics
            severity_counts = {}
            component_counts = {}

            for alert in filtered_alerts:
                severity_counts[alert.severity.value] = (
                    severity_counts.get(alert.severity.value, 0) + 1
                )
                component_counts[alert.component] = component_counts.get(alert.component, 0) + 1

            return PluginResult(
                success=True,
                data={
                    "alerts": [asdict(alert) for alert in paginated_alerts],
                    "pagination": {
                        "total": total_count,
                        "limit": limit,
                        "offset": offset,
                        "has_more": (offset + limit) < total_count,
                    },
                    "statistics": {
                        "total_alerts": total_count,
                        "unacknowledged": sum(1 for a in filtered_alerts if not a.acknowledged),
                        "unresolved": sum(1 for a in filtered_alerts if a.resolved_at is None),
                        "by_severity": severity_counts,
                        "by_component": component_counts,
                    },
                    "filter_criteria": {
                        "severity": severity,
                        "component": component,
                        "acknowledged": acknowledged,
                        "resolved": resolved,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting alerts: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get alerts: {str(e)}")

    @kernel_function(name="acknowledge_alert", description="Acknowledge an alert")
    async def acknowledge_alert(
        self, alert_id: str, acknowledged_by: str, comment: Optional[str] = None
    ) -> PluginResult:
        """Acknowledge an alert."""
        try:
            # Find alert
            alert = None
            for a in self._alerts:
                if a.alert_id == alert_id:
                    alert = a
                    break

            if not alert:
                return PluginResult(success=False, error=f"Alert {alert_id} not found")

            if alert.acknowledged:
                return PluginResult(
                    success=False, error=f"Alert {alert_id} is already acknowledged"
                )

            # Acknowledge alert
            alert.acknowledged = True
            alert.acknowledged_by = acknowledged_by
            alert.acknowledged_at = datetime.now().isoformat()

            # Log acknowledgment
            logger.info(f"Alert {alert_id} acknowledged by {acknowledged_by}")

            # Send notification if configured
            if "email" in self._notification_handlers:
                self._notification_handlers["email"].send_alert_acknowledgment(
                    alert, acknowledged_by
                )

            return PluginResult(
                success=True,
                data={
                    "acknowledged": True,
                    "alert_id": alert_id,
                    "acknowledged_by": acknowledged_by,
                    "acknowledged_at": alert.acknowledged_at,
                    "comment": comment,
                },
            )

        except Exception as e:
            logger.error(f"Error acknowledging alert: {str(e)}")
            return PluginResult(success=False, error=f"Failed to acknowledge alert: {str(e)}")

    @kernel_function(name="resolve_alert", description="Resolve an alert")
    async def resolve_alert(self, alert_id: str, resolution: str, resolved_by: str) -> PluginResult:
        """Resolve an alert."""
        try:
            # Find alert
            alert = None
            for a in self._alerts:
                if a.alert_id == alert_id:
                    alert = a
                    break

            if not alert:
                return PluginResult(success=False, error=f"Alert {alert_id} not found")

            if alert.resolved_at:
                return PluginResult(success=False, error=f"Alert {alert_id} is already resolved")

            # Resolve alert
            alert.resolution = resolution
            alert.resolved_at = datetime.now().isoformat()

            # Log resolution
            logger.info(f"Alert {alert_id} resolved by {resolved_by}: {resolution}")

            # Send notification if configured
            if "email" in self._notification_handlers:
                self._notification_handlers["email"].send_alert_resolution(alert, resolved_by)

            return PluginResult(
                success=True,
                data={
                    "resolved": True,
                    "alert_id": alert_id,
                    "resolution": resolution,
                    "resolved_by": resolved_by,
                    "resolved_at": alert.resolved_at,
                },
            )

        except Exception as e:
            logger.error(f"Error resolving alert: {str(e)}")
            return PluginResult(success=False, error=f"Failed to resolve alert: {str(e)}")

    @kernel_function(
        name="get_performance_metrics",
        description="Get performance metrics for agents and components",
    )
    async def get_performance_metrics(
        self, time_range_minutes: int = 60, agent_id: Optional[str] = None
    ) -> PluginResult:
        """Get performance metrics."""
        try:
            cutoff_time = datetime.now() - timedelta(minutes=time_range_minutes)

            # Get agent performance
            agent_performance = {}
            for aid, agent_data in self._agent_status.items():
                if agent_id and aid != agent_id:
                    continue

                # Filter recent checks
                last_check = agent_data.get("last_check")
                if last_check and datetime.fromisoformat(last_check) >= cutoff_time:
                    agent_performance[aid] = {
                        "response_time_ms": agent_data.get("response_time_ms"),
                        "success_rate": self._calculate_success_rate(agent_data),
                        "error_count": agent_data.get("error_count", 0),
                        "last_check": last_check,
                    }

            # Get system performance from metrics
            recent_metrics = [
                metric
                for metric in self._system_metrics
                if datetime.fromisoformat(metric.timestamp) >= cutoff_time
            ]

            system_performance = None
            if recent_metrics:
                system_performance = {
                    "average_cpu": statistics.mean([m.cpu_percent for m in recent_metrics]),
                    "average_memory": statistics.mean([m.memory_percent for m in recent_metrics]),
                    "average_disk": statistics.mean([m.disk_percent for m in recent_metrics]),
                    "metrics_count": len(recent_metrics),
                }

            return PluginResult(
                success=True,
                data={
                    "agent_performance": agent_performance,
                    "system_performance": system_performance,
                    "time_range_minutes": time_range_minutes,
                    "timestamp": datetime.now().isoformat(),
                    "performance_summary": self._generate_performance_summary(
                        agent_performance, system_performance
                    ),
                },
            )

        except Exception as e:
            logger.error(f"Error getting performance metrics: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get performance metrics: {str(e)}")

    @kernel_function(
        name="get_monitoring_dashboard", description="Get comprehensive monitoring dashboard data"
    )
    async def get_monitoring_dashboard(self) -> PluginResult:
        """Get comprehensive monitoring dashboard data."""
        try:
            # Get system health
            system_health_result = await self.get_system_health(include_details=True)
            system_health = system_health_result.data if system_health_result.success else {}

            # Get agent health
            agent_health_result = await self.get_agent_health()
            agent_health = agent_health_result.data if agent_health_result.success else {}

            # Get system metrics
            metrics_result = await self.get_system_metrics(
                time_range_minutes=60, aggregation="summary"
            )
            system_metrics = metrics_result.data if metrics_result.success else {}

            # Get alerts
            alerts_result = await self.get_alerts(limit=10, resolved=False)
            alerts = alerts_result.data if alerts_result.success else {}

            # Get performance metrics
            performance_result = await self.get_performance_metrics(time_range_minutes=30)
            performance = performance_result.data if performance_result.success else {}

            # Calculate dashboard metrics
            dashboard_metrics = {
                "system_status": system_health.get("overall_status", "unknown"),
                "total_agents": agent_health.get("summary", {}).get("total_agents", 0),
                "healthy_agents": agent_health.get("summary", {}).get("healthy", 0),
                "active_alerts": alerts.get("statistics", {}).get("unresolved", 0),
                "system_load": system_metrics.get("summary", {})
                .get("cpu_percent", {})
                .get("average", 0),
                "memory_usage": system_metrics.get("summary", {})
                .get("memory_percent", {})
                .get("average", 0),
                "uptime": self._get_system_uptime(),
            }

            return PluginResult(
                success=True,
                data={
                    "dashboard": {
                        "metrics": dashboard_metrics,
                        "system_health": system_health,
                        "agent_health": agent_health,
                        "recent_alerts": alerts.get("alerts", [])[:5],
                        "system_metrics": system_metrics,
                        "performance": performance,
                        "timestamp": datetime.now().isoformat(),
                    },
                    "refresh_interval_seconds": 30,
                },
            )

        except Exception as e:
            logger.error(f"Error getting monitoring dashboard: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to get monitoring dashboard: {str(e)}"
            )

    @kernel_function(name="set_agent_status", description="Set status for an agent")
    async def set_agent_status(
        self,
        agent_id: str,
        status: str,
        response_time_ms: Optional[float] = None,
        error_count: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Set status for an agent."""
        try:
            if not self.config.enable_agent_monitoring:
                return PluginResult(
                    success=True,
                    data={
                        "agent_monitoring_disabled": True,
                        "message": "Agent monitoring is disabled",
                    },
                )

            if agent_id not in self._agent_status:
                self._agent_status[agent_id] = {
                    "created": datetime.now().isoformat(),
                    "health_history": [],
                }

            agent_data = self._agent_status[agent_id]
            timestamp = datetime.now().isoformat()

            # Update agent data
            agent_data["health"] = status
            agent_data["last_check"] = timestamp

            if response_time_ms is not None:
                agent_data["response_time_ms"] = response_time_ms

            if error_count is not None:
                agent_data["error_count"] = error_count
                agent_data["success_count"] = agent_data.get("success_count", 0) + (
                    1 if status == "healthy" else 0
                )

            if metadata:
                agent_data["metadata"] = metadata

            # Add to health history
            health_entry = {
                "timestamp": timestamp,
                "status": status,
                "response_time_ms": response_time_ms,
            }
            agent_data["health_history"].append(health_entry)

            # Keep only last 100 history entries
            if len(agent_data["health_history"]) > 100:
                agent_data["health_history"] = agent_data["health_history"][-100:]

            # Calculate uptime
            if "created" in agent_data:
                created_dt = datetime.fromisoformat(agent_data["created"])
                uptime_seconds = (datetime.now() - created_dt).total_seconds()
                agent_data["uptime_seconds"] = uptime_seconds

            # Check for alert conditions
            if status == "unhealthy":
                await self._check_agent_alert(agent_id, status)

            return PluginResult(
                success=True,
                data={
                    "status_updated": True,
                    "agent_id": agent_id,
                    "status": status,
                    "timestamp": timestamp,
                    "response_time_ms": response_time_ms,
                },
            )

        except Exception as e:
            logger.error(f"Error setting agent status: {str(e)}")
            return PluginResult(success=False, error=f"Failed to set agent status: {str(e)}")

    @kernel_function(name="trigger_custom_alert", description="Trigger a custom alert")
    async def trigger_custom_alert(
        self,
        title: str,
        description: str,
        severity: str = "warning",
        component: str = "custom",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Trigger a custom alert."""
        try:
            if not self.config.enable_alerting:
                return PluginResult(
                    success=True,
                    data={
                        "alerting_disabled": True,
                        "message": "Alerting is disabled in configuration",
                    },
                )

            # Validate severity
            try:
                alert_severity = AlertSeverity(severity)
            except ValueError:
                return PluginResult(success=False, error=f"Invalid severity: {severity}")

            # Create alert
            alert_id = f"ALERT_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            alert = Alert(
                alert_id=alert_id,
                severity=alert_severity,
                title=title,
                description=description,
                component=component,
                timestamp=datetime.now().isoformat(),
            )

            # Store alert
            self._alerts.append(alert)

            # Send notifications
            await self._send_alert_notifications(alert, metadata)

            return PluginResult(
                success=True,
                data={
                    "alert_triggered": True,
                    "alert_id": alert_id,
                    "severity": severity,
                    "component": component,
                    "timestamp": alert.timestamp,
                    "notifications_sent": len(self._notification_handlers),
                },
            )

        except Exception as e:
            logger.error(f"Error triggering custom alert: {str(e)}")
            return PluginResult(success=False, error=f"Failed to trigger alert: {str(e)}")

    @kernel_function(name="get_monitoring_config", description="Get monitoring configuration")
    async def get_monitoring_config(self) -> PluginResult:
        """Get monitoring configuration."""
        try:
            return PluginResult(
                success=True,
                data={
                    "configuration": {
                        "health_check_interval_seconds": self.config.health_check_interval_seconds,
                        "metrics_collection_interval_seconds": self.config.metrics_collection_interval_seconds,
                        "alert_check_interval_seconds": self.config.alert_check_interval_seconds,
                        "thresholds": {
                            "cpu_percent": self.config.cpu_threshold_percent,
                            "memory_percent": self.config.memory_threshold_percent,
                            "disk_percent": self.config.disk_threshold_percent,
                            "response_time_ms": self.config.response_time_threshold_ms,
                            "error_rate_percent": self.config.error_rate_threshold_percent,
                        },
                        "enabled_features": {
                            "agent_monitoring": self.config.enable_agent_monitoring,
                            "system_monitoring": self.config.enable_system_monitoring,
                            "alerting": self.config.enable_alerting,
                        },
                        "retention": {
                            "alerts_days": self.config.alert_retention_days,
                            "metrics_days": self.config.metrics_retention_days,
                        },
                        "notification_channels": self.config.notification_channels,
                    },
                    "current_state": {
                        "health_checks_registered": len(self._health_checks),
                        "agents_monitored": len(self._agent_status),
                        "alerts_active": len([a for a in self._alerts if not a.resolved_at]),
                        "metrics_stored": len(self._system_metrics),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting monitoring config: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get monitoring config: {str(e)}")

    @kernel_function(name="clear_old_data", description="Clear old monitoring data")
    async def clear_old_data(self) -> PluginResult:
        """Clear old monitoring data."""
        try:
            # Clear old metrics
            metrics_cutoff = datetime.now() - timedelta(days=self.config.metrics_retention_days)
            original_metrics_count = len(self._system_metrics)
            self._system_metrics = [
                metric
                for metric in self._system_metrics
                if datetime.fromisoformat(metric.timestamp) >= metrics_cutoff
            ]
            metrics_cleared = original_metrics_count - len(self._system_metrics)

            # Clear old alerts
            alerts_cutoff = datetime.now() - timedelta(days=self.config.alert_retention_days)
            original_alerts_count = len(self._alerts)
            self._alerts = [
                alert
                for alert in self._alerts
                if datetime.fromisoformat(alert.timestamp) >= alerts_cutoff
            ]
            alerts_cleared = original_alerts_count - len(self._alerts)

            # Clear old agent history
            history_cutoff = datetime.now() - timedelta(days=7)  # Keep 7 days of agent history
            for agent_id in self._agent_status:
                if "health_history" in self._agent_status[agent_id]:
                    original_history = len(self._agent_status[agent_id]["health_history"])
                    self._agent_status[agent_id]["health_history"] = [
                        entry
                        for entry in self._agent_status[agent_id]["health_history"]
                        if datetime.fromisoformat(entry["timestamp"]) >= history_cutoff
                    ]

            return PluginResult(
                success=True,
                data={
                    "data_cleared": True,
                    "cleared_counts": {"metrics": metrics_cleared, "alerts": alerts_cleared},
                    "remaining_counts": {
                        "metrics": len(self._system_metrics),
                        "alerts": len(self._alerts),
                        "agents": len(self._agent_status),
                    },
                    "retention_cutoffs": {
                        "metrics": metrics_cutoff.isoformat(),
                        "alerts": alerts_cutoff.isoformat(),
                        "agent_history": history_cutoff.isoformat(),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error clearing old data: {str(e)}")
            return PluginResult(success=False, error=f"Failed to clear old data: {str(e)}")

    # Internal monitoring methods
    def _perform_health_checks(self):
        """Perform registered health checks."""
        for component, health_check in self._health_checks.items():
            try:
                # Check if it's time to run this health check
                last_check = health_check.get("last_check")
                interval = health_check.get("interval_seconds", 30)

                if last_check:
                    last_check_dt = datetime.fromisoformat(last_check)
                    time_since_last = (datetime.now() - last_check_dt).total_seconds()
                    if time_since_last < interval:
                        continue

                # Run health check
                asyncio.run_coroutine_threadsafe(
                    self.perform_health_check(component), asyncio.new_event_loop()
                )

            except Exception as e:
                logger.error(f"Error in health check loop for {component}: {str(e)}")

    def _collect_system_metrics(self):
        """Collect system metrics."""
        try:
            timestamp = datetime.now().isoformat()

            # CPU metrics
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_percent_per_core = psutil.cpu_percent(interval=1, percpu=True)

            # Memory metrics
            memory = psutil.virtual_memory()
            swap = psutil.swap_memory()

            # Disk metrics
            disk = psutil.disk_usage("/")
            disk_io = psutil.disk_io_counters()

            # Network metrics
            net_io = psutil.net_io_counters()

            # System load
            load_avg = psutil.getloadavg()

            # Process count
            process_count = len(psutil.pids())

            # Create metrics object
            metrics = SystemMetrics(
                timestamp=timestamp,
                cpu_percent=cpu_percent,
                memory_percent=memory.percent,
                disk_percent=disk.percent,
                network_io={
                    "bytes_sent": net_io.bytes_sent,
                    "bytes_recv": net_io.bytes_recv,
                    "packets_sent": net_io.packets_sent,
                    "packets_recv": net_io.packets_recv,
                },
                process_count=process_count,
                system_load=list(load_avg),
                uptime_seconds=time.time() - psutil.boot_time(),
            )

            # Store metrics
            self._system_metrics.append(metrics)

            # Keep only last 10,000 metrics
            if len(self._system_metrics) > 10000:
                self._system_metrics = self._system_metrics[-10000:]

            # Check for threshold violations
            self._check_metric_thresholds(metrics)

        except Exception as e:
            logger.error(f"Error collecting system metrics: {str(e)}")

    def _check_alerts(self):
        """Check for alert conditions."""
        try:
            # Check system metrics alerts
            if self._system_metrics:
                latest_metrics = self._system_metrics[-1]

                for rule_name, rule in self._alert_rules.items():
                    if rule["component"] == "system":
                        try:
                            if rule["condition"](latest_metrics):
                                asyncio.run_coroutine_threadsafe(
                                    self._trigger_system_alert(rule_name, rule, latest_metrics),
                                    asyncio.new_event_loop()
                                )
                        except Exception as e:
                            logger.error(f"Error checking system alert rule {rule_name}: {str(e)}")

            # Check agent alerts
            for agent_id, agent_data in self._agent_status.items():
                health = agent_data.get("health")
                if health == "unhealthy":
                    rule = self._alert_rules.get("agent_unhealthy")
                    if rule:
                        try:
                            if rule["condition"](agent_id, health):
                                asyncio.run_coroutine_threadsafe(
                                    self._trigger_agent_alert(agent_id, rule), asyncio.new_event_loop()
                                )
                        except Exception as e:
                            logger.error(f"Error checking agent alert for {agent_id}: {str(e)}")

            # Check for stale agents (no update in 5 minutes)
            for agent_id, agent_data in self._agent_status.items():
                last_check = agent_data.get("last_check")
                if last_check:
                    last_check_dt = datetime.fromisoformat(last_check)
                    minutes_since_last = (datetime.now() - last_check_dt).total_seconds() / 60

                    if minutes_since_last > 5:
                        alert_id = f"STALE_{agent_id}"

                        # Check if alert already exists
                        existing_alert = None
                        for alert in self._alerts:
                            if alert.alert_id == alert_id and not alert.resolved_at:
                                existing_alert = alert
                                break

                        if not existing_alert:
                            # Create stale agent alert
                            alert = Alert(
                                alert_id=alert_id,
                                severity=AlertSeverity.WARNING,
                                title=f"Agent {agent_id} is stale",
                                description=f"Agent {agent_id} has not reported status for {minutes_since_last:.1f} minutes",
                                component="agent",
                                timestamp=datetime.now().isoformat(),
                            )
                            self._alerts.append(alert)

                            # Send notification
                            asyncio.run_coroutine_threadsafe(
                                self._send_alert_notifications(alert), asyncio.new_event_loop()
                            )

        except Exception as e:
            logger.error(f"Error checking alerts: {str(e)}")

    async def _trigger_system_alert(
        self, rule_name: str, rule: Dict[str, Any], metrics: SystemMetrics
    ):
        """Trigger a system alert."""
        alert_id = f"SYS_{rule_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # Check if similar alert already exists and is not resolved
        similar_alerts = [
            a
            for a in self._alerts
            if a.component == rule["component"]
            and not a.resolved_at
            and a.title.startswith(rule["description"])
        ]

        if similar_alerts:
            # Update existing alert
            existing_alert = similar_alerts[0]
            existing_alert.timestamp = datetime.now().isoformat()
            return

        # Create new alert
        alert = Alert(
            alert_id=alert_id,
            severity=rule["severity"],
            title=rule["description"],
            description=f"{rule['description']}. Current value: {self._get_metric_value(rule_name, metrics)}",
            component=rule["component"],
            timestamp=datetime.now().isoformat(),
        )

        self._alerts.append(alert)
        await self._send_alert_notifications(alert)

    async def _trigger_agent_alert(self, agent_id: str, rule: Dict[str, Any]):
        """Trigger an agent alert."""
        alert_id = f"AGENT_{agent_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # Check if similar alert already exists
        similar_alerts = [
            a
            for a in self._alerts
            if a.component == "agent" and agent_id in a.title and not a.resolved_at
        ]

        if similar_alerts:
            return

        # Create new alert
        alert = Alert(
            alert_id=alert_id,
            severity=rule["severity"],
            title=f"Agent {agent_id} is unhealthy",
            description=f"Agent {agent_id} has reported unhealthy status",
            component="agent",
            timestamp=datetime.now().isoformat(),
        )

        self._alerts.append(alert)
        await self._send_alert_notifications(alert)

    async def _check_agent_alert(self, agent_id: str, status: str):
        """Check and trigger agent alert if needed."""
        rule = self._alert_rules.get("agent_unhealthy")
        if rule and rule["condition"](agent_id, status):
            await self._trigger_agent_alert(agent_id, rule)

    async def _send_alert_notifications(
        self, alert: Alert, metadata: Optional[Dict[str, Any]] = None
    ):
        """Send alert notifications through configured channels."""
        for channel, handler in self._notification_handlers.items():
            try:
                if channel == "log":
                    handler.send_alert(alert)
                elif channel == "email":
                    # In production, would send actual email
                    handler.send_alert(alert)
                elif channel == "slack":
                    handler.send_alert(alert, metadata)
                elif channel == "webhook":
                    handler.send_alert(alert, metadata)
            except Exception as e:
                logger.error(f"Error sending alert notification via {channel}: {str(e)}")

    def _check_metric_thresholds(self, metrics: SystemMetrics):
        """Check metric thresholds and trigger alerts if needed."""
        # This is handled by _check_alerts which uses alert rules
        pass

    def _get_metric_value(self, rule_name: str, metrics: SystemMetrics) -> str:
        """Get metric value for alert description."""
        if rule_name == "high_cpu":
            return f"{metrics.cpu_percent:.1f}%"
        elif rule_name == "high_memory":
            return f"{metrics.memory_percent:.1f}%"
        elif rule_name == "high_disk":
            return f"{metrics.disk_percent:.1f}%"
        else:
            return "unknown"

    def _get_agent_health_summary(self) -> Dict[str, Any]:
        """Get agent health summary."""
        summary = {
            "total": len(self._agent_status),
            "healthy": 0,
            "degraded": 0,
            "unhealthy": 0,
            "unknown": 0,
        }

        for agent_data in self._agent_status.values():
            health = agent_data.get("health", "unknown")
            if health in summary:
                summary[health] += 1

        return summary

    def _aggregate_metrics_by_hour(self, metrics: List[SystemMetrics]) -> List[Dict[str, Any]]:
        """Aggregate metrics by hour."""
        aggregated = []

        if not metrics:
            return aggregated

        # Group by hour
        hourly_groups = {}
        for metric in metrics:
            metric_time = datetime.fromisoformat(metric.timestamp)
            hour_key = metric_time.strftime("%Y-%m-%d %H:00")

            if hour_key not in hourly_groups:
                hourly_groups[hour_key] = []
            hourly_groups[hour_key].append(metric)

        # Calculate averages for each hour
        for hour, hour_metrics in hourly_groups.items():
            if hour_metrics:
                aggregated.append(
                    {
                        "hour": hour,
                        "cpu_percent_avg": statistics.mean([m.cpu_percent for m in hour_metrics]),
                        "memory_percent_avg": statistics.mean(
                            [m.memory_percent for m in hour_metrics]
                        ),
                        "disk_percent_avg": statistics.mean([m.disk_percent for m in hour_metrics]),
                        "metric_count": len(hour_metrics),
                    }
                )

        return aggregated

    def _calculate_metrics_summary(self, metrics: List[SystemMetrics]) -> Dict[str, Any]:
        """Calculate summary statistics for metrics."""
        if not metrics:
            return {}

        return {
            "cpu_percent": {
                "average": statistics.mean([m.cpu_percent for m in metrics]),
                "max": max([m.cpu_percent for m in metrics]),
                "min": min([m.cpu_percent for m in metrics]),
                "p95": statistics.quantiles([m.cpu_percent for m in metrics], n=20)[
                    18
                ],  # 95th percentile
            },
            "memory_percent": {
                "average": statistics.mean([m.memory_percent for m in metrics]),
                "max": max([m.memory_percent for m in metrics]),
                "min": min([m.memory_percent for m in metrics]),
            },
            "disk_percent": {
                "average": statistics.mean([m.disk_percent for m in metrics]),
                "max": max([m.disk_percent for m in metrics]),
                "min": min([m.disk_percent for m in metrics]),
            },
            "process_count": {
                "average": statistics.mean([m.process_count for m in metrics]),
                "max": max([m.process_count for m in metrics]),
                "min": min([m.process_count for m in metrics]),
            },
        }

    def _calculate_success_rate(self, agent_data: Dict[str, Any]) -> float:
        """Calculate success rate for an agent."""
        success_count = agent_data.get("success_count", 0)
        error_count = agent_data.get("error_count", 0)
        total = success_count + error_count

        if total == 0:
            return 100.0  # Assume success if no data

        return (success_count / total) * 100

    def _generate_performance_summary(
        self, agent_performance: Dict[str, Any], system_performance: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate performance summary."""
        summary = {"agent_count": len(agent_performance), "system_performance": "unknown"}

        if agent_performance:
            response_times = [
                v.get("response_time_ms", 0)
                for v in agent_performance.values()
                if v.get("response_time_ms")
            ]
            if response_times:
                summary["average_agent_response_time_ms"] = statistics.mean(response_times)
                summary["max_agent_response_time_ms"] = max(response_times)

        if system_performance:
            summary["system_performance"] = (
                "healthy" if system_performance.get("average_cpu", 0) < 80 else "degraded"
            )
            summary["system_load"] = system_performance.get("average_cpu", 0)

        return summary

    def _get_system_uptime(self) -> str:
        """Get system uptime as formatted string."""
        try:
            uptime_seconds = time.time() - psutil.boot_time()

            days = int(uptime_seconds // 86400)
            hours = int((uptime_seconds % 86400) // 3600)
            minutes = int((uptime_seconds % 3600) // 60)

            if days > 0:
                return f"{days}d {hours}h {minutes}m"
            elif hours > 0:
                return f"{hours}h {minutes}m"
            else:
                return f"{minutes}m"
        except:
            return "unknown"


# Notification handlers
class NotificationHandler:
    """Base class for notification handlers."""

    def send_alert(self, alert: Alert, metadata: Optional[Dict[str, Any]] = None):
        """Send alert notification."""
        raise NotImplementedError

    def send_alert_acknowledgment(self, alert: Alert, acknowledged_by: str):
        """Send alert acknowledgment notification."""
        raise NotImplementedError

    def send_alert_resolution(self, alert: Alert, resolved_by: str):
        """Send alert resolution notification."""
        raise NotImplementedError


class LogNotificationHandler(NotificationHandler):
    """Log notification handler."""

    def send_alert(self, alert: Alert, metadata: Optional[Dict[str, Any]] = None):
        logger.warning(f"ALERT [{alert.severity.value}] {alert.title}: {alert.description}")

    def send_alert_acknowledgment(self, alert: Alert, acknowledged_by: str):
        logger.info(f"Alert {alert.alert_id} acknowledged by {acknowledged_by}")

    def send_alert_resolution(self, alert: Alert, resolved_by: str):
        logger.info(f"Alert {alert.alert_id} resolved by {resolved_by}: {alert.resolution}")


class EmailNotificationHandler(NotificationHandler):
    """Email notification handler (mock implementation)."""

    def send_alert(self, alert: Alert, metadata: Optional[Dict[str, Any]] = None):
        # In production, would send actual email
        logger.info(f"EMAIL ALERT: [{alert.severity.value}] {alert.title}")

    def send_alert_acknowledgment(self, alert: Alert, acknowledged_by: str):
        logger.info(f"EMAIL: Alert {alert.alert_id} acknowledged by {acknowledged_by}")

    def send_alert_resolution(self, alert: Alert, resolved_by: str):
        logger.info(f"EMAIL: Alert {alert.alert_id} resolved by {resolved_by}")


class SlackNotificationHandler(NotificationHandler):
    """Slack notification handler (mock implementation)."""

    def send_alert(self, alert: Alert, metadata: Optional[Dict[str, Any]] = None):
        logger.info(f"SLACK ALERT: [{alert.severity.value}] {alert.title}")

    def send_alert_acknowledgment(self, alert: Alert, acknowledged_by: str):
        logger.info(f"SLACK: Alert {alert.alert_id} acknowledged by {acknowledged_by}")

    def send_alert_resolution(self, alert: Alert, resolved_by: str):
        logger.info(f"SLACK: Alert {alert.alert_id} resolved by {resolved_by}")


class WebhookNotificationHandler(NotificationHandler):
    """Webhook notification handler (mock implementation)."""

    def send_alert(self, alert: Alert, metadata: Optional[Dict[str, Any]] = None):
        logger.info(f"WEBHOOK ALERT: [{alert.severity.value}] {alert.title}")

    def send_alert_acknowledgment(self, alert: Alert, acknowledged_by: str):
        logger.info(f"WEBHOOK: Alert {alert.alert_id} acknowledged by {acknowledged_by}")

    def send_alert_resolution(self, alert: Alert, resolved_by: str):
        logger.info(f"WEBHOOK: Alert {alert.alert_id} resolved by {resolved_by}")
