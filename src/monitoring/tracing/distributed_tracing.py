# Distributed tracing
# src/monitoring/tracing/distributed_tracing.py
"""
Distributed tracing with OpenTelemetry and Azure Application Insights
"""

import contextlib
from typing import Dict, Any, Optional, Callable, List
from dataclasses import dataclass, asdict
from datetime import datetime
import time
import uuid
import functools

from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode, Span, Tracer
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.context import Context
from opentelemetry.propagate import extract, inject
from opentelemetry.propagators.textmap import CarrierT, Getter, Setter

# Azure Application Insights exporter
try:
    from azure.monitor.opentelemetry.exporter import AzureMonitorTraceExporter

    AZURE_MONITOR_AVAILABLE = True
except ImportError:
    AZURE_MONITOR_AVAILABLE = False


@dataclass
class TraceContext:
    """Distributed trace context"""

    trace_id: str
    span_id: str
    trace_flags: int
    is_remote: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for propagation"""
        return {
            "traceparent": f"00-{self.trace_id}-{self.span_id}-{self.trace_flags:02x}",
            "tracestate": "",
        }


class DistributedTracer:
    """Distributed tracer for multi-agent banking system"""

    def __init__(
        self,
        service_name: str = "vectrabank-agentic",
        enable_azure_monitor: bool = True,
        enable_console_export: bool = False,
    ):
        self.service_name = service_name

        # Create resource
        self.resource = Resource.create(
            {
                "service.name": service_name,
                "service.version": "1.0.0",
                "deployment.environment": "production",
            }
        )

        # Create tracer provider
        self.tracer_provider = TracerProvider(resource=self.resource)
        trace.set_tracer_provider(self.tracer_provider)

        # Add exporters
        self.span_exporters = []

        # Azure Application Insights exporter
        if enable_azure_monitor and AZURE_MONITOR_AVAILABLE:
            try:
                azure_exporter = AzureMonitorTraceExporter()
                azure_processor = BatchSpanProcessor(azure_exporter)
                self.tracer_provider.add_span_processor(azure_processor)
                self.span_exporters.append(azure_exporter)
                print("Azure Application Insights tracing configured")
            except Exception as e:
                print(f"Failed to configure Azure Monitor tracing: {e}")

        # Console exporter for debugging
        if enable_console_export:
            console_exporter = ConsoleSpanExporter()
            console_processor = BatchSpanProcessor(console_exporter)
            self.tracer_provider.add_span_processor(console_processor)
            self.span_exporters.append(console_exporter)

        # Get tracer
        self.tracer: Tracer = trace.get_tracer(service_name)

        # Store active spans
        self.active_spans: Dict[str, Span] = {}

    def start_span(
        self,
        name: str,
        context: Optional[Context] = None,
        kind: trace.SpanKind = trace.SpanKind.INTERNAL,
        attributes: Optional[Dict[str, Any]] = None,
        links: Optional[List[trace.Link]] = None,
    ) -> Span:
        """Start a new span"""
        return self.tracer.start_span(
            name=name, context=context, kind=kind, attributes=attributes, links=links
        )

    @contextlib.contextmanager
    def span(
        self,
        name: str,
        context: Optional[Context] = None,
        kind: trace.SpanKind = trace.SpanKind.INTERNAL,
        attributes: Optional[Dict[str, Any]] = None,
        record_exception: bool = True,
    ):
        """Context manager for creating spans"""
        span = self.start_span(name, context, kind, attributes)

        try:
            with trace.use_span(span, end_on_exit=True):
                if attributes:
                    for key, value in attributes.items():
                        span.set_attribute(key, value)
                yield span
        except Exception as e:
            if record_exception:
                span.record_exception(e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
            raise
        finally:
            span.end()

    def trace_operation(
        self,
        name: str,
        kind: trace.SpanKind = trace.SpanKind.INTERNAL,
        record_exception: bool = True,
    ):
        """Decorator to trace an operation"""

        def decorator(func):
            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                operation_name = name or func.__name__

                with self.span(
                    name=operation_name,
                    kind=kind,
                    attributes={
                        "component": "vectrabank-agentic",
                        "operation": operation_name,
                        "function": func.__name__,
                        "module": func.__module__,
                    },
                    record_exception=record_exception,
                ) as span:
                    try:
                        result = func(*args, **kwargs)
                        span.set_status(Status(StatusCode.OK))
                        return result
                    except Exception as e:
                        if record_exception:
                            span.record_exception(e)
                            span.set_status(Status(StatusCode.ERROR, str(e)))
                        raise

            return wrapper

        return decorator

    def extract_context_from_headers(self, headers: Dict[str, str]) -> Optional[Context]:
        """Extract trace context from HTTP headers"""
        try:
            # Define getter for HTTP headers
            class HeadersGetter(Getter):
                def get(self, carrier: CarrierT, key: str) -> Optional[List[str]]:
                    if isinstance(carrier, dict):
                        return [carrier.get(key)] if key in carrier else None
                    return None

                def keys(self, carrier: CarrierT) -> List[str]:
                    if isinstance(carrier, dict):
                        return list(carrier.keys())
                    return []

            getter = HeadersGetter()
            return extract(headers, getter=getter)
        except Exception as e:
            print(f"Failed to extract trace context: {e}")
            return None

    def inject_context_to_headers(
        self, context: Context, headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, str]:
        """Inject trace context into HTTP headers"""
        if headers is None:
            headers = {}

        try:
            # Define setter for HTTP headers
            class HeadersSetter(Setter):
                def set(self, carrier: CarrierT, key: str, value: str) -> None:
                    if isinstance(carrier, dict):
                        carrier[key] = value

            setter = HeadersSetter()
            inject(context, headers, setter=setter)
            return headers
        except Exception as e:
            print(f"Failed to inject trace context: {e}")
            return headers

    def create_trace_context(self) -> TraceContext:
        """Create a new trace context"""
        span = self.tracer.start_span("root")
        context = trace.set_span_in_context(span)

        # Get trace context
        current_span = trace.get_current_span(context)
        span_context = current_span.get_span_context()

        span.end()  # End the temporary span

        return TraceContext(
            trace_id=format(span_context.trace_id, "032x"),
            span_id=format(span_context.span_id, "016x"),
            trace_flags=span_context.trace_flags,
        )

    def add_event(
        self,
        span: Span,
        name: str,
        attributes: Optional[Dict[str, Any]] = None,
        timestamp: Optional[float] = None,
    ):
        """Add an event to a span"""
        span.add_event(name, attributes=attributes or {}, timestamp=timestamp)

    def set_span_attributes(self, span: Span, attributes: Dict[str, Any]):
        """Set attributes on a span"""
        for key, value in attributes.items():
            span.set_attribute(key, value)

    def record_exception(
        self, span: Span, exception: Exception, attributes: Optional[Dict[str, Any]] = None
    ):
        """Record an exception on a span"""
        span.record_exception(exception, attributes=attributes or {})
        span.set_status(Status(StatusCode.ERROR, str(exception)))

    def get_current_span(self) -> Optional[Span]:
        """Get the current active span"""
        return trace.get_current_span()

    def get_current_context(self) -> Context:
        """Get the current trace context"""
        return trace.context_api.get_current()

    def flush(self):
        """Flush all spans to exporters"""
        for exporter in self.span_exporters:
            if hasattr(exporter, "flush"):
                exporter.flush()

    def shutdown(self):
        """Shutdown the tracer provider"""
        self.tracer_provider.shutdown()


class HttpTraceMiddleware:
    """HTTP middleware for distributed tracing"""

    def __init__(self, tracer: DistributedTracer, app_name: str = "vectrabank-api"):
        self.tracer = tracer
        self.app_name = app_name

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Extract headers
        headers = dict(scope.get("headers", []))
        headers_dict = {k.decode(): v.decode() for k, v in headers.items()}

        # Extract trace context
        trace_context = self.tracer.extract_context_from_headers(headers_dict)

        # Get request details
        method = scope.get("method", "GET")
        path = scope.get("path", "/")

        # Start span for the request
        with self.tracer.span(
            name=f"{method} {path}",
            context=trace_context,
            kind=trace.SpanKind.SERVER,
            attributes={
                "http.method": method,
                "http.route": path,
                "http.url": path,
                "http.target": path,
                "component": self.app_name,
                "span.kind": "server",
            },
        ) as span:
            # Create custom send function to add trace headers
            async def send_with_trace(message):
                if message["type"] == "http.response.start":
                    # Inject trace context into response headers
                    current_context = self.tracer.get_current_context()
                    response_headers = dict(message.get("headers", []))
                    response_headers_dict = {
                        k.decode(): v.decode() for k, v in response_headers}

                    trace_headers = self.tracer.inject_context_to_headers(
                        current_context, response_headers_dict
                    )

                    # Convert back to list of tuples
                    new_headers = [(k.encode(), v.encode())
                                   for k, v in trace_headers.items()]
                    message["headers"] = new_headers

                await send(message)

            try:
                await self.app(scope, receive, send_with_trace)

                # Record response status when available
                async def record_response_status():
                    response = await receive()
                    if response.get("type") == "http.response.start":
                        status_code = response.get("status", 200)
                        span.set_attribute("http.status_code", status_code)

                        if status_code >= 400:
                            span.set_status(Status(StatusCode.ERROR))
                        else:
                            span.set_status(Status(StatusCode.OK))

                    return response

                # We need to intercept the response to get status code
                # This requires more complex middleware implementation
                # For simplicity, we'll set status based on exception

            except Exception as e:
                self.tracer.record_exception(span, e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise


class DatabaseTraceWrapper:
    """Wrapper for database operations with tracing"""

    def __init__(self, tracer: DistributedTracer, db_client, database_name: str):
        self.tracer = tracer
        self.db_client = db_client
        self.database_name = database_name

    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict] = None,
        operation: str = "query",
        collection: Optional[str] = None,
    ):
        """Execute a database query with tracing"""
        with self.tracer.span(
            name=f"db.{operation}",
            kind=trace.SpanKind.CLIENT,
            attributes={
                "db.system": "cosmosdb",
                "db.name": self.database_name,
                "db.operation": operation,
                "db.query": query[:200],  # Truncate for safety
                "db.collection": collection or "unknown",
                "component": "vectrabank-database",
            },
        ) as span:
            try:
                start_time = time.time()
                result = await self.db_client.execute_query(query, parameters)
                duration = (time.time() - start_time) * 1000

                span.set_attribute("db.duration_ms", duration)
                span.set_attribute(
                    "db.result_count", len(result) if isinstance(
                        result, list) else 1
                )
                span.set_status(Status(StatusCode.OK))

                return result
            except Exception as e:
                self.tracer.record_exception(span, e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise

    async def insert_document(self, document: Dict, collection: str):
        """Insert a document with tracing"""
        return await self.execute_query(
            query="INSERT", parameters=document, operation="insert", collection=collection
        )

    async def find_document(self, query: Dict, collection: str):
        """Find documents with tracing"""
        return await self.execute_query(
            query=str(query)[:200], parameters=query, operation="find", collection=collection
        )


class ExternalServiceTracer:
    """Tracer for external service calls"""

    def __init__(self, tracer: DistributedTracer, service_name: str):
        self.tracer = tracer
        self.service_name = service_name

    async def call_service(
        self,
        service_url: str,
        method: str = "GET",
        headers: Optional[Dict] = None,
        data: Optional[Any] = None,
        operation: Optional[str] = None,
    ):
        """Call an external service with tracing"""
        operation_name = operation or f"{method} {service_url}"

        with self.tracer.span(
            name=operation_name,
            kind=trace.SpanKind.CLIENT,
            attributes={
                "http.method": method,
                "http.url": service_url,
                "peer.service": self.service_name,
                "component": "vectrabank-external-service",
            },
        ) as span:
            # Inject trace context into headers
            trace_context = self.tracer.get_current_context()
            request_headers = headers or {}
            request_headers = self.tracer.inject_context_to_headers(
                trace_context, request_headers)

            try:
                import aiohttp

                start_time = time.time()

                async with aiohttp.ClientSession() as session:
                    async with session.request(
                        method=method,
                        url=service_url,
                        headers=request_headers,
                        json=data if data else None,
                    ) as response:
                        duration = (time.time() - start_time) * 1000

                        # Record response attributes
                        span.set_attribute("http.status_code", response.status)
                        span.set_attribute("http.duration_ms", duration)
                        span.set_attribute(
                            "http.response_size", response.content_length or 0)

                        if response.status >= 400:
                            span.set_status(
                                Status(StatusCode.ERROR, f"HTTP {response.status}"))
                        else:
                            span.set_status(Status(StatusCode.OK))

                        # Read response
                        response_data = (
                            await response.json()
                            if response.content_type == "application/json"
                            else await response.text()
                        )

                        return response_data

            except Exception as e:
                self.tracer.record_exception(span, e)
                span.set_status(Status(StatusCode.ERROR, str(e)))
                raise
