# Circuit breaker
from typing import Dict, Any, Optional, Callable
import asyncio
import time
from enum import Enum
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """Circuit breaker pattern implementation"""

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: int = 30,
        half_open_max_attempts: int = 3,
        excluded_exceptions: tuple = (),
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_attempts = half_open_max_attempts
        self.excluded_exceptions = excluded_exceptions

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time = None
        self.half_open_attempts = 0
        self.success_count = 0

        self._lock = asyncio.Lock()

    async def execute(self, func: Callable, *args, **kwargs) -> Any:
        """Execute function with circuit breaker protection"""

        # Check if circuit is open
        if self.state == CircuitState.OPEN:
            # Check if recovery timeout has passed
            if self.last_failure_time:
                elapsed = time.time() - self.last_failure_time
                if elapsed > self.recovery_timeout:
                    async with self._lock:
                        if self.state == CircuitState.OPEN:
                            self.state = CircuitState.HALF_OPEN
                            self.half_open_attempts = 0
                            logger.info(f"Circuit moved to HALF_OPEN after {elapsed}s")
                else:
                    raise CircuitOpenError(
                        f"Circuit is OPEN. Retry in {self.recovery_timeout - elapsed:.1f}s"
                    )
            else:
                raise CircuitOpenError("Circuit is OPEN")

        # Execute the function
        try:
            result = await func(*args, **kwargs)
            await self._record_success()
            return result

        except Exception as e:
            # Check if exception is excluded
            if isinstance(e, self.excluded_exceptions):
                raise

            await self._record_failure()
            raise

    async def _record_success(self):
        """Record successful execution"""
        async with self._lock:
            if self.state == CircuitState.HALF_OPEN:
                self.half_open_attempts += 1
                self.success_count += 1

                # If enough successes, close the circuit
                if self.success_count >= self.half_open_max_attempts:
                    self.state = CircuitState.CLOSED
                    self.failure_count = 0
                    self.success_count = 0
                    logger.info("Circuit moved to CLOSED after successful attempts")
            else:
                # Reset failure count on success
                self.failure_count = 0
                self.success_count += 1

    async def _record_failure(self):
        """Record failed execution"""
        async with self._lock:
            self.failure_count += 1
            self.last_failure_time = time.time()

            if self.state == CircuitState.HALF_OPEN:
                # Failure in half-open state, open the circuit again
                self.state = CircuitState.OPEN
                self.half_open_attempts = 0
                logger.warning("Circuit moved back to OPEN after failure in HALF_OPEN")
            elif self.state == CircuitState.CLOSED:
                # Check if threshold reached
                if self.failure_count >= self.failure_threshold:
                    self.state = CircuitState.OPEN
                    logger.error(f"Circuit moved to OPEN after {self.failure_count} failures")

    def get_status(self) -> Dict[str, Any]:
        """Get current circuit breaker status"""
        return {
            "state": self.state.value,
            "failure_count": self.failure_count,
            "success_count": self.success_count,
            "last_failure_time": self.last_failure_time,
            "half_open_attempts": self.half_open_attempts,
        }

    def reset(self):
        """Reset circuit breaker to closed state"""
        with self._lock:
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.success_count = 0
            self.last_failure_time = None
            self.half_open_attempts = 0
            logger.info("Circuit reset to CLOSED")


class CircuitOpenError(Exception):
    """Exception raised when circuit is open"""

    pass


class AdaptiveCircuitBreaker(CircuitBreaker):
    """Adaptive circuit breaker that adjusts thresholds based on load"""

    def __init__(
        self,
        initial_failure_threshold: int = 5,
        min_failure_threshold: int = 2,
        max_failure_threshold: int = 20,
        load_smoothing_factor: float = 0.7,
    ):
        super().__init__(failure_threshold=initial_failure_threshold)

        self.initial_failure_threshold = initial_failure_threshold
        self.min_failure_threshold = min_failure_threshold
        self.max_failure_threshold = max_failure_threshold
        self.load_smoothing_factor = load_smoothing_factor

        self.system_load = 0.5  # Default to medium load
        self.response_time_history = []

    async def _adjust_threshold(self, response_time: float):
        """Adjust failure threshold based on system load and response times"""

        # Update response time history
        self.response_time_history.append(response_time)
        if len(self.response_time_history) > 100:
            self.response_time_history.pop(0)

        # Calculate average response time
        if self.response_time_history:
            avg_response_time = sum(self.response_time_history) / len(self.response_time_history)

            # Adjust threshold based on response time
            if avg_response_time > 1000:  # More than 1 second
                # Increase threshold (be more tolerant) under high load
                new_threshold = min(self.max_failure_threshold, self.failure_threshold * 1.5)
            elif avg_response_time < 100:  # Less than 100ms
                # Decrease threshold (be less tolerant) under low load
                new_threshold = max(self.min_failure_threshold, self.failure_threshold * 0.7)
            else:
                # Reset to initial
                new_threshold = self.initial_failure_threshold

            # Smooth the adjustment
            self.failure_threshold = int(
                self.load_smoothing_factor * self.failure_threshold
                + (1 - self.load_smoothing_factor) * new_threshold
            )

            # Ensure within bounds
            self.failure_threshold = max(
                self.min_failure_threshold, min(self.failure_threshold, self.max_failure_threshold)
            )

    async def execute(self, func: Callable, *args, **kwargs) -> Any:
        """Execute with adaptive circuit breaking"""
        start_time = time.time()

        try:
            result = await super().execute(func, *args, **kwargs)

            # Record response time for adjustment
            response_time = (time.time() - start_time) * 1000
            await self._adjust_threshold(response_time)

            return result

        except Exception as e:
            # Record failure response time
            response_time = (time.time() - start_time) * 1000
            await self._adjust_threshold(response_time)
            raise


class CircuitBreakerManager:
    """Manage multiple circuit breakers"""

    def __init__(self):
        self.circuit_breakers: Dict[str, CircuitBreaker] = {}

    def get_breaker(self, service_name: str, **kwargs) -> CircuitBreaker:
        """Get or create circuit breaker for service"""
        if service_name not in self.circuit_breakers:
            self.circuit_breakers[service_name] = CircuitBreaker(**kwargs)

        return self.circuit_breakers[service_name]

    def get_all_statuses(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all circuit breakers"""
        return {name: breaker.get_status() for name, breaker in self.circuit_breakers.items()}

    def reset_all(self):
        """Reset all circuit breakers"""
        for breaker in self.circuit_breakers.values():
            breaker.reset()
