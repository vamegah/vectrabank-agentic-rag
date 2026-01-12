# Performance metrics
# src/monitoring/metrics/performance_metrics.py
"""
Performance metrics collection and analysis
"""

import time
import psutil
import asyncio
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque
import threading
from concurrent.futures import ThreadPoolExecutor

from opentelemetry import metrics
from opentelemetry.metrics import ObservableGauge, Histogram, Counter


@dataclass
class PerformanceMetrics:
    """System performance metrics"""

    timestamp: datetime
    cpu_percent: float
    memory_percent: float
    memory_used_mb: float
    memory_total_mb: float
    disk_usage_percent: float
    disk_used_gb: float
    disk_total_gb: float
    network_bytes_sent: int
    network_bytes_recv: int
    io_read_bytes: int
    io_write_bytes: int
    thread_count: int
    process_count: int
    open_file_descriptors: int
    context_switches: int

    # Application-specific metrics
    active_connections: int
    request_rate_per_second: float
    average_response_time_ms: float
    error_rate_percent: float
    queue_length: int
    cache_hit_rate_percent: float

    # Azure-specific metrics
    azure_cosmos_ru_consumption: float = 0.0
    azure_ai_search_latency_ms: float = 0.0
    azure_openai_tokens_per_minute: float = 0.0


