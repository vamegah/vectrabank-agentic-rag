# Rate limiting middleware
import time
from typing import Dict, Any, Optional
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
import asyncio

from src.core.infrastructure.cache.redis_client import RedisCacheClient as RedisCache


class RateLimitingMiddleware(BaseHTTPMiddleware):
    """Rate limiting middleware using sliding window algorithm"""

    def __init__(
        self,
        app: ASGIApp,
        redis_cache: RedisCache,
        default_limit: int = 100,
        default_window: int = 60,  # seconds
        limits_by_path: Dict[str, Dict[str, int]] = None,
    ):
        super().__init__(app)
        self.redis = redis_cache
        self.default_limit = default_limit
        self.default_window = default_window
        self.limits_by_path = limits_by_path or {}

    async def dispatch(self, request: Request, call_next):
        client_id = self._get_client_identifier(request)
        path = request.url.path

        # Get rate limit configuration for this path
        limit_config = self._get_limit_config(path)

        # Check rate limit
        is_allowed, headers = await self._check_rate_limit(client_id, path, limit_config)

        if not is_allowed:
            raise HTTPException(status_code=429, detail="Rate limit exceeded", headers=headers)

        response = await call_next(request)

        # Add rate limit headers to response
        for key, value in headers.items():
            response.headers[key] = value

        return response

    def _get_client_identifier(self, request: Request) -> str:
        """Get unique identifier for client"""
        # Try to get user ID from authenticated user
        user_id = None
        if hasattr(request.state, "user"):
            user_id = request.state.user.get("user_id")

        if user_id:
            return f"user:{user_id}"

        # Fall back to IP-based identification
        client_ip = self._get_client_ip(request)
        return f"ip:{client_ip}"

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP address"""
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            return forwarded_for.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _get_limit_config(self, path: str) -> Dict[str, int]:
        """Get rate limit configuration for path"""
        for pattern, config in self.limits_by_path.items():
            if path.startswith(pattern):
                return config

        return {"limit": self.default_limit, "window": self.default_window}

    async def _check_rate_limit(
        self, client_id: str, path: str, config: Dict[str, int]
    ) -> tuple[bool, Dict[str, str]]:
        """Check if request is allowed based on rate limit"""
        limit = config["limit"]
        window = config["window"]

        # Create Redis key
        key = f"ratelimit:{client_id}:{path}"
        current_time = int(time.time())

        # Use Redis sorted set for sliding window
        pipeline = self.redis.pipeline()

        # Remove old requests
        pipeline.zremrangebyscore(key, 0, current_time - window)

        # Count current requests
        pipeline.zcard(key)

        # Add current request
        pipeline.zadd(key, {str(current_time): current_time})

        # Set expiry
        pipeline.expire(key, window + 1)

        results = await pipeline.execute()

        current_count = results[1]

        # Prepare headers
        headers = {
            "X-RateLimit-Limit": str(limit),
            "X-RateLimit-Remaining": str(max(0, limit - current_count)),
            "X-RateLimit-Reset": str(current_time + window),
        }

        return current_count < limit, headers


class AdaptiveRateLimiter:
    """Adaptive rate limiter that adjusts based on system load"""

    def __init__(self, redis_cache: RedisCache, base_limit: int = 100):
        self.redis = redis_cache
        self.base_limit = base_limit
        self.load_thresholds = {"low": 0.3, "medium": 0.7, "high": 0.9}

    async def get_adjusted_limit(self, client_id: str, path: str) -> Dict[str, int]:
        """Get rate limit adjusted for current system load"""

        # Check system load
        system_load = await self._get_system_load()

        # Adjust limit based on load
        if system_load > self.load_thresholds["high"]:
            multiplier = 0.5  # Reduce limit by 50% under high load
        elif system_load > self.load_thresholds["medium"]:
            multiplier = 0.75  # Reduce limit by 25% under medium load
        elif system_load < self.load_thresholds["low"]:
            multiplier = 1.5  # Increase limit by 50% under low load
        else:
            multiplier = 1.0

        adjusted_limit = int(self.base_limit * multiplier)

        # Apply client-specific adjustments
        client_history = await self._get_client_history(client_id)
        if client_history.get("violations", 0) > 0:
            # Reduce limit for clients with violations
            adjusted_limit = max(10, adjusted_limit // 2)

        return {"limit": adjusted_limit, "window": 60}  # Fixed window for now

    async def _get_system_load(self) -> float:
        """Get current system load (simplified)"""
        # In production, this would check CPU, memory, queue sizes, etc.
        try:
            # Check Redis memory usage as proxy for load
            info = await self.redis.info("memory")
            used_memory = int(info.get("used_memory", 0))
            max_memory = int(info.get("maxmemory", 1))

            if max_memory > 0:
                return used_memory / max_memory
        except Exception:
            pass

        return 0.5  # Default to medium load

    async def _get_client_history(self, client_id: str) -> Dict[str, Any]:
        """Get rate limit violation history for client"""
        key = f"ratelimit:history:{client_id}"
        history = await self.redis.get(key)

        if history:
            return eval(history)  # In production, use proper serialization

        return {"violations": 0, "last_violation": None}

    async def record_violation(self, client_id: str):
        """Record a rate limit violation for client"""
        key = f"ratelimit:history:{client_id}"
        history = await self._get_client_history(client_id)

        history["violations"] = history.get("violations", 0) + 1
        history["last_violation"] = time.time()

        # Store for 24 hours
        await self.redis.set(key, str(history), expire=86400)
