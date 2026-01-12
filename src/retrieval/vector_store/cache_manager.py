# Vector store cache manager
"""
Cache manager for embeddings and search results.
Supports Redis, in-memory, and distributed caching.
"""

import pickle
import hashlib
import json
from typing import Any, Optional, Union, List, Dict
from abc import ABC, abstractmethod
import time
from datetime import datetime, timedelta
import logging
from functools import wraps

logger = logging.getLogger(__name__)


class CacheManager(ABC):
    """Abstract cache manager"""

    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        pass

    @abstractmethod
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in cache with optional TTL"""
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete value from cache"""
        pass

    @abstractmethod
    def clear(self) -> bool:
        """Clear all cache entries"""
        pass

    @abstractmethod
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        pass

    def generate_key(self, *args, **kwargs) -> str:
        """Generate cache key from arguments"""
        # Create string representation
        key_parts = []

        for arg in args:
            if isinstance(arg, (str, int, float, bool)):
                key_parts.append(str(arg))
            else:
                key_parts.append(hashlib.md5(pickle.dumps(arg)).hexdigest())

        for k, v in sorted(kwargs.items()):
            key_parts.append(f"{k}:{v}")

        key_string = "|".join(key_parts)
        return hashlib.md5(key_string.encode()).hexdigest()


