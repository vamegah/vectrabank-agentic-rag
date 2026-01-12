# Logging middleware
import time
import json
import logging
from typing import Callable, Dict, Any
from uuid import uuid4
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from src.monitoring.logging.structured_logging import StructuredLogger
from src.monitoring.tracing.distributed_tracing import DistributedTracer as TracingManager

logger = StructuredLogger(__name__)
tracing_manager = TracingManager()


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware for structured logging and request/response tracking"""

    def __init__(self, app: ASGIApp, exclude_paths: list = None):
        super().__init__(app)
        self.exclude_paths = exclude_paths or [
            "/health",
            "/metrics",
            "/docs",
            "/redoc",
            "/favicon.ico",
        ]

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip logging for excluded paths
        if any(request.url.path.startswith(path) for path in self.exclude_paths):
            return await call_next(request)

        # Generate correlation ID
        correlation_id = request.headers.get("X-Correlation-ID", str(uuid4()))

        # Create trace context
        trace_context = {
            "correlation_id": correlation_id,
            "request_id": str(uuid4()),
            "method": request.method,
            "url": str(request.url),
            "client_ip": self._get_client_ip(request),
            "user_agent": request.headers.get("user-agent", ""),
            "content_type": request.headers.get("content-type", ""),
        }

        # Start span for tracing
        span = tracing_manager.start_span(
            name=f"HTTP {request.method} {request.url.path}", context=trace_context
        )

        try:
            # Log request
            await self._log_request(request, trace_context)

            # Process request and measure time
            start_time = time.time()
            response = await call_next(request)
            process_time = (time.time() - start_time) * 1000

            # Add headers for tracing
            response.headers["X-Correlation-ID"] = correlation_id
            response.headers["X-Request-ID"] = trace_context["request_id"]
            response.headers["X-Process-Time"] = str(process_time)

            # Log response
            await self._log_response(response, trace_context, process_time)

            # End span
            tracing_manager.end_span(
                span, {"status_code": response.status_code, "process_time_ms": process_time}
            )

            return response

        except Exception as e:
            # Log error
            await self._log_error(e, trace_context)

            # End span with error
            tracing_manager.end_span(span, {"error": str(e), "status_code": 500}, error=True)

            raise

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address"""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    async def _log_request(self, request: Request, context: Dict[str, Any]):
        """Log incoming request"""
        request_body = {}

        try:
            # Read and parse request body for logging
            if request.method in ["POST", "PUT", "PATCH"]:
                body_bytes = await request.body()
                if body_bytes:
                    # Create a copy of the request with the body
                    request_body = json.loads(body_bytes.decode())

                    # Mask sensitive data
                    request_body = self._mask_sensitive_data(request_body)
        except Exception:
            # If we can't parse the body, log without it
            pass

        log_data = {
            **context,
            "event": "http_request",
            "request_body": request_body,
            "query_params": dict(request.query_params),
            "headers": self._filter_headers(dict(request.headers)),
        }

        logger.info("Incoming request", extra=log_data)

    async def _log_response(self, response: Response, context: Dict[str, Any], process_time: float):
        """Log outgoing response"""
        log_data = {
            **context,
            "event": "http_response",
            "status_code": response.status_code,
            "process_time_ms": process_time,
            "response_headers": self._filter_headers(dict(response.headers)),
        }

        # Log at different levels based on status code
        if response.status_code >= 500:
            logger.error("Server error response", extra=log_data)
        elif response.status_code >= 400:
            logger.warning("Client error response", extra=log_data)
        else:
            logger.info("Success response", extra=log_data)

    async def _log_error(self, error: Exception, context: Dict[str, Any]):
        """Log error"""
        log_data = {
            **context,
            "event": "http_error",
            "error_type": type(error).__name__,
            "error_message": str(error),
            "status_code": 500,
        }

        logger.error("Request processing error", extra=log_data, exc_info=True)

    def _mask_sensitive_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Mask sensitive data for logging"""
        sensitive_fields = [
            "password",
            "pin",
            "ssn",
            "credit_card",
            "cvv",
            "account_number",
            "token",
            "authorization",
        ]

        if isinstance(data, dict):
            masked_data = {}
            for key, value in data.items():
                if key.lower() in sensitive_fields:
                    masked_data[key] = "***MASKED***"
                elif isinstance(value, (dict, list)):
                    masked_data[key] = self._mask_sensitive_data(value)
                else:
                    masked_data[key] = value
            return masked_data
        elif isinstance(data, list):
            return [self._mask_sensitive_data(item) for item in data]
        else:
            return data

    def _filter_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Filter sensitive headers for logging"""
        sensitive_headers = ["authorization", "cookie", "set-cookie"]
        return {
            k: "***MASKED***" if k.lower() in sensitive_headers else v for k, v in headers.items()
        }
