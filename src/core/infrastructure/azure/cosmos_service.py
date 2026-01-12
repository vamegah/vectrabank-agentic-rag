# Cosmos DB Service
"""Cosmos DB service for state and conversation persistence"""
import os
from typing import Dict, Any, Optional, List
from azure.cosmos.aio import CosmosClient
from azure.cosmos import PartitionKey
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


class CosmosDBService:
    """Service for Cosmos DB operations"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        endpoint = config.get("endpoint") if config else os.getenv("COSMOS_DB_ENDPOINT")
        key = config.get("key") if config else os.getenv("COSMOS_DB_KEY")
        database_name = config.get("database") if config else os.getenv("COSMOS_DB_DATABASE_NAME", "VectraBank")
        
        self.client = CosmosClient(endpoint, key)
        self.database_name = database_name
        self.database = None
        self.containers = {}
        
        logger.info(f"Cosmos DB Service initialized: {database_name}")
    
    async def initialize(self):
        """Initialize database and containers"""
        self.database = await self.client.create_database_if_not_exists(id=self.database_name)
        
        # Create containers
        await self._create_container("agent_states", "/agent_id")
        await self._create_container("conversations", "/conversation_id")
        await self._create_container("workflow_states", "/workflow_id")
        
        logger.info("Cosmos DB containers initialized")
    
    async def _create_container(self, container_name: str, partition_key: str):
        """Create container if not exists"""
        container = await self.database.create_container_if_not_exists(
            id=container_name,
            partition_key=PartitionKey(path=partition_key)
        )
        self.containers[container_name] = container
    
    async def save_agent_state(self, agent_id: str, state: Dict[str, Any]) -> bool:
        """Save agent state"""
        try:
            container = self.containers["agent_states"]
            document = {
                "id": f"{agent_id}_{datetime.now(timezone.utc).timestamp()}",
                "agent_id": agent_id,
                "state": state,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            await container.upsert_item(document)
            return True
        except Exception as e:
            logger.error(f"Error saving agent state: {e}")
            return False
    
    async def get_agent_state(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get latest agent state"""
        try:
            container = self.containers["agent_states"]
            query = f"SELECT * FROM c WHERE c.agent_id = '{agent_id}' ORDER BY c.timestamp DESC OFFSET 0 LIMIT 1"
            items = container.query_items(query=query, enable_cross_partition_query=True)
            
            async for item in items:
                return item.get("state")
            return None
        except Exception as e:
            logger.error(f"Error getting agent state: {e}")
            return None
    
    async def save_conversation(self, conversation_id: str, conversation: Dict[str, Any]) -> bool:
        """Save conversation"""
        try:
            container = self.containers["conversations"]
            document = {
                "id": conversation_id,
                "conversation_id": conversation_id,
                "messages": conversation.get("messages", []),
                "user_id": conversation.get("user_id"),
                "metadata": conversation.get("metadata", {}),
                "created_at": conversation.get("created_at", datetime.now(timezone.utc).isoformat()),
                "updated_at": datetime.now(timezone.utc).isoformat()
            }
            await container.upsert_item(document)
            return True
        except Exception as e:
            logger.error(f"Error saving conversation: {e}")
            return False
    
    async def get_conversation(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation by ID"""
        try:
            container = self.containers["conversations"]
            item = await container.read_item(item=conversation_id, partition_key=conversation_id)
            return item
        except Exception as e:
            logger.error(f"Error getting conversation: {e}")
            return None
    
    async def delete_conversation(self, conversation_id: str) -> bool:
        """Delete conversation"""
        try:
            container = self.containers["conversations"]
            await container.delete_item(item=conversation_id, partition_key=conversation_id)
            return True
        except Exception as e:
            logger.error(f"Error deleting conversation: {e}")
            return False
    
    async def save_workflow_state(self, workflow_id: str, state: Dict[str, Any]) -> bool:
        """Save workflow state"""
        try:
            container = self.containers["workflow_states"]
            document = {
                "id": workflow_id,
                "workflow_id": workflow_id,
                "state": state,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            await container.upsert_item(document)
            return True
        except Exception as e:
            logger.error(f"Error saving workflow state: {e}")
            return False
    
    async def close(self):
        """Close client connection"""
        await self.client.close()