class PerformanceMonitor:
    """Monitors system and application performance"""

    def __init__(self, update_interval_seconds: int = 5):
        self.update_interval = update_interval_seconds
        self.running = False
        self.monitor_thread = None
        self.lock = threading.Lock()

        # Metrics storage
        self.current_metrics = PerformanceMetrics(
            timestamp=datetime.now(datetime.timezone.utc),
            cpu_percent=0.0,
            memory_percent=0.0,
            memory_used_mb=0.0,
            memory_total_mb=0.0,
            disk_usage_percent=0.0,
            disk_used_gb=0.0,
            disk_total_gb=0.0,
            network_bytes_sent=0,
            network_bytes_recv=0,
            io_read_bytes=0,
            io_write_bytes=0,
            thread_count=0,
            process_count=0,
            open_file_descriptors=0,
            context_switches=0,
            active_connections=0,
            request_rate_per_second=0.0,
            average_response_time_ms=0.0,
            error_rate_percent=0.0,
            queue_length=0,
            cache_hit_rate_percent=0.0,
        )

        # Keep last 1000 measurements
        self.metrics_history = deque(maxlen=1000)

        # Network I/O baseline
        self.last_network_io = psutil.net_io_counters()
        self.last_io_counters = psutil.disk_io_counters()
        self.last_check_time = time.time()

        # Application metrics
        self.request_times = deque(maxlen=1000)
        self.error_counts = deque(maxlen=1000)
        self.request_counts = deque(maxlen=1000)

        # Initialize OpenTelemetry metrics
        self._setup_opentelemetry()

    def _setup_opentelemetry(self):
        """Setup OpenTelemetry performance metrics"""
        self.meter = metrics.get_meter("vectrabank.performance.metrics")

        # System metrics gauges
        self.cpu_gauge = self.meter.create_observable_gauge(
            name="system.cpu.percent",
            description="CPU usage percentage",
            callbacks=[self._get_cpu_usage],
            unit="%",
        )

        self.memory_gauge = self.meter.create_observable_gauge(
            name="system.memory.percent",
            description="Memory usage percentage",
            callbacks=[self._get_memory_usage],
            unit="%",
        )

        self.disk_gauge = self.meter.create_observable_gauge(
            name="system.disk.usage.percent",
            description="Disk usage percentage",
            callbacks=[self._get_disk_usage],
            unit="%",
        )

        # Application metrics
        self.request_rate_gauge = self.meter.create_observable_gauge(
            name="application.request.rate",
            description="Request rate per second",
            callbacks=[self._get_request_rate],
            unit="1/s",
        )

        self.response_time_gauge = self.meter.create_observable_gauge(
            name="application.response.time",
            description="Average response time",
            callbacks=[self._get_response_time],
            unit="ms",
        )

        self.error_rate_gauge = self.meter.create_observable_gauge(
            name="application.error.rate",
            description="Error rate percentage",
            callbacks=[self._get_error_rate],
            unit="%",
        )

    def _get_cpu_usage(self):
        """Callback for CPU usage gauge"""
        with self.lock:
            yield (self.current_metrics.cpu_percent, {})

    def _get_memory_usage(self):
        """Callback for memory usage gauge"""
        with self.lock:
            yield (self.current_metrics.memory_percent, {})

    def _get_disk_usage(self):
        """Callback for disk usage gauge"""
        with self.lock:
            yield (self.current_metrics.disk_usage_percent, {})

    def _get_request_rate(self):
        """Callback for request rate gauge"""
        with self.lock:
            yield (self.current_metrics.request_rate_per_second, {})

    def _get_response_time(self):
        """Callback for response time gauge"""
        with self.lock:
            yield (self.current_metrics.average_response_time_ms, {})

    def _get_error_rate(self):
        """Callback for error rate gauge"""
        with self.lock:
            yield (self.current_metrics.error_rate_percent, {})

    def start(self):
        """Start the performance monitor"""
        if not self.running:
            self.running = True
            self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self.monitor_thread.start()
            print("Performance monitor started")

    def stop(self):
        """Stop the performance monitor"""
        self.running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
            print("Performance monitor stopped")

    def _monitor_loop(self):
        """Main monitoring loop"""
        while self.running:
            try:
                self._collect_metrics()
                time.sleep(self.update_interval)
            except Exception as e:
                print(f"Error in performance monitor: {e}")
                time.sleep(1)

    def _collect_metrics(self):
        """Collect all performance metrics"""
        current_time = time.time()
        time_delta = current_time - self.last_check_time

        # System metrics
        cpu_percent = psutil.cpu_percent(interval=None)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage("/")

        # Network I/O
        network_io = psutil.net_io_counters()
        network_sent_rate = (network_io.bytes_sent - self.last_network_io.bytes_sent) / time_delta
        network_recv_rate = (network_io.bytes_recv - self.last_network_io.bytes_recv) / time_delta

        # Disk I/O
        io_counters = psutil.disk_io_counters()
        if io_counters and self.last_io_counters:
            io_read_rate = (io_counters.read_bytes - self.last_io_counters.read_bytes) / time_delta
            io_write_rate = (
                io_counters.write_bytes - self.last_io_counters.write_bytes
            ) / time_delta
        else:
            io_read_rate = io_write_rate = 0

        # Process metrics
        process = psutil.Process()
        thread_count = process.num_threads()
        open_files = len(process.open_files())
        ctx_switches = process.num_ctx_switches()

        # Calculate application metrics
        if self.request_counts:
            request_rate = sum(self.request_counts) / len(self.request_counts)
        else:
            request_rate = 0.0

        if self.request_times:
            avg_response_time = sum(self.request_times) / len(self.request_times)
        else:
            avg_response_time = 0.0

        if self.error_counts:
            error_rate = (sum(self.error_counts) / len(self.error_counts)) * 100
        else:
            error_rate = 0.0

        # Update current metrics
        with self.lock:
            self.current_metrics = PerformanceMetrics(
                timestamp=datetime.utcnow(),
                cpu_percent=cpu_percent,
                memory_percent=memory.percent,
                memory_used_mb=memory.used / (1024 * 1024),
                memory_total_mb=memory.total / (1024 * 1024),
                disk_usage_percent=disk.percent,
                disk_used_gb=disk.used / (1024**3),
                disk_total_gb=disk.total / (1024**3),
                network_bytes_sent=network_io.bytes_sent,
                network_bytes_recv=network_io.bytes_recv,
                io_read_bytes=io_counters.read_bytes if io_counters else 0,
                io_write_bytes=io_counters.write_bytes if io_counters else 0,
                thread_count=thread_count,
                process_count=len(psutil.pids()),
                open_file_descriptors=open_files,
                context_switches=ctx_switches.voluntary + ctx_switches.involuntary,
                active_connections=self._get_active_connections(),
                request_rate_per_second=request_rate,
                average_response_time_ms=avg_response_time,
                error_rate_percent=error_rate,
                queue_length=self._get_queue_length(),
                cache_hit_rate_percent=self._get_cache_hit_rate(),
            )

            self.metrics_history.append(self.current_metrics)

        # Update baselines
        self.last_network_io = network_io
        self.last_io_counters = io_counters
        self.last_check_time = current_time

    def _get_active_connections(self) -> int:
        """Get number of active connections"""
        # Implementation depends on your web framework
        # This is a placeholder - implement based on your actual framework
        try:
            import socket

            # Simple check for listening ports
            return len([conn for conn in psutil.net_connections() if conn.status == "ESTABLISHED"])
        except:
            return 0

    def _get_queue_length(self) -> int:
        """Get current queue length"""
        # Implementation depends on your queuing system
        # This is a placeholder
        return 0

    def _get_cache_hit_rate(self) -> float:
        """Get cache hit rate"""
        # Implementation depends on your caching system
        # This is a placeholder
        return 0.0

    def record_request(self, response_time_ms: float, success: bool = True):
        """Record a request for metrics calculation"""
        self.request_times.append(response_time_ms)
        self.request_counts.append(1)
        self.error_counts.append(0 if success else 1)

    def get_current_metrics(self) -> PerformanceMetrics:
        """Get current performance metrics"""
        with self.lock:
            return self.current_metrics

    def get_metrics_history(
        self, time_window_minutes: Optional[int] = None
    ) -> List[PerformanceMetrics]:
        """Get metrics history within time window"""
        with self.lock:
            if time_window_minutes:
                cutoff_time = datetime.now(datetime.timezone.utc) - timedelta(
                    minutes=time_window_minutes
                )
                return [
                    metrics for metrics in self.metrics_history if metrics.timestamp >= cutoff_time
                ]
            else:
                return list(self.metrics_history)

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary with trends"""
        with self.lock:
            if len(self.metrics_history) < 2:
                return {"status": "insufficient_data"}

            recent_metrics = list(self.metrics_history)[-10:]  # Last 10 samples
            # Previous 10 samples
            older_metrics = list(self.metrics_history)[-20:-10]

            def avg(metric_func):
                recent = sum(metric_func(m) for m in recent_metrics) / len(recent_metrics)
                older = sum(metric_func(m) for m in older_metrics) / len(older_metrics)
                return recent, older

            cpu_recent, cpu_older = avg(lambda m: m.cpu_percent)
            memory_recent, memory_older = avg(lambda m: m.memory_percent)
            response_recent, response_older = avg(lambda m: m.average_response_time_ms)

            return {
                "timestamp": datetime.now(datetime.timezone.utc).isoformat() + "Z",
                "cpu_usage": {
                    "current": cpu_recent,
                    "trend": "increasing" if cpu_recent > cpu_older else "decreasing",
                    "change_percent": (
                        ((cpu_recent - cpu_older) / cpu_older * 100) if cpu_older > 0 else 0
                    ),
                },
                "memory_usage": {
                    "current": memory_recent,
                    "trend": "increasing" if memory_recent > memory_older else "decreasing",
                    "change_percent": (
                        ((memory_recent - memory_older) / memory_older * 100)
                        if memory_older > 0
                        else 0
                    ),
                },
                "response_time": {
                    "current": response_recent,
                    "trend": "increasing" if response_recent > response_older else "decreasing",
                    "change_percent": (
                        ((response_recent - response_older) / response_older * 100)
                        if response_older > 0
                        else 0
                    ),
                },
                "alerts": self._generate_performance_alerts(),
            }

    def _generate_performance_alerts(self) -> List[Dict[str, Any]]:
        """Generate performance alerts based on thresholds"""
        alerts = []
        metrics = self.current_metrics

        # CPU threshold alert
        if metrics.cpu_percent > 80:
            alerts.append(
                {
                    "type": "high_cpu",
                    "severity": "warning" if metrics.cpu_percent <= 90 else "critical",
                    "message": f"High CPU usage: {metrics.cpu_percent:.1f}%",
                    "threshold": 80,
                    "current_value": metrics.cpu_percent,
                }
            )

        # Memory threshold alert
        if metrics.memory_percent > 85:
            alerts.append(
                {
                    "type": "high_memory",
                    "severity": "warning" if metrics.memory_percent <= 95 else "critical",
                    "message": f"High memory usage: {metrics.memory_percent:.1f}%",
                    "threshold": 85,
                    "current_value": metrics.memory_percent,
                }
            )

        # Response time alert
        if metrics.average_response_time_ms > 5000:  # 5 seconds
            alerts.append(
                {
                    "type": "high_response_time",
                    "severity": "warning",
                    "message": f"High average response time: {metrics.average_response_time_ms:.0f}ms",
                    "threshold": 5000,
                    "current_value": metrics.average_response_time_ms,
                }
            )

        # Error rate alert
        if metrics.error_rate_percent > 5:
            alerts.append(
                {
                    "type": "high_error_rate",
                    "severity": "critical",
                    "message": f"High error rate: {metrics.error_rate_percent:.1f}%",
                    "threshold": 5,
                    "current_value": metrics.error_rate_percent,
                }
            )

        return alerts
