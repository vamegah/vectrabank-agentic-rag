# Redis client
"""
Redis client implementation for caching layer.
"""

import asyncio
from typing import Any, Optional, Dict, List
from uuid import UUID
import json
import pickle
from datetime import datetime, timedelta, timezone

import redis.asyncio as redis
from redis.asyncio import Redis

from application.ports import CacheStore


class RedisCacheClient(CacheStore):
    """
    Redis implementation of CacheStore interface.
    Provides distributed caching with TTL support.
    """

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        password: Optional[str] = None,
        db: int = 0,
        max_connections: int = 10,
        default_ttl: int = 300,  # 5 minutes default
    ):
        self.host = host
        self.port = port
        self.password = password
        self.db = db
        self.max_connections = max_connections
        self.default_ttl = default_ttl

        # Connection pool
        self.redis_client: Optional[Redis] = None
        self._connection_pool = None

        # Statistics
        self.stats = {"hits": 0, "misses": 0, "sets": 0, "deletes": 0, "errors": 0}

    async def connect(self):
        """Connect to Redis server"""
        try:
            self.redis_client = redis.Redis(
                host=self.host,
                port=self.port,
                password=self.password,
                db=self.db,
                max_connections=self.max_connections,
                decode_responses=False,  # We'll handle encoding/decoding
                health_check_interval=30,
            )

            # Test connection
            await self.redis_client.ping()
            print(f"Connected to Redis at {self.host}:{self.port}")

        except Exception as e:
            print(f"Error connecting to Redis: {e}")
            raise

    async def disconnect(self):
        """Disconnect from Redis"""
        if self.redis_client:
            await self.redis_client.close()
            print("Disconnected from Redis")

    async def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value if found, None otherwise
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            value = await self.redis_client.get(key)

            if value is None:
                self.stats["misses"] += 1
                return None

            self.stats["hits"] += 1

            # Deserialize value
            try:
                # Try JSON first
                return json.loads(value)
            except json.JSONDecodeError:
                # Fall back to pickle
                return pickle.loads(value)

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error getting key {key}: {e}")
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        Set value in cache.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds

        Returns:
            True if successful
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            # Serialize value
            try:
                # Try JSON first
                serialized = json.dumps(value, default=self._json_serializer)
            except (TypeError, ValueError):
                # Fall back to pickle for complex objects
                serialized = pickle.dumps(value)

            # Set with TTL
            ttl = ttl if ttl is not None else self.default_ttl

            if ttl > 0:
                await self.redis_client.setex(key, ttl, serialized)
            else:
                await self.redis_client.set(key, serialized)

            self.stats["sets"] += 1
            return True

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error setting key {key}: {e}")
            return False

    def _json_serializer(self, obj):
        """Custom JSON serializer for complex objects"""
        if isinstance(obj, (datetime,)):
            return obj.isoformat()
        elif isinstance(obj, UUID):
            return str(obj)
        elif hasattr(obj, "__dict__"):
            return obj.__dict__
        else:
            raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

    async def delete(self, key: str) -> bool:
        """
        Delete value from cache.

        Args:
            key: Cache key

        Returns:
            True if successful
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            result = await self.redis_client.delete(key)
            self.stats["deletes"] += 1
            return result > 0

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error deleting key {key}: {e}")
            return False

    async def exists(self, key: str) -> bool:
        """
        Check if key exists in cache.

        Args:
            key: Cache key

        Returns:
            True if key exists
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            return await self.redis_client.exists(key) > 0
        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error checking key {key}: {e}")
            return False

    async def increment(self, key: str, amount: int = 1) -> int:
        """
        Increment value in cache (atomic operation).

        Args:
            key: Cache key
            amount: Amount to increment

        Returns:
            New value after increment
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            return await self.redis_client.incrby(key, amount)
        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error incrementing key {key}: {e}")
            return 0

    async def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """
        Get multiple values from cache.

        Args:
            keys: List of cache keys

        Returns:
            Dictionary of key-value pairs
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            values = await self.redis_client.mget(keys)

            result = {}
            for key, value in zip(keys, values):
                if value is not None:
                    try:
                        result[key] = json.loads(value)
                    except json.JSONDecodeError:
                        result[key] = pickle.loads(value)
                else:
                    self.stats["misses"] += 1

            self.stats["hits"] += len(result)
            return result

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error getting many keys: {e}")
            return {}

    async def set_many(self, data: Dict[str, Any], ttl: Optional[int] = None) -> bool:
        """
        Set multiple values in cache.

        Args:
            data: Dictionary of key-value pairs
            ttl: Time to live in seconds

        Returns:
            True if successful
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            pipeline = self.redis_client.pipeline()

            for key, value in data.items():
                # Serialize value
                try:
                    serialized = json.dumps(value, default=self._json_serializer)
                except (TypeError, ValueError):
                    serialized = pickle.dumps(value)

                if ttl and ttl > 0:
                    pipeline.setex(key, ttl, serialized)
                else:
                    pipeline.set(key, serialized)

            await pipeline.execute()
            self.stats["sets"] += len(data)
            return True

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error setting many keys: {e}")
            return False

    async def delete_many(self, keys: List[str]) -> int:
        """
        Delete multiple values from cache.

        Args:
            keys: List of cache keys

        Returns:
            Number of keys deleted
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            result = await self.redis_client.delete(*keys)
            self.stats["deletes"] += result
            return result

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error deleting many keys: {e}")
            return 0

    async def clear_pattern(self, pattern: str) -> int:
        """
        Clear all keys matching a pattern.

        Args:
            pattern: Redis pattern (e.g., "cache:*")

        Returns:
            Number of keys deleted
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            # Get all keys matching pattern
            keys = []
            async for key in self.redis_client.scan_iter(match=pattern):
                keys.append(key)

            if keys:
                return await self.delete_many(keys)
            return 0

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error clearing pattern {pattern}: {e}")
            return 0

    async def get_ttl(self, key: str) -> Optional[int]:
        """
        Get remaining TTL for a key.

        Args:
            key: Cache key

        Returns:
            TTL in seconds, None if key doesn't exist or has no TTL
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            ttl = await self.redis_client.ttl(key)
            if ttl == -2:  # Key doesn't exist
                return None
            elif ttl == -1:  # Key exists but has no TTL
                return None
            else:
                return ttl

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Error getting TTL for key {key}: {e}")
            return None

    async def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with statistics
        """
        if not self.redis_client:
            raise ConnectionError("Redis client not connected")

        try:
            # Get Redis info
            info = await self.redis_client.info()

            stats = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "connection": {
                    "host": self.host,
                    "port": self.port,
                    "db": self.db,
                    "connected_clients": info.get("connected_clients", 0),
                },
                "memory": {
                    "used_memory": info.get("used_memory", 0),
                    "maxmemory": info.get("maxmemory", 0),
                    "memory_fragmentation_ratio": info.get("mem_fragmentation_ratio", 0),
                },
                "operations": self.stats.copy(),
                "hit_rate": (
                    self.stats["hits"] / (self.stats["hits"] + self.stats["misses"])
                    if (self.stats["hits"] + self.stats["misses"]) > 0
                    else 0
                ),
            }

            return stats

        except Exception as e:
            print(f"Error getting Redis stats: {e}")
            return {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "error": str(e),
                "operations": self.stats,
            }

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on Redis connection.

        Returns:
            Health check results
        """
        if not self.redis_client:
            return {"status": "disconnected", "timestamp": datetime.now(timezone.utc).isoformat()}

        try:
            # Ping Redis
            latency_start = datetime.now(timezone.utc)
            await self.redis_client.ping()
            latency = (datetime.now(timezone.utc) - latency_start).total_seconds() * 1000

            # Get basic info
            info = await self.redis_client.info("stats")

            return {
                "status": "healthy",
                "latency_ms": latency,
                "connected": True,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "ops_per_sec": info.get("instantaneous_ops_per_sec", 0),
            }

        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "connected": False,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
