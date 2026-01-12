# Agent metrics
# src/monitoring/metrics/agent_metrics.py
"""
Agent-specific metrics collection for monitoring agent performance
"""

import time
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import asyncio
from collections import defaultdict, deque
from threading import Lock

from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import metrics
from opentelemetry.metrics import Counter, Histogram, ObservableGauge
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from azure.monitor.opentelemetry.exporter import AzureMonitorMetricExporter


class AgentStatus(Enum):
    """Agent status enumeration"""

    IDLE = "idle"
    PROCESSING = "processing"
    ERROR = "error"
    UNAVAILABLE = "unavailable"


@dataclass
class AgentMetrics:
    """Agent performance metrics"""

    agent_id: str
    agent_type: str
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    average_response_time_ms: float = 0.0
    p95_response_time_ms: float = 0.0
    p99_response_time_ms: float = 0.0
    tokens_processed: int = 0
    tokens_generated: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    current_concurrent_requests: int = 0
    max_concurrent_requests: int = 0
    status: AgentStatus = AgentStatus.IDLE
    last_activity: Optional[datetime] = None
    error_count_by_type: Dict[str, int] = field(default_factory=dict)

    @property
    def success_rate(self) -> float:
        """Calculate success rate"""
        if self.total_requests == 0:
            return 0.0
        return (self.successful_requests / self.total_requests) * 100

    @property
    def cache_hit_rate(self) -> float:
        """Calculate cache hit rate"""
        total_cache_attempts = self.cache_hits + self.cache_misses
        if total_cache_attempts == 0:
            return 0.0
        return (self.cache_hits / total_cache_attempts) * 100


