# Correlation ID
# src/monitoring/logging/correlation_id.py
"""
Correlation ID management for distributed tracing
"""

import contextvars
import uuid
from typing import Optional, Dict, Any
from contextlib import contextmanager
import functools

# Context variables
correlation_id_var = contextvars.ContextVar("correlation_id", default=None)
session_id_var = contextvars.ContextVar("session_id", default=None)
user_id_var = contextvars.ContextVar("user_id", default=None)


class CorrelationContext:
    """Manages correlation context for distributed tracing"""

    @staticmethod
    def get_correlation_id() -> Optional[str]:
        """Get current correlation ID"""
        return correlation_id_var.get()

    @staticmethod
    def set_correlation_id(correlation_id: str) -> None:
        """Set correlation ID in context"""
        correlation_id_var.set(correlation_id)

    @staticmethod
    def generate_correlation_id() -> str:
        """Generate a new correlation ID"""
        return str(uuid.uuid4())

    @staticmethod
    def get_session_id() -> Optional[str]:
        """Get current session ID"""
        return session_id_var.get()

    @staticmethod
    def set_session_id(session_id: str) -> None:
        """Set session ID in context"""
        session_id_var.set(session_id)

    @staticmethod
    def get_user_id() -> Optional[str]:
        """Get current user ID"""
        return user_id_var.get()

    @staticmethod
    def set_user_id(user_id: str) -> None:
        """Set user ID in context"""
        user_id_var.set(user_id)

    @staticmethod
    def get_context() -> Dict[str, Any]:
        """Get all context variables"""
        return {
            "correlation_id": correlation_id_var.get(),
            "session_id": session_id_var.get(),
            "user_id": user_id_var.get(),
        }

    @staticmethod
    def set_context(
        correlation_id: Optional[str] = None,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> None:
        """Set multiple context variables"""
        if correlation_id:
            correlation_id_var.set(correlation_id)
        if session_id:
            session_id_var.set(session_id)
        if user_id:
            user_id_var.set(user_id)


@contextmanager
def correlation_context(
    correlation_id: Optional[str] = None,
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
):
    """Context manager for correlation context"""
    # Store current values
    old_correlation_id = correlation_id_var.get()
    old_session_id = session_id_var.get()
    old_user_id = user_id_var.get()

    # Set new values
    if correlation_id:
        correlation_id_var.set(correlation_id)
    if session_id:
        session_id_var.set(session_id)
    if user_id:
        user_id_var.set(user_id)

    try:
        yield
    finally:
        # Restore old values
        correlation_id_var.set(old_correlation_id)
        session_id_var.set(old_session_id)
        user_id_var.set(old_user_id)


def with_correlation_id(func):
    """Decorator to add correlation ID to function calls"""

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        # Generate correlation ID if not present
        if correlation_id_var.get() is None:
            correlation_id_var.set(CorrelationContext.generate_correlation_id())

        return func(*args, **kwargs)

    return wrapper


class CorrelationMiddleware:
    """Middleware for HTTP frameworks to handle correlation IDs"""

    def __init__(self, app, header_name: str = "X-Correlation-ID"):
        self.app = app
        self.header_name = header_name

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Extract correlation ID from headers
        headers = dict(scope.get("headers", []))
        correlation_id = None

        for key, value in headers.items():
            if key.decode().lower() == self.header_name.lower():
                correlation_id = value.decode()
                break

        if not correlation_id:
            correlation_id = CorrelationContext.generate_correlation_id()

        # Set correlation ID in context
        token = correlation_id_var.set(correlation_id)

        try:
            # Create custom send function to add correlation ID header
            async def send_with_correlation_id(message):
                if message["type"] == "http.response.start":
                    headers = message.get("headers", [])
                    headers.append((self.header_name.encode(), correlation_id.encode()))
                    message["headers"] = headers
                await send(message)

            await self.app(scope, receive, send_with_correlation_id)
        finally:
            correlation_id_var.reset(token)
