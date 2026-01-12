# Distributed cache implementation
"""
Distributed cache implementation with fallback strategies.
Combines multiple cache layers (memory, Redis, etc.).
"""

from typing import Any, Optional, Dict, List
from uuid import UUID
from datetime import datetime, timedelta, timezone
import asyncio

from .redis_client import RedisCacheClient


class CacheLayer:
    """Base class for cache layers"""

    def __init__(self, name: str, priority: int):
        self.name = name
        self.priority = priority  # Lower number = higher priority
        self.is_healthy = True
        self.stats = {"hits": 0, "misses": 0, "sets": 0, "errors": 0}

    async def get(self, key: str) -> Optional[Any]:
        raise NotImplementedError

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        raise NotImplementedError

    async def delete(self, key: str) -> bool:
        raise NotImplementedError

    async def exists(self, key: str) -> bool:
        raise NotImplementedError

    async def health_check(self) -> bool:
        raise NotImplementedError


class MemoryCacheLayer(CacheLayer):
    """In-memory cache layer using dictionary"""

    def __init__(self, name: str = "memory", max_size: int = 10000):
        super().__init__(name, priority=1)  # Highest priority
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.max_size = max_size
        self.access_times: Dict[str, datetime] = {}

    async def get(self, key: str) -> Optional[Any]:
        try:
            if key in self.cache:
                entry = self.cache[key]

                # Check if expired
                if entry["expires_at"] and datetime.now(timezone.utc) > entry["expires_at"]:
                    del self.cache[key]
                    del self.access_times[key]
                    self.stats["misses"] += 1
                    return None

                # Update access time (LRU)
                self.access_times[key] = datetime.now(timezone.utc)
                self.stats["hits"] += 1
                return entry["value"]

            self.stats["misses"] += 1
            return None

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Memory cache error for key {key}: {e}")
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        try:
            # Check if we need to evict entries
            if len(self.cache) >= self.max_size:
                await self._evict_oldest()

            # Calculate expiry
            expires_at = None
            if ttl:
                expires_at = datetime.now(timezone.utc) + timedelta(seconds=ttl)

            # Store value
            self.cache[key] = {
                "value": value,
                "expires_at": expires_at,
                "stored_at": datetime.now(timezone.utc),
            }

            # Update access time
            self.access_times[key] = datetime.now(timezone.utc)

            self.stats["sets"] += 1
            return True

        except Exception as e:
            self.stats["errors"] += 1
            print(f"Memory cache set error for key {key}: {e}")
            return False

    async def _evict_oldest(self, count: int = 1):
        """Evict oldest accessed entries"""
        if not self.access_times:
            return

        # Sort by access time
        sorted_keys = sorted(self.access_times.items(), key=lambda x: x[1])

        for key, _ in sorted_keys[:count]:
            if key in self.cache:
                del self.cache[key]
            if key in self.access_times:
                del self.access_times[key]

    async def delete(self, key: str) -> bool:
        try:
            if key in self.cache:
                del self.cache[key]
            if key in self.access_times:
                del self.access_times[key]
            return True
        except Exception as e:
            self.stats["errors"] += 1
            return False

    async def exists(self, key: str) -> bool:
        if key not in self.cache:
            return False

        entry = self.cache[key]
        if entry["expires_at"] and datetime.now(timezone.utc) > entry["expires_at"]:
            await self.delete(key)
            return False

        return True

    async def health_check(self) -> bool:
        self.is_healthy = True
        return True

    async def clear(self):
        """Clear all cache entries"""
        self.cache.clear()
        self.access_times.clear()


class RedisCacheLayer(CacheLayer):
    """Redis cache layer wrapper"""

    def __init__(
        self,
        name: str = "redis",
        host: str = "localhost",
        port: int = 6379,
        password: Optional[str] = None,
        db: int = 0,
    ):
        super().__init__(name, priority=2)  # Medium priority
        self.redis_client = RedisCacheClient(host, port, password, db)

    async def initialize(self):
        """Initialize Redis connection"""
        await self.redis_client.connect()

    async def get(self, key: str) -> Optional[Any]:
        try:
            value = await self.redis_client.get(key)
            if value is not None:
                self.stats["hits"] += 1
            else:
                self.stats["misses"] += 1
            return value
        except Exception as e:
            self.stats["errors"] += 1
            self.is_healthy = False
            return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        try:
            success = await self.redis_client.set(key, value, ttl)
            if success:
                self.stats["sets"] += 1
            return success
        except Exception as e:
            self.stats["errors"] += 1
            self.is_healthy = False
            return False

    async def delete(self, key: str) -> bool:
        try:
            return await self.redis_client.delete(key)
        except Exception as e:
            self.stats["errors"] += 1
            self.is_healthy = False
            return False

    async def exists(self, key: str) -> bool:
        try:
            return await self.redis_client.exists(key)
        except Exception as e:
            self.stats["errors"] += 1
            self.is_healthy = False
            return False

    async def health_check(self) -> bool:
        try:
            health = await self.redis_client.health_check()
            self.is_healthy = health.get("status") == "healthy"
            return self.is_healthy
        except Exception:
            self.is_healthy = False
            return False


