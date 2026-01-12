# Logging plugin
"""
Logging plugin for structured, distributed logging across the multi-agent system.
"""
from typing import Dict, List, Optional, Any, Union
import logging
import logging.handlers
import json
import sys
import time
import traceback
import uuid
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
import threading
from concurrent.futures import ThreadPoolExecutor

from pydantic import Field
from agents.plugins import BasePlugin, BasePluginConfig, PluginResult
from semantic_kernel.functions.kernel_function_decorator import kernel_function

logger = logging.getLogger(__name__)


class LogLevel(Enum):
    """Log levels."""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class LogFormat(Enum):
    """Log formats."""

    JSON = "json"
    TEXT = "text"
    STRUCTURED = "structured"


@dataclass
class LogEntry:
    """Structured log entry."""

    timestamp: str
    level: str
    message: str
    correlation_id: Optional[str] = None
    agent_id: Optional[str] = None
    plugin_name: Optional[str] = None
    function_name: Optional[str] = None
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    duration_ms: Optional[float] = None
    error_code: Optional[str] = None
    stack_trace: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    component: str = "vectrabank"
    environment: str = "production"


class LoggingConfig(BasePluginConfig):
    """Configuration for logging plugin."""

    log_level: str = Field(default="INFO", description="Default log level")
    log_format: str = Field(default="json", description="Log format (json/text/structured)")
    enable_file_logging: bool = Field(default=True, description="Enable file logging")
    log_file_path: str = Field(default="/var/log/vectrabank", description="Log file directory")
    max_log_size_mb: int = Field(default=100, description="Maximum log file size in MB")
    backup_count: int = Field(default=10, description="Number of backup files to keep")
    enable_console_logging: bool = Field(default=True, description="Enable console logging")
    enable_syslog: bool = Field(default=False, description="Enable syslog integration")
    enable_metrics: bool = Field(default=True, description="Enable metrics collection")
    buffer_size: int = Field(default=1000, description="Log buffer size")
    flush_interval_seconds: int = Field(default=5, description="Log flush interval")
    enable_distributed_tracing: bool = Field(default=True, description="Enable distributed tracing")
    enable_performance_logging: bool = Field(default=True, description="Enable performance logging")
    log_retention_days: int = Field(default=30, description="Log retention in days")


