# Structured logging
# src/monitoring/logging/structured_logging.py
"""
Structured logging with JSON format for Azure Monitor integration
"""

import json
import logging
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Union
from enum import Enum
import uuid
from dataclasses import dataclass, asdict, field
from contextvars import ContextVar
from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

# Context variable for correlation ID
correlation_id_var: ContextVar[Optional[str]] = ContextVar("correlation_id", default=None)


class LogLevel(Enum):
    """Standardized log levels"""

    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class LogEntry:
    """Structured log entry following OpenTelemetry standards"""

    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    level: str = LogLevel.INFO.value
    message: str = ""
    correlation_id: Optional[str] = None
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    agent_id: Optional[str] = None
    workflow_id: Optional[str] = None
    component: str = "vectrabank-agentic"
    operation_name: Optional[str] = None
    duration_ms: Optional[float] = None
    error_code: Optional[str] = None
    error_details: Optional[str] = None
    custom_dimensions: Dict[str, Any] = field(default_factory=dict)
    properties: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert log entry to dictionary"""
        result = asdict(self)
        # Add custom dimensions to properties for Azure Monitor
        if self.custom_dimensions:
            result["properties"].update(self.custom_dimensions)
        return result


class StructuredLogger:
    """Enterprise-grade structured logger with Azure Monitor integration"""

    def __init__(
        self,
        component_name: str,
        enable_azure_monitor: bool = True,
        log_level: LogLevel = LogLevel.INFO,
    ):
        self.component_name = component_name
        self.logger = logging.getLogger(f"vectrabank.{component_name}")
        self.logger.setLevel(logging._nameToLevel[log_level.value])

        # Configure handlers
        self._setup_handlers(enable_azure_monitor)

        # Initialize Azure Monitor if enabled
        if enable_azure_monitor:
            try:
                configure_azure_monitor()
                self.azure_monitor_enabled = True
            except Exception as e:
                print(f"Azure Monitor configuration failed: {e}")
                self.azure_monitor_enabled = False
        else:
            self.azure_monitor_enabled = False

    def _setup_handlers(self, enable_azure_monitor: bool):
        """Setup log handlers"""
        # Clear existing handlers
        self.logger.handlers.clear()

        # Console handler with JSON formatting
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(JsonFormatter())
        self.logger.addHandler(console_handler)

        # File handler for local logs
        file_handler = logging.FileHandler(f"logs/{self.component_name}.jsonl")
        file_handler.setFormatter(JsonFormatter())
        self.logger.addHandler(file_handler)

        # Add Azure Monitor handler if enabled
        if enable_azure_monitor:
            try:
                from azure.monitor.opentelemetry.exporter import AzureMonitorLogExporter
                from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
                from opentelemetry.sdk._logs.export import BatchLogRecordProcessor

                logger_provider = LoggerProvider()
                azure_log_exporter = AzureMonitorLogExporter()
                logger_provider.add_log_record_processor(
                    BatchLogRecordProcessor(azure_log_exporter)
                )

                azure_handler = LoggingHandler(logger_provider=logger_provider)
                azure_handler.setFormatter(JsonFormatter())
                self.logger.addHandler(azure_handler)
            except ImportError:
                print("Azure Monitor exporter not available")

    def log(
        self,
        level: LogLevel,
        message: str,
        correlation_id: Optional[str] = None,
        agent_id: Optional[str] = None,
        workflow_id: Optional[str] = None,
        operation_name: Optional[str] = None,
        duration_ms: Optional[float] = None,
        error_details: Optional[str] = None,
        **custom_dimensions,
    ):
        """Log a structured message"""
        if correlation_id is None:
            correlation_id = correlation_id_var.get()

        log_entry = LogEntry(
            level=level.value,
            message=message,
            correlation_id=correlation_id,
            agent_id=agent_id,
            workflow_id=workflow_id,
            component=self.component_name,
            operation_name=operation_name,
            duration_ms=duration_ms,
            error_details=error_details,
            custom_dimensions=custom_dimensions,
        )

        log_method = getattr(self.logger, level.value.lower())
        log_method(json.dumps(log_entry.to_dict()))

    def debug(self, message: str, **kwargs):
        """Log debug message"""
        self.log(LogLevel.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        """Log info message"""
        self.log(LogLevel.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message"""
        self.log(LogLevel.WARNING, message, **kwargs)

    def error(self, message: str, error: Optional[Exception] = None, **kwargs):
        """Log error message"""
        if error:
            kwargs["error_details"] = str(error)
            kwargs["error_code"] = type(error).__name__
        self.log(LogLevel.ERROR, message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message"""
        self.log(LogLevel.CRITICAL, message, **kwargs)

    def time_operation(self, operation_name: str):
        """Decorator to time an operation"""

        def decorator(func):
            def wrapper(*args, **kwargs):
                start_time = time.time()
                correlation_id = correlation_id_var.get()

                try:
                    result = func(*args, **kwargs)
                    duration_ms = (time.time() - start_time) * 1000

                    self.info(
                        f"Operation {operation_name} completed",
                        operation_name=operation_name,
                        duration_ms=duration_ms,
                        correlation_id=correlation_id,
                    )
                    return result
                except Exception as e:
                    duration_ms = (time.time() - start_time) * 1000
                    self.error(
                        f"Operation {operation_name} failed",
                        error=e,
                        operation_name=operation_name,
                        duration_ms=duration_ms,
                        correlation_id=correlation_id,
                    )
                    raise

            return wrapper

        return decorator


class JsonFormatter(logging.Formatter):
    """JSON formatter for structured logging"""

    def format(self, record: logging.LogRecord) -> str:
        try:
            # Parse the JSON message if it's already JSON
            log_data = json.loads(record.getMessage())
        except json.JSONDecodeError:
            # If not JSON, create a structured log entry
            log_data = {
                "timestamp": self.formatTime(record),
                "level": record.levelname,
                "message": record.getMessage(),
                "module": record.module,
                "function": record.funcName,
                "line": record.lineno,
                "thread": record.threadName,
            }

            # Add exception info if present
            if record.exc_info:
                log_data["exception"] = self.formatException(record.exc_info)

        # Add correlation ID if available
        correlation_id = correlation_id_var.get()
        if correlation_id:
            log_data["correlation_id"] = correlation_id

        return json.dumps(log_data)