class DistributedCache:
    """
    Distributed cache with multiple layers and fallback strategies.
    Implements read-through, write-through, and write-behind patterns.
    """

    def __init__(self):
        self.layers: List[CacheLayer] = []
        self.write_through = True  # Write to all layers
        self.read_through = True  # Populate higher layers on miss
        self.stats = {"total_hits": 0, "total_misses": 0, "layer_hits": {}, "fallbacks": 0}

    def add_layer(self, layer: CacheLayer):
        """Add a cache layer"""
        self.layers.append(layer)
        self.layers.sort(key=lambda x: x.priority)
        self.stats["layer_hits"][layer.name] = 0

    async def initialize(self):
        """Initialize all cache layers"""
        for layer in self.layers:
            if hasattr(layer, "initialize"):
                await layer.initialize()

    async def get(self, key: str, use_fallback: bool = True) -> Optional[Any]:
        """
        Get value from cache, trying layers in priority order.

        Args:
            key: Cache key
            use_fallback: Whether to use fallback to lower layers

        Returns:
            Cached value if found
        """
        # Try each layer in priority order
        for i, layer in enumerate(self.layers):
            if not layer.is_healthy:
                continue

            try:
                value = await layer.get(key)

                if value is not None:
                    self.stats["total_hits"] += 1
                    self.stats["layer_hits"][layer.name] += 1

                    # Populate higher priority layers (read-through)
                    if self.read_through and i > 0:
                        await self._populate_higher_layers(key, value, i)

                    return value

            except Exception as e:
                print(f"Error reading from layer {layer.name}: {e}")
                layer.is_healthy = False

        # Value not found in any layer
        self.stats["total_misses"] += 1

        # Try fallback strategy if enabled
        if use_fallback:
            return await self._fallback_get(key)

        return None

    async def _populate_higher_layers(self, key: str, value: Any, source_layer_idx: int):
        """Populate value in higher priority cache layers"""
        for i in range(source_layer_idx):
            layer = self.layers[i]
            if layer.is_healthy:
                try:
                    # Use TTL from source layer if available
                    await layer.set(key, value)
                except Exception as e:
                    print(f"Error populating layer {layer.name}: {e}")

    async def _fallback_get(self, key: str) -> Optional[Any]:
        """
        Fallback strategy for cache misses.
        Override this method for custom fallback logic.
        """
        # In a real implementation, this might:
        # 1. Query a database
        # 2. Call an external service
        # 3. Use a default value

        self.stats["fallbacks"] += 1
        return None

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """
        Set value in cache layers.

        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds

        Returns:
            True if set in at least one layer
        """
        success = False

        if self.write_through:
            # Write to all layers
            for layer in self.layers:
                if layer.is_healthy:
                    try:
                        if await layer.set(key, value, ttl):
                            success = True
                    except Exception as e:
                        print(f"Error writing to layer {layer.name}: {e}")
                        layer.is_healthy = False
        else:
            # Write to highest priority healthy layer only
            for layer in self.layers:
                if layer.is_healthy:
                    try:
                        if await layer.set(key, value, ttl):
                            success = True
                            break
                    except Exception as e:
                        print(f"Error writing to layer {layer.name}: {e}")
                        layer.is_healthy = False

        return success

    async def delete(self, key: str) -> bool:
        """
        Delete value from all cache layers.

        Args:
            key: Cache key

        Returns:
            True if deleted from at least one layer
        """
        success = False

        for layer in self.layers:
            if layer.is_healthy:
                try:
                    if await layer.delete(key):
                        success = True
                except Exception as e:
                    print(f"Error deleting from layer {layer.name}: {e}")
                    layer.is_healthy = False

        return success

    async def exists(self, key: str) -> bool:
        """
        Check if key exists in any cache layer.

        Args:
            key: Cache key

        Returns:
            True if key exists in any layer
        """
        for layer in self.layers:
            if layer.is_healthy:
                try:
                    if await layer.exists(key):
                        return True
                except Exception as e:
                    print(f"Error checking existence in layer {layer.name}: {e}")
                    layer.is_healthy = False

        return False

    async def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """
        Get multiple values from cache.

        Args:
            keys: List of cache keys

        Returns:
            Dictionary of key-value pairs
        """
        results = {}
        remaining_keys = set(keys)

        # Try each layer
        for layer in self.layers:
            if not layer.is_healthy or not remaining_keys:
                break

            try:
                # Get available keys from this layer
                layer_results = {}
                for key in list(remaining_keys):
                    value = await layer.get(key)
                    if value is not None:
                        layer_results[key] = value
                        remaining_keys.remove(key)

                # Add to results
                results.update(layer_results)

                # Update statistics
                self.stats["total_hits"] += len(layer_results)
                self.stats["layer_hits"][layer.name] += len(layer_results)

            except Exception as e:
                print(f"Error getting many from layer {layer.name}: {e}")
                layer.is_healthy = False

        # Handle remaining keys with fallback
        if remaining_keys:
            fallback_results = await self._fallback_get_many(list(remaining_keys))
            results.update(fallback_results)
            self.stats["fallbacks"] += len(fallback_results)
            self.stats["total_misses"] += len(remaining_keys) - len(fallback_results)

        return results

    async def _fallback_get_many(self, keys: List[str]) -> Dict[str, Any]:
        """Fallback for getting multiple values"""
        # Implement custom fallback logic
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
        success = True

        if self.write_through:
            # Write to all layers
            for layer in self.layers:
                if layer.is_healthy:
                    try:
                        if not await self._layer_set_many(layer, data, ttl):
                            success = False
                    except Exception as e:
                        print(f"Error setting many in layer {layer.name}: {e}")
                        layer.is_healthy = False
                        success = False
        else:
            # Write to highest priority healthy layer only
            for layer in self.layers:
                if layer.is_healthy:
                    try:
                        if await self._layer_set_many(layer, data, ttl):
                            break
                        else:
                            success = False
                    except Exception as e:
                        print(f"Error setting many in layer {layer.name}: {e}")
                        layer.is_healthy = False
                        success = False

        return success

    async def _layer_set_many(
        self, layer: CacheLayer, data: Dict[str, Any], ttl: Optional[int]
    ) -> bool:
        """Set many values in a specific layer"""
        if hasattr(layer, "set_many"):
            return await layer.set_many(data, ttl)
        else:
            # Fallback to individual sets
            success = True
            for key, value in data.items():
                if not await layer.set(key, value, ttl):
                    success = False
            return success

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on all cache layers.

        Returns:
            Health status dictionary
        """
        health_status = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "layers": {},
            "overall": "healthy",
        }

        unhealthy_layers = 0

        for layer in self.layers:
            try:
                is_healthy = await layer.health_check()
                health_status["layers"][layer.name] = {
                    "healthy": is_healthy,
                    "priority": layer.priority,
                    "stats": layer.stats,
                }

                if not is_healthy:
                    unhealthy_layers += 1

            except Exception as e:
                health_status["layers"][layer.name] = {
                    "healthy": False,
                    "error": str(e),
                    "priority": layer.priority,
                }
                unhealthy_layers += 1

        # Determine overall health
        if unhealthy_layers == len(self.layers):
            health_status["overall"] = "unhealthy"
        elif unhealthy_layers > 0:
            health_status["overall"] = "degraded"

        # Add statistics
        health_status["statistics"] = {
            "total_hits": self.stats["total_hits"],
            "total_misses": self.stats["total_misses"],
            "hit_rate": (
                self.stats["total_hits"] / (self.stats["total_hits"] + self.stats["total_misses"])
                if (self.stats["total_hits"] + self.stats["total_misses"]) > 0
                else 0
            ),
            "fallbacks": self.stats["fallbacks"],
            "layer_hits": self.stats["layer_hits"],
        }

        return health_status

    async def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive cache statistics"""
        stats = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "layers": len(self.layers),
            "operations": self.stats.copy(),
            "layer_details": {},
        }

        for layer in self.layers:
            stats["layer_details"][layer.name] = {
                "priority": layer.priority,
                "healthy": layer.is_healthy,
                "stats": layer.stats.copy(),
            }

        return stats

    async def cleanup(self):
        """Clean up cache resources"""
        for layer in self.layers:
            if hasattr(layer, "cleanup"):
                await layer.cleanup()