class StructuredLogger:
    """Structured logger with correlation ID support."""

    def __init__(self, config: LoggingConfig):
        self.config = config
        self._loggers = {}
        self._buffer = []
        self._buffer_lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=2)
        self._correlation_id = None
        self._session_id = None
        self._initialize_loggers()
        self._start_flush_thread()

    def _initialize_loggers(self):
        """Initialize loggers based on configuration."""
        # Root logger
        root_logger = logging.getLogger("vectrabank")
        root_logger.setLevel(getattr(logging, self.config.log_level))
        root_logger.handlers.clear()

        # Formatter
        if self.config.log_format == "json":
            formatter = JSONFormatter()
        elif self.config.log_format == "structured":
            formatter = StructuredFormatter()
        else:
            formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")

        # Console handler
        if self.config.enable_console_logging:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setFormatter(formatter)
            root_logger.addHandler(console_handler)

        # File handler
        if self.config.enable_file_logging:
            import os

            os.makedirs(self.config.log_file_path, exist_ok=True)

            file_path = f"{self.config.log_file_path}/vectrabank.log"
            file_handler = logging.handlers.RotatingFileHandler(
                file_path,
                maxBytes=self.config.max_log_size_mb * 1024 * 1024,
                backupCount=self.config.backup_count,
            )
            file_handler.setFormatter(formatter)
            root_logger.addHandler(file_handler)

        # Syslog handler
        if self.config.enable_syslog:
            try:
                syslog_handler = logging.handlers.SysLogHandler(address="/dev/log")
                syslog_handler.setFormatter(formatter)
                root_logger.addHandler(syslog_handler)
            except Exception as e:
                logger.error(f"Failed to initialize syslog: {str(e)}")

        self._root_logger = root_logger

    def _start_flush_thread(self):
        """Start thread for flushing buffered logs."""

        def flush_buffer():
            while True:
                time.sleep(self.config.flush_interval_seconds)
                self._flush_buffer()

        flush_thread = threading.Thread(target=flush_buffer, daemon=True)
        flush_thread.start()

    def set_correlation_id(self, correlation_id: str):
        """Set correlation ID for distributed tracing."""
        self._correlation_id = correlation_id

    def set_session_id(self, session_id: str):
        """Set session ID."""
        self._session_id = session_id

    def log(
        self,
        level: LogLevel,
        message: str,
        agent_id: Optional[str] = None,
        plugin_name: Optional[str] = None,
        function_name: Optional[str] = None,
        user_id: Optional[str] = None,
        duration_ms: Optional[float] = None,
        error_code: Optional[str] = None,
        stack_trace: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        component: Optional[str] = None,
    ):
        """Log a structured message."""
        log_entry = LogEntry(
            timestamp=datetime.now().isoformat(),
            level=level.value,
            message=message,
            correlation_id=self._correlation_id,
            agent_id=agent_id,
            plugin_name=plugin_name,
            function_name=function_name,
            session_id=self._session_id,
            user_id=user_id,
            duration_ms=duration_ms,
            error_code=error_code,
            stack_trace=stack_trace,
            metadata=metadata or {},
            component=component or "vectrabank",
            environment=self.config.environment,
        )

        # Buffer log entry for async processing
        with self._buffer_lock:
            self._buffer.append(log_entry)
            if len(self._buffer) >= self.config.buffer_size:
                self._flush_buffer()

    def _flush_buffer(self):
        """Flush buffered logs."""
        with self._buffer_lock:
            if not self._buffer:
                return

            entries = self._buffer.copy()
            self._buffer.clear()

        # Process entries asynchronously
        self._executor.submit(self._process_log_entries, entries)

    def _process_log_entries(self, entries: List[LogEntry]):
        """Process log entries."""
        for entry in entries:
            log_method = getattr(self._root_logger, entry.level.lower(), self._root_logger.info)

            if self.config.log_format in ["json", "structured"]:
                log_method(json.dumps(asdict(entry)))
            else:
                # Text format
                log_message = f"[{entry.timestamp}] [{entry.level}] {entry.message}"
                if entry.correlation_id:
                    log_message += f" [CID: {entry.correlation_id}]"
                if entry.agent_id:
                    log_message += f" [Agent: {entry.agent_id}]"
                log_method(log_message)

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self.log(LogLevel.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self.log(LogLevel.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self.log(LogLevel.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message."""
        self.log(LogLevel.ERROR, message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self.log(LogLevel.CRITICAL, message, **kwargs)

    def log_performance(
        self,
        operation: str,
        duration_ms: float,
        agent_id: Optional[str] = None,
        plugin_name: Optional[str] = None,
        success: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """Log performance metrics."""
        if not self.config.enable_performance_logging:
            return

        level = LogLevel.INFO if success else LogLevel.WARNING
        message = f"Performance: {operation} took {duration_ms:.2f}ms"

        self.log(
            level=level,
            message=message,
            agent_id=agent_id,
            plugin_name=plugin_name,
            duration_ms=duration_ms,
            metadata={
                "operation": operation,
                "success": success,
                "performance_metric": True,
                **(metadata or {}),
            },
        )

    def log_audit(
        self,
        action: str,
        resource: str,
        status: str,
        user_id: str,
        agent_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        """Log audit trail."""
        message = f"Audit: {action} on {resource} - {status}"

        self.log(
            level=LogLevel.INFO,
            message=message,
            agent_id=agent_id,
            user_id=user_id,
            metadata={
                "audit_action": action,
                "audit_resource": resource,
                "audit_status": status,
                "audit_trail": True,
                "audit_details": details or {},
            },
        )


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""

    def format(self, record):
        """Format log record as JSON."""
        log_entry = {
            "timestamp": datetime.fromtimestamp(record.created).isoformat(),
            "level": record.levelname,
            "message": record.getMessage(),
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "process": record.process,
            "thread": record.threadName,
        }

        # Add extra fields
        if hasattr(record, "correlation_id"):
            log_entry["correlation_id"] = record.correlation_id
        if hasattr(record, "agent_id"):
            log_entry["agent_id"] = record.agent_id
        if hasattr(record, "metadata"):
            log_entry["metadata"] = record.metadata

        return json.dumps(log_entry)


class StructuredFormatter(logging.Formatter):
    """Structured formatter for human-readable structured logs."""

    def format(self, record):
        """Format log record in structured text."""
        timestamp = datetime.fromtimestamp(record.created).isoformat()
        base = f"[{timestamp}] [{record.levelname}] {record.getMessage()}"

        extras = []
        if hasattr(record, "correlation_id"):
            extras.append(f"CID={record.correlation_id}")
        if hasattr(record, "agent_id"):
            extras.append(f"Agent={record.agent_id}")
        if hasattr(record, "plugin_name"):
            extras.append(f"Plugin={record.plugin_name}")

        if extras:
            base += f" [{', '.join(extras)}]"

        return base


class LoggingPlugin(BasePlugin):
    """Plugin for structured logging across the multi-agent system."""

    def __init__(self, config: Optional[LoggingConfig] = None):
        if config is None:
            config = LoggingConfig(
                name="logging", description="Structured logging for multi-agent system"
            )
        super().__init__(config)

        self._logger = StructuredLogger(config)
        self._metrics = LogMetricsCollector()
        self._log_store = LogStore()

    def _register_functions(self) -> Dict[str, Any]:
        """Register logging functions."""
        return {
            "log_message": self.log_message,
            "log_error": self.log_error,
            "log_performance": self.log_performance,
            "log_audit": self.log_audit,
            "set_correlation_id": self.set_correlation_id,
            "set_session_id": self.set_session_id,
            "get_logs": self.get_logs,
            "search_logs": self.search_logs,
            "get_metrics": self.get_metrics,
            "clear_logs": self.clear_logs,
            "export_logs": self.export_logs,
            "analyze_logs": self.analyze_logs,
            "create_log_snapshot": self.create_log_snapshot,
        }

    @kernel_function(name="log_message", description="Log a structured message")
    async def log_message(
        self,
        level: str,
        message: str,
        agent_id: Optional[str] = None,
        plugin_name: Optional[str] = None,
        function_name: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Log a structured message."""
        try:
            # Validate log level
            try:
                log_level = LogLevel(level.upper())
            except ValueError:
                return PluginResult(success=False, error=f"Invalid log level: {level}")

            # Log the message
            self._logger.log(
                level=log_level,
                message=message,
                agent_id=agent_id,
                plugin_name=plugin_name,
                function_name=function_name,
                user_id=user_id,
                metadata=metadata,
            )

            # Update metrics
            self._metrics.record_log(level=log_level.value, agent_id=agent_id)

            return PluginResult(
                success=True,
                data={
                    "logged": True,
                    "timestamp": datetime.now().isoformat(),
                    "level": level,
                    "message": message[:100] + "..." if len(message) > 100 else message,
                    "agent_id": agent_id,
                },
            )

        except Exception as e:
            # Fallback to basic logging if structured logging fails
            logger.error(f"Error in structured logging: {str(e)}")
            return PluginResult(success=False, error=f"Logging failed: {str(e)}")

    @kernel_function(name="log_error", description="Log an error with stack trace")
    async def log_error(
        self,
        error_message: str,
        error_code: Optional[str] = None,
        agent_id: Optional[str] = None,
        plugin_name: Optional[str] = None,
        function_name: Optional[str] = None,
        user_id: Optional[str] = None,
        exception: Optional[Exception] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Log an error with stack trace."""
        try:
            # Get stack trace if exception provided
            stack_trace = None
            if exception:
                stack_trace = traceback.format_exc()

            # Log the error
            self._logger.log(
                level=LogLevel.ERROR,
                message=error_message,
                agent_id=agent_id,
                plugin_name=plugin_name,
                function_name=function_name,
                user_id=user_id,
                error_code=error_code,
                stack_trace=stack_trace,
                metadata=metadata,
            )

            # Update error metrics
            self._metrics.record_error(error_code=error_code, agent_id=agent_id)

            # Create error report
            error_id = f"ERR_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            error_report = {
                "error_id": error_id,
                "timestamp": datetime.now().isoformat(),
                "message": error_message,
                "error_code": error_code,
                "agent_id": agent_id,
                "plugin_name": plugin_name,
                "stack_trace": stack_trace,
                "resolved": False,
            }

            # Store error report
            self._log_store.store_error(error_report)

            return PluginResult(
                success=True,
                data={
                    "error_logged": True,
                    "error_id": error_id,
                    "timestamp": datetime.now().isoformat(),
                    "message": error_message,
                    "error_code": error_code,
                    "requires_attention": error_code
                    not in ["VALIDATION", "TIMEOUT"],  # Example condition
                },
            )

        except Exception as e:
            logger.error(f"Error logging error: {str(e)}")
            return PluginResult(success=False, error=f"Error logging failed: {str(e)}")

    @kernel_function(name="log_performance", description="Log performance metrics")
    async def log_performance(
        self,
        operation: str,
        duration_ms: float,
        agent_id: Optional[str] = None,
        plugin_name: Optional[str] = None,
        success: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Log performance metrics."""
        try:
            self._logger.log_performance(
                operation=operation,
                duration_ms=duration_ms,
                agent_id=agent_id,
                plugin_name=plugin_name,
                success=success,
                metadata=metadata,
            )

            # Update performance metrics
            self._metrics.record_performance(
                operation=operation, duration_ms=duration_ms, success=success, agent_id=agent_id
            )

            # Check for performance anomalies
            is_anomaly = await self._detect_performance_anomaly(operation, duration_ms)

            return PluginResult(
                success=True,
                data={
                    "performance_logged": True,
                    "operation": operation,
                    "duration_ms": duration_ms,
                    "agent_id": agent_id,
                    "success": success,
                    "is_anomaly": is_anomaly,
                    "performance_category": self._categorize_performance(duration_ms),
                },
            )

        except Exception as e:
            logger.error(f"Error logging performance: {str(e)}")
            return PluginResult(success=False, error=f"Performance logging failed: {str(e)}")

    @kernel_function(name="log_audit", description="Log audit trail entry")
    async def log_audit(
        self,
        action: str,
        resource: str,
        status: str,
        user_id: str,
        agent_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Log audit trail entry."""
        try:
            self._logger.log_audit(
                action=action,
                resource=resource,
                status=status,
                user_id=user_id,
                agent_id=agent_id,
                details=details,
            )

            # Store audit entry
            audit_id = f"AUDIT_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            audit_entry = {
                "audit_id": audit_id,
                "timestamp": datetime.now().isoformat(),
                "action": action,
                "resource": resource,
                "status": status,
                "user_id": user_id,
                "agent_id": agent_id,
                "details": details or {},
                "compliance_required": self._requires_compliance_review(action),
            }

            self._log_store.store_audit(audit_entry)

            return PluginResult(
                success=True,
                data={
                    "audit_logged": True,
                    "audit_id": audit_id,
                    "timestamp": audit_entry["timestamp"],
                    "action": action,
                    "resource": resource,
                    "compliance_review_required": audit_entry["compliance_required"],
                },
            )

        except Exception as e:
            logger.error(f"Error logging audit: {str(e)}")
            return PluginResult(success=False, error=f"Audit logging failed: {str(e)}")

    @kernel_function(
        name="set_correlation_id", description="Set correlation ID for distributed tracing"
    )
    async def set_correlation_id(self, correlation_id: str) -> PluginResult:
        """Set correlation ID for distributed tracing."""
        try:
            self._logger.set_correlation_id(correlation_id)

            return PluginResult(
                success=True,
                data={
                    "correlation_id_set": True,
                    "correlation_id": correlation_id,
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error setting correlation ID: {str(e)}")
            return PluginResult(success=False, error=f"Failed to set correlation ID: {str(e)}")

    @kernel_function(name="set_session_id", description="Set session ID for request tracking")
    async def set_session_id(self, session_id: str) -> PluginResult:
        """Set session ID for request tracking."""
        try:
            self._logger.set_session_id(session_id)

            return PluginResult(
                success=True,
                data={
                    "session_id_set": True,
                    "session_id": session_id,
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error setting session ID: {str(e)}")
            return PluginResult(success=False, error=f"Failed to set session ID: {str(e)}")

    @kernel_function(name="get_logs", description="Retrieve logs with filtering")
    async def get_logs(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        level: Optional[str] = None,
        agent_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> PluginResult:
        """Retrieve logs with filtering."""
        try:
            # Parse timestamps
            start_dt = None
            end_dt = None

            if start_time:
                start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if end_time:
                end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))

            # Get logs from store
            logs = self._log_store.get_logs(
                start_time=start_dt,
                end_time=end_dt,
                level=level,
                agent_id=agent_id,
                correlation_id=correlation_id,
                limit=limit,
                offset=offset,
            )

            # Calculate statistics
            stats = self._log_store.get_log_statistics(
                start_time=start_dt, end_time=end_dt, agent_id=agent_id
            )

            return PluginResult(
                success=True,
                data={
                    "logs": logs,
                    "pagination": {
                        "total": stats.get("total_logs", 0),
                        "limit": limit,
                        "offset": offset,
                        "has_more": (offset + limit) < stats.get("total_logs", 0),
                    },
                    "statistics": stats,
                    "filter_criteria": {
                        "start_time": start_time,
                        "end_time": end_time,
                        "level": level,
                        "agent_id": agent_id,
                        "correlation_id": correlation_id,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error retrieving logs: {str(e)}")
            return PluginResult(success=False, error=f"Failed to retrieve logs: {str(e)}")

    @kernel_function(name="search_logs", description="Search logs with advanced criteria")
    async def search_logs(
        self,
        query: str,
        fields: Optional[List[str]] = None,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        limit: int = 50,
    ) -> PluginResult:
        """Search logs with advanced criteria."""
        try:
            # Parse timestamps
            start_dt = None
            end_dt = None

            if start_time:
                start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if end_time:
                end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))

            # Search logs
            results = self._log_store.search_logs(
                query=query,
                fields=fields or ["message", "metadata"],
                start_time=start_dt,
                end_time=end_dt,
                limit=limit,
            )

            return PluginResult(
                success=True,
                data={
                    "search_results": results,
                    "search_metadata": {
                        "query": query,
                        "fields_searched": fields or ["message", "metadata"],
                        "time_range": (
                            f"{start_time} to {end_time}" if start_time and end_time else "all"
                        ),
                        "results_count": len(results),
                        "execution_time_ms": 0,  # Would be measured in production
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error searching logs: {str(e)}")
            return PluginResult(success=False, error=f"Log search failed: {str(e)}")

    @kernel_function(name="get_metrics", description="Get logging and performance metrics")
    async def get_metrics(
        self, period_hours: int = 24, agent_id: Optional[str] = None, include_trends: bool = True
    ) -> PluginResult:
        """Get logging and performance metrics."""
        try:
            metrics = self._metrics.get_metrics(period_hours=period_hours, agent_id=agent_id)

            # Add trends if requested
            if include_trends:
                trends = self._metrics.analyze_trends(period_hours)
                metrics["trends"] = trends

            return PluginResult(success=True, data=metrics)

        except Exception as e:
            logger.error(f"Error getting metrics: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get metrics: {str(e)}")

    @kernel_function(name="clear_logs", description="Clear logs older than retention period")
    async def clear_logs(self) -> PluginResult:
        """Clear logs older than retention period."""
        try:
            retention_cutoff = datetime.now() - timedelta(days=self.config.log_retention_days)

            # Clear old logs
            cleared_count = self._log_store.clear_old_logs(retention_cutoff)

            # Clear old errors
            cleared_errors = self._log_store.clear_old_errors(retention_cutoff)

            # Clear old audit logs
            cleared_audits = self._log_store.clear_old_audits(retention_cutoff)

            return PluginResult(
                success=True,
                data={
                    "logs_cleared": True,
                    "retention_cutoff": retention_cutoff.isoformat(),
                    "cleared_counts": {
                        "logs": cleared_count,
                        "errors": cleared_errors,
                        "audits": cleared_audits,
                    },
                    "remaining_counts": self._log_store.get_counts(),
                },
            )

        except Exception as e:
            logger.error(f"Error clearing logs: {str(e)}")
            return PluginResult(success=False, error=f"Failed to clear logs: {str(e)}")

    @kernel_function(name="export_logs", description="Export logs in specified format")
    async def export_logs(
        self,
        format: str = "json",
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        compress: bool = True,
    ) -> PluginResult:
        """Export logs in specified format."""
        try:
            # Parse timestamps
            start_dt = None
            end_dt = None

            if start_time:
                start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if end_time:
                end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))

            # Export logs
            export_result = self._log_store.export_logs(
                format=format, start_time=start_dt, end_time=end_dt, compress=compress
            )

            return PluginResult(
                success=True,
                data={
                    "export_completed": True,
                    "export_id": export_result["export_id"],
                    "format": format,
                    "compressed": compress,
                    "record_count": export_result["record_count"],
                    "file_size_bytes": export_result["file_size"],
                    "download_url": export_result.get("download_url"),  # In production
                    "export_timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error exporting logs: {str(e)}")
            return PluginResult(success=False, error=f"Export failed: {str(e)}")

    @kernel_function(name="analyze_logs", description="Analyze logs for patterns and anomalies")
    async def analyze_logs(
        self,
        analysis_type: str = "patterns",
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> PluginResult:
        """Analyze logs for patterns and anomalies."""
        try:
            # Parse timestamps
            start_dt = None
            end_dt = None

            if start_time:
                start_dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
            if end_time:
                end_dt = datetime.fromisoformat(end_time.replace("Z", "+00:00"))

            # Perform analysis
            if analysis_type == "patterns":
                analysis = self._log_store.analyze_patterns(start_dt, end_dt, agent_id)
            elif analysis_type == "anomalies":
                analysis = self._log_store.detect_anomalies(start_dt, end_dt, agent_id)
            elif analysis_type == "performance":
                analysis = self._log_store.analyze_performance(start_dt, end_dt, agent_id)
            elif analysis_type == "errors":
                analysis = self._log_store.analyze_errors(start_dt, end_dt, agent_id)
            else:
                analysis = self._log_store.analyze_overview(start_dt, end_dt, agent_id)

            return PluginResult(
                success=True,
                data={
                    "analysis_type": analysis_type,
                    "time_period": (
                        f"{start_time} to {end_time}" if start_time and end_time else "all"
                    ),
                    "agent_filter": agent_id,
                    "analysis_results": analysis,
                    "recommendations": self._generate_analysis_recommendations(analysis),
                },
            )

        except Exception as e:
            logger.error(f"Error analyzing logs: {str(e)}")
            return PluginResult(success=False, error=f"Analysis failed: {str(e)}")

    @kernel_function(
        name="create_log_snapshot", description="Create a snapshot of current log state"
    )
    async def create_log_snapshot(
        self, snapshot_name: Optional[str] = None, include_metrics: bool = True
    ) -> PluginResult:
        """Create a snapshot of current log state."""
        try:
            snapshot_id = snapshot_name or f"snapshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            # Create snapshot
            snapshot = {
                "snapshot_id": snapshot_id,
                "created_at": datetime.now().isoformat(),
                "log_counts": self._log_store.get_counts(),
                "current_metrics": (
                    self._metrics.get_metrics(period_hours=1) if include_metrics else None
                ),
                "active_correlation_ids": self._log_store.get_active_correlations(),
                "recent_errors": self._log_store.get_recent_errors(limit=10),
                "performance_summary": self._log_store.get_performance_summary(),
            }

            # Store snapshot
            self._log_store.store_snapshot(snapshot)

            return PluginResult(
                success=True,
                data={
                    "snapshot_created": True,
                    "snapshot_id": snapshot_id,
                    "snapshot_size": len(json.dumps(snapshot)),
                    "snapshot_summary": {
                        "log_count": snapshot["log_counts"]["total_logs"],
                        "error_count": snapshot["log_counts"]["total_errors"],
                        "audit_count": snapshot["log_counts"]["total_audits"],
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error creating log snapshot: {str(e)}")
            return PluginResult(success=False, error=f"Snapshot creation failed: {str(e)}")

    # Helper methods
    async def _detect_performance_anomaly(self, operation: str, duration_ms: float) -> bool:
        """Detect performance anomaly."""
        # Simple threshold-based detection
        thresholds = {
            "search": 1000,  # 1 second
            "process_document": 5000,  # 5 seconds
            "generate_embeddings": 3000,  # 3 seconds
            "validate_transaction": 2000,  # 2 seconds
            "default": 500,  # 500ms
        }

        threshold = thresholds.get(operation, thresholds["default"])
        return duration_ms > threshold

    def _categorize_performance(self, duration_ms: float) -> str:
        """Categorize performance."""
        if duration_ms < 100:
            return "excellent"
        elif duration_ms < 500:
            return "good"
        elif duration_ms < 2000:
            return "acceptable"
        elif duration_ms < 5000:
            return "slow"
        else:
            return "critical"

    def _requires_compliance_review(self, action: str) -> bool:
        """Check if action requires compliance review."""
        sensitive_actions = [
            "account_deletion",
            "large_transfer",
            "kyc_override",
            "fraud_flag_removal",
            "admin_access_grant",
        ]
        return action in sensitive_actions

    def _generate_analysis_recommendations(self, analysis: Dict[str, Any]) -> List[str]:
        """Generate recommendations from analysis."""
        recommendations = []

        if analysis.get("error_rate", 0) > 0.05:  # 5% error rate
            recommendations.append("Investigate high error rate")

        if analysis.get("slow_operations", 0) > 10:
            recommendations.append("Optimize slow operations")

        if analysis.get("repeated_errors", []):
            recommendations.append(
                f"Address repeated errors: {', '.join(analysis['repeated_errors'][:3])}"
            )

        if not recommendations:
            recommendations.append("System performance within acceptable limits")

        return recommendations


# Supporting classes
class LogMetricsCollector:
    """Collects logging and performance metrics."""

    def __init__(self):
        self._metrics = {
            "log_counts": {"DEBUG": 0, "INFO": 0, "WARNING": 0, "ERROR": 0, "CRITICAL": 0},
            "agent_logs": {},
            "error_counts": {},
            "performance": {},
            "timestamps": [],
        }
        self._lock = threading.Lock()

    def record_log(self, level: str, agent_id: Optional[str] = None):
        """Record a log entry."""
        with self._lock:
            # Update level count
            if level in self._metrics["log_counts"]:
                self._metrics["log_counts"][level] += 1

            # Update agent count
            if agent_id:
                if agent_id not in self._metrics["agent_logs"]:
                    self._metrics["agent_logs"][agent_id] = {"total": 0, "by_level": {}}
                self._metrics["agent_logs"][agent_id]["total"] += 1

                if level not in self._metrics["agent_logs"][agent_id]["by_level"]:
                    self._metrics["agent_logs"][agent_id]["by_level"][level] = 0
                self._metrics["agent_logs"][agent_id]["by_level"][level] += 1

            # Record timestamp
            self._metrics["timestamps"].append(datetime.now())

            # Keep only last 10,000 timestamps
            if len(self._metrics["timestamps"]) > 10000:
                self._metrics["timestamps"] = self._metrics["timestamps"][-10000:]

    def record_error(self, error_code: Optional[str], agent_id: Optional[str] = None):
        """Record an error."""
        with self._lock:
            error_key = error_code or "unknown"
            if error_key not in self._metrics["error_counts"]:
                self._metrics["error_counts"][error_key] = 0
            self._metrics["error_counts"][error_key] += 1

    def record_performance(
        self, operation: str, duration_ms: float, success: bool, agent_id: Optional[str] = None
    ):
        """Record performance metrics."""
        with self._lock:
            if operation not in self._metrics["performance"]:
                self._metrics["performance"][operation] = {
                    "count": 0,
                    "total_duration": 0,
                    "success_count": 0,
                    "failure_count": 0,
                    "min_duration": float("inf"),
                    "max_duration": 0,
                    "agent_performance": {},
                }

            op_metrics = self._metrics["performance"][operation]
            op_metrics["count"] += 1
            op_metrics["total_duration"] += duration_ms

            if success:
                op_metrics["success_count"] += 1
            else:
                op_metrics["failure_count"] += 1

            op_metrics["min_duration"] = min(op_metrics["min_duration"], duration_ms)
            op_metrics["max_duration"] = max(op_metrics["max_duration"], duration_ms)

            # Record agent-specific performance
            if agent_id:
                if agent_id not in op_metrics["agent_performance"]:
                    op_metrics["agent_performance"][agent_id] = {"count": 0, "total_duration": 0}
                agent_metrics = op_metrics["agent_performance"][agent_id]
                agent_metrics["count"] += 1
                agent_metrics["total_duration"] += duration_ms

    def get_metrics(self, period_hours: int = 24, agent_id: Optional[str] = None) -> Dict[str, Any]:
        """Get metrics for specified period."""
        with self._lock:
            cutoff = datetime.now() - timedelta(hours=period_hours)
            recent_timestamps = [ts for ts in self._metrics["timestamps"] if ts >= cutoff]

            metrics = {
                "period_hours": period_hours,
                "log_counts": self._metrics["log_counts"].copy(),
                "error_counts": self._metrics["error_counts"].copy(),
                "performance_summary": {},
                "recent_activity": {
                    "log_count": len(recent_timestamps),
                    "logs_per_hour": (
                        len(recent_timestamps) / period_hours if period_hours > 0 else 0
                    ),
                },
            }

            # Calculate performance averages
            for operation, op_metrics in self._metrics["performance"].items():
                if op_metrics["count"] > 0:
                    metrics["performance_summary"][operation] = {
                        "average_duration_ms": op_metrics["total_duration"] / op_metrics["count"],
                        "success_rate": op_metrics["success_count"] / op_metrics["count"] * 100,
                        "total_count": op_metrics["count"],
                        "min_duration_ms": op_metrics["min_duration"],
                        "max_duration_ms": op_metrics["max_duration"],
                    }

            # Filter by agent if specified
            if agent_id:
                agent_metrics = {}
                if agent_id in self._metrics["agent_logs"]:
                    agent_metrics["log_counts"] = self._metrics["agent_logs"][agent_id]

                # Filter performance by agent
                agent_performance = {}
                for operation, op_metrics in self._metrics["performance"].items():
                    if agent_id in op_metrics["agent_performance"]:
                        agent_op_metrics = op_metrics["agent_performance"][agent_id]
                        if agent_op_metrics["count"] > 0:
                            agent_performance[operation] = {
                                "average_duration_ms": agent_op_metrics["total_duration"]
                                / agent_op_metrics["count"],
                                "count": agent_op_metrics["count"],
                            }

                if agent_performance:
                    agent_metrics["performance"] = agent_performance

                metrics["agent_metrics"] = agent_metrics

            return metrics

    def analyze_trends(self, period_hours: int = 24) -> Dict[str, Any]:
        """Analyze trends in metrics."""
        # Simplified trend analysis
        # In production, would use time series analysis
        with self._lock:
            cutoff = datetime.now() - timedelta(hours=period_hours)
            recent_timestamps = [ts for ts in self._metrics["timestamps"] if ts >= cutoff]

            if len(recent_timestamps) < 2:
                return {"insufficient_data": True}

            # Calculate hourly rates
            hours_covered = period_hours
            logs_per_hour = len(recent_timestamps) / hours_covered

            # Simple trend detection
            first_half = [
                ts for ts in recent_timestamps if ts >= cutoff + timedelta(hours=hours_covered / 2)
            ]
            second_half = [
                ts for ts in recent_timestamps if ts < cutoff + timedelta(hours=hours_covered / 2)
            ]

            trend = "stable"
            if len(first_half) > 0 and len(second_half) > 0:
                rate_first = len(first_half) / (hours_covered / 2)
                rate_second = len(second_half) / (hours_covered / 2)

                if rate_second > rate_first * 1.5:
                    trend = "increasing"
                elif rate_second < rate_first * 0.5:
                    trend = "decreasing"

            return {
                "trend": trend,
                "logs_per_hour": logs_per_hour,
                "total_logs": len(recent_timestamps),
                "analysis_period_hours": period_hours,
            }


class LogStore:
    """Stores and manages log entries."""

    def __init__(self):
        self._logs = []
        self._errors = []
        self._audits = []
        self._snapshots = []
        self._lock = threading.Lock()
        self._max_logs = 100000  # Keep last 100k logs in memory

    def store_log(self, log_entry: Dict[str, Any]):
        """Store a log entry."""
        with self._lock:
            self._logs.append(log_entry)

            # Trim if exceeding max size
            if len(self._logs) > self._max_logs:
                self._logs = self._logs[-self._max_logs :]

    def store_error(self, error_entry: Dict[str, Any]):
        """Store an error entry."""
        with self._lock:
            self._errors.append(error_entry)

    def store_audit(self, audit_entry: Dict[str, Any]):
        """Store an audit entry."""
        with self._lock:
            self._audits.append(audit_entry)

    def store_snapshot(self, snapshot: Dict[str, Any]):
        """Store a log snapshot."""
        with self._lock:
            self._snapshots.append(snapshot)

    def get_logs(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        level: Optional[str] = None,
        agent_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Dict[str, Any]]:
        """Get logs with filtering."""
        with self._lock:
            filtered = []

            for log in reversed(self._logs):  # Most recent first
                # Apply filters
                log_time = datetime.fromisoformat(log.get("timestamp", ""))

                if start_time and log_time < start_time:
                    continue
                if end_time and log_time > end_time:
                    continue
                if level and log.get("level") != level:
                    continue
                if agent_id and log.get("agent_id") != agent_id:
                    continue
                if correlation_id and log.get("correlation_id") != correlation_id:
                    continue

                filtered.append(log)

                if len(filtered) >= offset + limit:
                    break

            # Apply pagination
            return filtered[offset : offset + limit]

    def get_log_statistics(
        self,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        agent_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get log statistics."""
        with self._lock:
            filtered_logs = []
            level_counts = {}

            for log in self._logs:
                # Apply filters
                log_time = datetime.fromisoformat(log.get("timestamp", ""))

                if start_time and log_time < start_time:
                    continue
                if end_time and log_time > end_time:
                    continue
                if agent_id and log.get("agent_id") != agent_id:
                    continue

                filtered_logs.append(log)

                # Count by level
                level = log.get("level", "UNKNOWN")
                level_counts[level] = level_counts.get(level, 0) + 1

            # Calculate error rate
            total_logs = len(filtered_logs)
            error_logs = sum(
                1 for log in filtered_logs if log.get("level") in ["ERROR", "CRITICAL"]
            )
            error_rate = error_logs / total_logs if total_logs > 0 else 0

            # Get unique agents
            unique_agents = set(log.get("agent_id") for log in filtered_logs if log.get("agent_id"))

            return {
                "total_logs": total_logs,
                "error_rate": error_rate,
                "level_distribution": level_counts,
                "unique_agents": len(unique_agents),
                "time_period": {
                    "start": start_time.isoformat() if start_time else None,
                    "end": end_time.isoformat() if end_time else None,
                },
            }

    def search_logs(
        self,
        query: str,
        fields: List[str],
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Search logs with query."""
        with self._lock:
            results = []
            query_lower = query.lower()

            for log in reversed(self._logs):
                # Apply time filter
                log_time = datetime.fromisoformat(log.get("timestamp", ""))

                if start_time and log_time < start_time:
                    continue
                if end_time and log_time > end_time:
                    continue

                # Search in specified fields
                matched = False
                for field in fields:
                    if field in log:
                        field_value = str(log[field]).lower()
                        if query_lower in field_value:
                            matched = True
                            break

                if matched:
                    results.append(log)
                    if len(results) >= limit:
                        break

            return results

    def clear_old_logs(self, cutoff: datetime) -> int:
        """Clear logs older than cutoff."""
        with self._lock:
            original_count = len(self._logs)
            self._logs = [
                log
                for log in self._logs
                if datetime.fromisoformat(log.get("timestamp", "")) >= cutoff
            ]
            return original_count - len(self._logs)

    def clear_old_errors(self, cutoff: datetime) -> int:
        """Clear errors older than cutoff."""
        with self._lock:
            original_count = len(self._errors)
            self._errors = [
                error
                for error in self._errors
                if datetime.fromisoformat(error.get("timestamp", "")) >= cutoff
            ]
            return original_count - len(self._errors)

    def clear_old_audits(self, cutoff: datetime) -> int:
        """Clear audits older than cutoff."""
        with self._lock:
            original_count = len(self._audits)
            self._audits = [
                audit
                for audit in self._audits
                if datetime.fromisoformat(audit.get("timestamp", "")) >= cutoff
            ]
            return original_count - len(self._audits)

    def get_counts(self) -> Dict[str, int]:
        """Get counts of stored items."""
        with self._lock:
            return {
                "total_logs": len(self._logs),
                "total_errors": len(self._errors),
                "total_audits": len(self._audits),
                "total_snapshots": len(self._snapshots),
            }

    def export_logs(
        self,
        format: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        compress: bool = True,
    ) -> Dict[str, Any]:
        """Export logs."""
        # Mock implementation
        export_id = f"export_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        return {
            "export_id": export_id,
            "format": format,
            "record_count": 1000,  # Mock
            "file_size": 102400,  # 100KB mock
            "download_url": f"/exports/{export_id}.{format}",
        }

    def analyze_patterns(
        self, start_time: Optional[datetime], end_time: Optional[datetime], agent_id: Optional[str]
    ) -> Dict[str, Any]:
        """Analyze log patterns."""
        # Mock implementation
        return {
            "common_patterns": [
                {"pattern": "API request", "count": 1500},
                {"pattern": "Database query", "count": 1200},
                {"pattern": "Cache miss", "count": 300},
            ],
            "peak_hours": [10, 14, 16],
            "busiest_agent": "query_handler_agent",
            "analysis_period": f"{start_time} to {end_time}" if start_time and end_time else "all",
        }

    def detect_anomalies(
        self, start_time: Optional[datetime], end_time: Optional[datetime], agent_id: Optional[str]
    ) -> Dict[str, Any]:
        """Detect anomalies in logs."""
        # Mock implementation
        return {
            "anomalies_detected": 3,
            "anomaly_list": [
                {
                    "type": "error_spike",
                    "timestamp": datetime.now().isoformat(),
                    "severity": "medium",
                },
                {
                    "type": "performance_degradation",
                    "timestamp": datetime.now().isoformat(),
                    "severity": "low",
                },
            ],
            "recommendations": ["Review error patterns", "Check system resources"],
        }

    def analyze_performance(
        self, start_time: Optional[datetime], end_time: Optional[datetime], agent_id: Optional[str]
    ) -> Dict[str, Any]:
        """Analyze performance from logs."""
        # Mock implementation
        return {
            "average_response_time_ms": 245,
            "p95_response_time_ms": 520,
            "p99_response_time_ms": 890,
            "slowest_operation": "document_processing",
            "performance_trend": "stable",
        }

    def analyze_errors(
        self, start_time: Optional[datetime], end_time: Optional[datetime], agent_id: Optional[str]
    ) -> Dict[str, Any]:
        """Analyze errors from logs."""
        # Mock implementation
        return {
            "total_errors": 45,
            "error_categories": {"validation": 20, "timeout": 15, "connection": 7, "permission": 3},
            "most_common_error": "validation_failed",
            "recurring_errors": ["timeout_exception", "connection_refused"],
        }

    def analyze_overview(
        self, start_time: Optional[datetime], end_time: Optional[datetime], agent_id: Optional[str]
    ) -> Dict[str, Any]:
        """Provide overview analysis."""
        # Mock implementation
        return {
            "system_health": "healthy",
            "availability": 99.95,
            "throughput": "1200 requests/minute",
            "active_agents": 8,
            "recent_incidents": 2,
        }

    def get_active_correlations(self) -> List[str]:
        """Get active correlation IDs."""
        # Mock implementation
        return [f"corr_{i}" for i in range(5)]

    def get_recent_errors(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent errors."""
        # Mock implementation
        return [
            {
                "error_id": f"ERR_{i}",
                "timestamp": datetime.now().isoformat(),
                "message": f"Sample error {i}",
                "agent_id": "agent_1",
            }
            for i in range(min(limit, 5))
        ]

    def get_performance_summary(self) -> Dict[str, Any]:
        """Get performance summary."""
        # Mock implementation
        return {
            "average_latency_ms": 150,
            "success_rate": 99.8,
            "throughput_rps": 50,
            "error_rate": 0.2,
        }