class RedisCacheManager(CacheManager):
    """Redis-based cache manager"""

    def __init__(
        self,
        host: str = "localhost",
        port: int = 6379,
        password: Optional[str] = None,
        db: int = 0,
        prefix: str = "vectrabank:",
    ):
        try:
            import redis

            self.redis = redis.Redis(
                host=host,
                port=port,
                password=password,
                db=db,
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            # Test connection
            self.redis.ping()

            self.prefix = prefix
            self.hits = 0
            self.misses = 0
            self.sets = 0

            logger.info(f"Redis cache manager initialized: {host}:{port}/{db}")

        except ImportError:
            logger.error("Redis not installed. Install with: pip install redis")
            raise
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            raise

    def get(self, key: str) -> Optional[Any]:
        """Get value from Redis"""
        full_key = f"{self.prefix}{key}"

        try:
            data = self.redis.get(full_key)
            if data:
                self.hits += 1
                return pickle.loads(data)
            else:
                self.misses += 1
                return None
        except Exception as e:
            logger.error(f"Error getting key {key} from Redis: {e}")
            self.misses += 1
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in Redis"""
        full_key = f"{self.prefix}{key}"

        try:
            data = pickle.dumps(value)
            if ttl:
                self.redis.setex(full_key, ttl, data)
            else:
                self.redis.set(full_key, data)

            self.sets += 1
            return True
        except Exception as e:
            logger.error(f"Error setting key {key} in Redis: {e}")
            return False

    def delete(self, key: str) -> bool:
        """Delete value from Redis"""
        full_key = f"{self.prefix}{key}"

        try:
            return bool(self.redis.delete(full_key))
        except Exception as e:
            logger.error(f"Error deleting key {key} from Redis: {e}")
            return False

    def clear(self) -> bool:
        """Clear all cache entries with prefix"""
        try:
            keys = self.redis.keys(f"{self.prefix}*")
            if keys:
                self.redis.delete(*keys)
            return True
        except Exception as e:
            logger.error(f"Error clearing Redis cache: {e}")
            return False

    def get_stats(self) -> Dict[str, Any]:
        """Get Redis cache statistics"""
        try:
            info = self.redis.info()
            keys_count = len(self.redis.keys(f"{self.prefix}*"))

            return {
                "hits": self.hits,
                "misses": self.misses,
                "sets": self.sets,
                "hit_rate": (
                    self.hits / (self.hits + self.misses) if (self.hits + self.misses) > 0 else 0
                ),
                "keys_count": keys_count,
                "redis_used_memory": info.get("used_memory_human", "N/A"),
                "redis_connections": info.get("connected_clients", 0),
                "redis_uptime": info.get("uptime_in_seconds", 0),
            }
        except Exception as e:
            logger.error(f"Error getting Redis stats: {e}")
            return {"hits": self.hits, "misses": self.misses, "sets": self.sets, "error": str(e)}


class LRUCacheManager(CacheManager):
    """In-memory LRU cache manager"""

    def __init__(self, max_size: int = 10000, default_ttl: int = 3600):
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.cache = {}
        self.access_times = {}
        self.hits = 0
        self.misses = 0
        self.sets = 0

        logger.info(f"LRU cache manager initialized with max_size={max_size}")

    def get(self, key: str) -> Optional[Any]:
        """Get value from LRU cache"""
        if key in self.cache:
            entry = self.cache[key]

            # Check if expired
            if entry["expires_at"] and time.time() > entry["expires_at"]:
                del self.cache[key]
                del self.access_times[key]
                self.misses += 1
                return None

            # Update access time
            self.access_times[key] = time.time()
            self.hits += 1
            return entry["value"]
        else:
            self.misses += 1
            return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in LRU cache"""
        # Evict if needed
        if len(self.cache) >= self.max_size and key not in self.cache:
            self._evict_oldest()

        # Calculate expiration
        expires_at = None
        if ttl is not None:
            expires_at = time.time() + ttl
        elif self.default_ttl:
            expires_at = time.time() + self.default_ttl

        # Store value
        self.cache[key] = {"value": value, "expires_at": expires_at, "created_at": time.time()}
        self.access_times[key] = time.time()
        self.sets += 1

        return True

    def delete(self, key: str) -> bool:
        """Delete value from cache"""
        if key in self.cache:
            del self.cache[key]
            del self.access_times[key]
            return True
        return False

    def clear(self) -> bool:
        """Clear all cache entries"""
        self.cache.clear()
        self.access_times.clear()
        return True

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        current_time = time.time()
        expired_count = 0

        # Count expired entries
        for key, entry in self.cache.items():
            if entry["expires_at"] and current_time > entry["expires_at"]:
                expired_count += 1

        return {
            "hits": self.hits,
            "misses": self.misses,
            "sets": self.sets,
            "hit_rate": (
                self.hits / (self.hits + self.misses) if (self.hits + self.misses) > 0 else 0
            ),
            "current_size": len(self.cache),
            "max_size": self.max_size,
            "expired_entries": expired_count,
            "memory_usage": self._estimate_memory_usage(),
        }

    def _evict_oldest(self) -> None:
        """Evict the least recently used entry"""
        if not self.access_times:
            return

        # Find oldest accessed key
        oldest_key = min(self.access_times, key=self.access_times.get)

        # Remove from both dictionaries
        if oldest_key in self.cache:
            del self.cache[oldest_key]
        if oldest_key in self.access_times:
            del self.access_times[oldest_key]

    def _estimate_memory_usage(self) -> str:
        """Estimate memory usage of cache"""
        import sys

        total_size = 0

        for key, value in self.cache.items():
            total_size += sys.getsizeof(key)
            total_size += sys.getsizeof(value)

        # Convert to human readable format
        for unit in ["B", "KB", "MB", "GB"]:
            if total_size < 1024.0:
                return f"{total_size:.2f} {unit}"
            total_size /= 1024.0

        return f"{total_size:.2f} TB"


class MultiLevelCache(CacheManager):
    """Multi-level cache with L1 (memory) and L2 (Redis)"""

    def __init__(self, l1_cache: LRUCacheManager, l2_cache: RedisCacheManager):
        self.l1 = l1_cache
        self.l2 = l2_cache

        logger.info("Multi-level cache initialized")

    def get(self, key: str) -> Optional[Any]:
        """Get value from multi-level cache"""
        # Try L1 first
        value = self.l1.get(key)
        if value is not None:
            return value

        # Try L2
        value = self.l2.get(key)
        if value is not None:
            # Store in L1 for future access
            self.l1.set(key, value)
            return value

        return None

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        """Set value in both cache levels"""
        success_l1 = self.l1.set(key, value, ttl)
        success_l2 = self.l2.set(key, value, ttl)

        return success_l1 and success_l2

    def delete(self, key: str) -> bool:
        """Delete value from both cache levels"""
        success_l1 = self.l1.delete(key)
        success_l2 = self.l2.delete(key)

        return success_l1 or success_l2

    def clear(self) -> bool:
        """Clear both cache levels"""
        success_l1 = self.l1.clear()
        success_l2 = self.l2.clear()

        return success_l1 and success_l2

    def get_stats(self) -> Dict[str, Any]:
        """Get combined cache statistics"""
        l1_stats = self.l1.get_stats()
        l2_stats = self.l2.get_stats()

        return {
            "l1_cache": l1_stats,
            "l2_cache": l2_stats,
            "combined_hit_rate": self._calculate_combined_hit_rate(l1_stats, l2_stats),
        }

    def _calculate_combined_hit_rate(self, l1_stats: Dict, l2_stats: Dict) -> float:
        """Calculate combined hit rate"""
        l1_hits = l1_stats.get("hits", 0)
        l1_misses = l1_stats.get("misses", 0)
        l2_hits = l2_stats.get("hits", 0)

        total_accesses = l1_hits + l1_misses
        if total_accesses == 0:
            return 0.0

        # L1 hits are immediate, L2 hits come after L1 misses
        combined_hits = l1_hits + l2_hits
        return combined_hits / total_accesses


def cache_result(ttl: int = 3600, cache_manager: CacheManager = None):
    """
    Decorator to cache function results

    Args:
        ttl: Time to live in seconds
        cache_manager: Cache manager instance
    """

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if cache_manager is None:
                # Use default cache manager
                cache = LRUCacheManager()
            else:
                cache = cache_manager

            # Generate cache key
            key = cache.generate_key(func.__name__, *args, **kwargs)

            # Try to get from cache
            cached_result = cache.get(key)
            if cached_result is not None:
                logger.debug(f"Cache hit for {func.__name__}")
                return cached_result

            # Execute function
            logger.debug(f"Cache miss for {func.__name__}")
            result = func(*args, **kwargs)

            # Cache result
            cache.set(key, result, ttl)

            return result

        return wrapper

    return decorator
