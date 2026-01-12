# Monitoring Configuration for VectraBank
"""Application monitoring and observability setup"""
import os
import logging
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from azure.monitor.opentelemetry import configure_azure_monitor


class MonitoringSetup:
    """Setup monitoring and observability"""
    
    @staticmethod
    def configure():
        """Configure monitoring"""
        
        # Azure Application Insights
        connection_string = os.getenv("APPLICATION_INSIGHTS_CONNECTION_STRING")
        if connection_string:
            configure_azure_monitor(connection_string=connection_string)
        
        # OpenTelemetry
        resource = Resource.create({"service.name": "vectrabank-api"})
        
        # Tracing
        tracer_provider = TracerProvider(resource=resource)
        otlp_exporter = OTLPSpanExporter(
            endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
        )
        tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        trace.set_tracer_provider(tracer_provider)
        
        # Metrics
        metric_reader = PeriodicExportingMetricReader(
            OTLPMetricExporter(
                endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
            )
        )
        meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
        metrics.set_meter_provider(meter_provider)
        
        logging.info("Monitoring configured successfully")


# Metrics
meter = metrics.get_meter(__name__)
request_counter = meter.create_counter("requests_total", description="Total requests")
error_counter = meter.create_counter("errors_total", description="Total errors")
response_time = meter.create_histogram("response_time_seconds", description="Response time")


def track_request(endpoint: str):
    """Track request"""
    request_counter.add(1, {"endpoint": endpoint})


def track_error(error_type: str):
    """Track error"""
    error_counter.add(1, {"error_type": error_type})


def track_response_time(endpoint: str, duration: float):
    """Track response time"""
    response_time.record(duration, {"endpoint": endpoint})
