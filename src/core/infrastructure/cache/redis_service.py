# Redis Cache Service
"""Redis cache service for fast data access"""
import os
import json
from typing import Any, Optional
import redis.asyncio as redis
import logging

logger = logging.getLogger(__name__)


class RedisCacheService:
    """Service for Redis caching operations"""
    
    def __init__(self, config: Optional[dict] = None):
        host = config.get("host") if config else os.getenv("REDIS_HOST", "localhost")
        port = int(config.get("port") if config else os.getenv("REDIS_PORT", 6379))
        password = config.get("password") if config else os.getenv("REDIS_PASSWORD")
        ssl = config.get("ssl") if config else os.getenv("REDIS_SSL", "False").lower() == "true"
        
        self.client = redis.Redis(
            host=host,
            port=port,
            password=password if password else None,
            ssl=ssl,
            decode_responses=True
        )
        
        logger.info(f"Redis Cache Service initialized: {host}:{port}")
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        try:
            value = await self.client.get(key)
            return json.loads(value) if value else None
        except Exception as e:
            logger.error(f"Redis get error: {e}")
            return None
    
    async def set(self, key: str, value: Any, ttl: int = 300) -> bool:
        """Set value in cache with TTL (seconds)"""
        try:
            await self.client.setex(key, ttl, json.dumps(value))
            return True
        except Exception as e:
            logger.error(f"Redis set error: {e}")
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache"""
        try:
            await self.client.delete(key)
            return True
        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists"""
        try:
            return await self.client.exists(key) > 0
        except Exception as e:
            logger.error(f"Redis exists error: {e}")
            return False
    
    async def get_agent_state(self, agent_id: str) -> Optional[dict]:
        """Get cached agent state"""
        return await self.get(f"agent_state:{agent_id}")
    
    async def set_agent_state(self, agent_id: str, state: dict, ttl: int = 300) -> bool:
        """Cache agent state"""
        return await self.set(f"agent_state:{agent_id}", state, ttl)
    
    async def get_conversation(self, conversation_id: str) -> Optional[dict]:
        """Get cached conversation"""
        return await self.get(f"conversation:{conversation_id}")
    
    async def set_conversation(self, conversation_id: str, conversation: dict, ttl: int = 600) -> bool:
        """Cache conversation"""
        return await self.set(f"conversation:{conversation_id}", conversation, ttl)
    
    async def close(self):
        """Close Redis connection"""
        await self.client.close()