class AgentMetricsCollector:
    """Collects and reports agent metrics"""

    def __init__(self, enable_azure_monitor: bool = True):
        self.metrics_lock = Lock()
        self.agent_metrics: Dict[str, AgentMetrics] = {}
        self.response_times: Dict[str, deque] = defaultdict(lambda: deque(maxlen=1000))

        # Initialize OpenTelemetry metrics
        self.meter_provider = None
        self.meter = None

        if enable_azure_monitor:
            self._setup_opentelemetry()

        # Create OpenTelemetry instruments
        self._create_instruments()

    def _setup_opentelemetry(self):
        """Setup OpenTelemetry with Azure Monitor"""
        try:
            # Configure Azure Monitor
            configure_azure_monitor()

            # Create meter provider
            exporter = AzureMonitorMetricExporter()
            reader = PeriodicExportingMetricReader(exporter, export_interval_millis=60000)

            self.meter_provider = MeterProvider(metric_readers=[reader])
            metrics.set_meter_provider(self.meter_provider)

            self.meter = metrics.get_meter("vectrabank.agent.metrics")
            print("Azure Monitor metrics configured")

        except Exception as e:
            print(f"Failed to setup Azure Monitor metrics: {e}")
            self.meter = metrics.get_meter("vectrabank.agent.metrics.local")

    def _create_instruments(self):
        """Create OpenTelemetry metric instruments"""
        if self.meter:
            # Counters
            self.request_counter = self.meter.create_counter(
                name="agent.requests.total", description="Total number of agent requests", unit="1"
            )

            self.success_counter = self.meter.create_counter(
                name="agent.requests.successful",
                description="Number of successful agent requests",
                unit="1",
            )

            self.error_counter = self.meter.create_counter(
                name="agent.requests.failed",
                description="Number of failed agent requests",
                unit="1",
            )

            # Histograms
            self.response_time_histogram = self.meter.create_histogram(
                name="agent.response.time",
                description="Agent response time distribution",
                unit="ms",
            )

            self.token_histogram = self.meter.create_histogram(
                name="agent.tokens.processed", description="Tokens processed by agent", unit="1"
            )

            # Observable Gauges
            self.concurrent_requests_gauge = self.meter.create_observable_gauge(
                name="agent.concurrent.requests",
                description="Current concurrent requests per agent",
                callbacks=[self._get_concurrent_requests],
            )

            self.success_rate_gauge = self.meter.create_observable_gauge(
                name="agent.success.rate",
                description="Agent success rate percentage",
                callbacks=[self._get_success_rates],
                unit="%",
            )

    def _get_concurrent_requests(self):
        """Callback for concurrent requests gauge"""
        with self.metrics_lock:
            for agent_id, metrics in self.agent_metrics.items():
                yield (
                    metrics.current_concurrent_requests,
                    {"agent_id": agent_id, "agent_type": metrics.agent_type},
                )

    def _get_success_rates(self):
        """Callback for success rate gauge"""
        with self.metrics_lock:
            for agent_id, metrics in self.agent_metrics.items():
                yield (
                    metrics.success_rate,
                    {"agent_id": agent_id, "agent_type": metrics.agent_type},
                )

    def register_agent(self, agent_id: str, agent_type: str):
        """Register a new agent for metrics collection"""
        with self.metrics_lock:
            if agent_id not in self.agent_metrics:
                self.agent_metrics[agent_id] = AgentMetrics(
                    agent_id=agent_id, agent_type=agent_type
                )

    def start_request(self, agent_id: str, correlation_id: str):
        """Record start of a request"""
        with self.metrics_lock:
            if agent_id in self.agent_metrics:
                metrics = self.agent_metrics[agent_id]
                metrics.current_concurrent_requests += 1
                metrics.max_concurrent_requests = max(
                    metrics.max_concurrent_requests, metrics.current_concurrent_requests
                )
                metrics.status = AgentStatus.PROCESSING
                metrics.last_activity = datetime.now(timezone.utc)

                # Store start time for response time calculation
                self.request_start_times[correlation_id] = {
                    "agent_id": agent_id,
                    "start_time": time.time(),
                }

    def complete_request(
        self,
        agent_id: str,
        correlation_id: str,
        success: bool = True,
        tokens_processed: int = 0,
        tokens_generated: int = 0,
        cache_hit: bool = False,
        error_type: Optional[str] = None,
    ):
        """Record completion of a request"""
        with self.metrics_lock:
            if agent_id not in self.agent_metrics:
                return

            metrics = self.agent_metrics[agent_id]

            # Calculate response time
            response_time_ms = 0
            if correlation_id in self.request_start_times:
                start_data = self.request_start_times[correlation_id]
                if start_data["agent_id"] == agent_id:
                    response_time_ms = (time.time() - start_data["start_time"]) * 1000
                    del self.request_start_times[correlation_id]

            # Update metrics
            metrics.total_requests += 1
            metrics.current_concurrent_requests -= 1

            if success:
                metrics.successful_requests += 1

                # Record response time
                self.response_times[agent_id].append(response_time_ms)

                # Update average response time (moving average)
                if metrics.average_response_time_ms == 0:
                    metrics.average_response_time_ms = response_time_ms
                else:
                    metrics.average_response_time_ms = (
                        0.9 * metrics.average_response_time_ms + 0.1 * response_time_ms
                    )

                # Calculate percentiles
                if self.response_times[agent_id]:
                    sorted_times = sorted(self.response_times[agent_id])
                    metrics.p95_response_time_ms = sorted_times[int(len(sorted_times) * 0.95)]
                    metrics.p99_response_time_ms = sorted_times[int(len(sorted_times) * 0.99)]
            else:
                metrics.failed_requests += 1
                if error_type:
                    metrics.error_count_by_type[error_type] = (
                        metrics.error_count_by_type.get(error_type, 0) + 1
                    )
                metrics.status = AgentStatus.ERROR

            # Update token counts
            metrics.tokens_processed += tokens_processed
            metrics.tokens_generated += tokens_generated

            # Update cache metrics
            if cache_hit:
                metrics.cache_hits += 1
            else:
                metrics.cache_misses += 1

            metrics.last_activity = datetime.now(timezone.utc)
            if metrics.current_concurrent_requests == 0:
                metrics.status = AgentStatus.IDLE

            # Record metrics to OpenTelemetry
            if self.meter:
                attributes = {
                    "agent_id": agent_id,
                    "agent_type": metrics.agent_type,
                    "success": success,
                }

                self.request_counter.add(1, attributes)

                if success:
                    self.success_counter.add(1, attributes)
                    self.response_time_histogram.record(response_time_ms, attributes)
                    self.token_histogram.record(tokens_processed, attributes)
                else:
                    self.error_counter.add(1, attributes)

    def get_agent_metrics(self, agent_id: str) -> Optional[AgentMetrics]:
        """Get metrics for a specific agent"""
        with self.metrics_lock:
            return self.agent_metrics.get(agent_id)

    def get_all_metrics(self) -> Dict[str, AgentMetrics]:
        """Get all agent metrics"""
        with self.metrics_lock:
            return self.agent_metrics.copy()

    def get_system_metrics(self) -> Dict[str, Any]:
        """Get aggregated system metrics"""
        with self.metrics_lock:
            total_agents = len(self.agent_metrics)
            active_agents = sum(
                1 for m in self.agent_metrics.values() if m.status != AgentStatus.UNAVAILABLE
            )

            total_requests = sum(m.total_requests for m in self.agent_metrics.values())
            successful_requests = sum(m.successful_requests for m in self.agent_metrics.values())

            if total_requests > 0:
                system_success_rate = (successful_requests / total_requests) * 100
            else:
                system_success_rate = 0.0

            return {
                "total_agents": total_agents,
                "active_agents": active_agents,
                "total_requests": total_requests,
                "successful_requests": successful_requests,
                "system_success_rate": system_success_rate,
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            }

    def reset_metrics(self, agent_id: Optional[str] = None):
        """Reset metrics for an agent or all agents"""
        with self.metrics_lock:
            if agent_id:
                if agent_id in self.agent_metrics:
                    # Reset but keep agent registration
                    metrics = self.agent_metrics[agent_id]
                    self.agent_metrics[agent_id] = AgentMetrics(
                        agent_id=agent_id, agent_type=metrics.agent_type
                    )
            else:
                # Reset all agents but keep registrations
                for agent_id, metrics in list(self.agent_metrics.items()):
                    self.agent_metrics[agent_id] = AgentMetrics(
                        agent_id=agent_id, agent_type=metrics.agent_type
                    )
