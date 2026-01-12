# State coordinator
"""
State Coordinator - Manages shared state across multiple agents in workflows
"""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set
from uuid import uuid4

from azure.cosmos.aio import CosmosClient
from azure.cosmos import PartitionKey
import redis.asyncio as redis

from agents.specialized.orchestration.coordinator_agent import WorkflowState

from ...core.domain.value_objects.agent_state import AgentState

logger = logging.getLogger(__name__)


class SharedStateManager:
    """Manages shared state across multiple agents"""

    def __init__(
        self,
        cosmos_client: Optional[CosmosClient] = None,
        redis_client: Optional[redis.Redis] = None,
        cosmos_database_name: str = "vectrabank",
        cosmos_container_name: str = "agent_states",
    ):
        """Initialize state manager with storage backends"""
        self.cosmos_client = cosmos_client
        self.redis_client = redis_client
        self.cosmos_database_name = cosmos_database_name
        self.cosmos_container_name = cosmos_container_name
        self.cosmos_container = None
        self.state_locks: Dict[str, asyncio.Lock] = {}

        # In-memory cache for fast access
        self.local_cache: Dict[str, Dict[str, Any]] = {}
        self.cache_ttl = timedelta(minutes=5)

    async def initialize(self) -> None:
        """Initialize state manager resources"""
        if self.cosmos_client:
            # Create database and container if they don't exist
            database = await self.cosmos_client.create_database_if_not_exists(
                id=self.cosmos_database_name
            )
            self.cosmos_container = await database.create_container_if_not_exists(
                id=self.cosmos_container_name, partition_key=PartitionKey(path="/partition_key")
            )
            logger.info("Cosmos DB state container initialized")

    async def get_agent_state(self, agent_id: str) -> AgentState:
        """Get current state for an agent"""
        # Try local cache first
        cached_state = self.local_cache.get(agent_id)
        if cached_state and self._is_cache_valid(cached_state):
            return AgentState(**cached_state["state"])

        # Try Redis cache
        if self.redis_client:
            try:
                redis_data = await self.redis_client.get(f"agent_state:{agent_id}")
                if redis_data:
                    state_data = json.loads(redis_data)
                    self.local_cache[agent_id] = state_data
                    return AgentState(**state_data["state"])
            except Exception as e:
                logger.warning(f"Redis cache read failed: {e}")

        # Fall back to Cosmos DB
        if self.cosmos_container:
            try:
                query = "SELECT * FROM c WHERE c.agent_id = @agent_id"
                parameters = [{"name": "@agent_id", "value": agent_id}]

                items = self.cosmos_container.query_items(
                    query=query, parameters=parameters, max_item_count=1
                )

                async for item in items:
                    self.local_cache[agent_id] = item
                    return AgentState(**item["state"])
            except Exception as e:
                logger.error(f"Cosmos DB query failed: {e}")

        # Return empty state if not found
        return AgentState(agent_id=agent_id)

    async def update_agent_state(
        self, agent_id: str, state_updates: Dict[str, Any], merge: bool = True
    ) -> AgentState:
        """Update agent state with new values"""
        lock = self._get_state_lock(agent_id)

        async with lock:
            # Get current state
            current_state = await self.get_agent_state(agent_id)

            # Apply updates
            if merge:
                updated_state = current_state.model_copy(update=state_updates)
            else:
                updated_state = AgentState(agent_id=agent_id, **state_updates)

            # Update timestamp
            updated_state.last_updated = datetime.now(timezone.utc)
            updated_state.version += 1

            # Persist to all storage layers
            await self._persist_agent_state(agent_id, updated_state)

            return updated_state

    async def get_workflow_state(self, workflow_id: str) -> WorkflowState:
        """Get state for a workflow"""
        # Generate partition key
        partition_key = f"workflow_{workflow_id}"

        if self.redis_client:
            try:
                redis_data = await self.redis_client.get(f"workflow_state:{workflow_id}")
                if redis_data:
                    state_data = json.loads(redis_data)
                    return WorkflowState(**state_data)
            except Exception as e:
                logger.warning(f"Redis cache read failed: {e}")

        # Query from Cosmos DB
        if self.cosmos_container:
            try:
                query = """
                SELECT * FROM c 
                WHERE c.partition_key = @partition_key 
                AND c.type = 'workflow_state'
                """
                parameters = [{"name": "@partition_key", "value": partition_key}]

                items = self.cosmos_container.query_items(
                    query=query, parameters=parameters, max_item_count=1
                )

                async for item in items:
                    return WorkflowState(**item["state"])
            except Exception as e:
                logger.error(f"Cosmos DB query failed: {e}")

        # Return empty workflow state
        return WorkflowState(workflow_id=workflow_id)

    async def update_workflow_state(
        self, workflow_id: str, state_updates: Dict[str, Any]
    ) -> WorkflowState:
        """Update workflow state"""
        partition_key = f"workflow_{workflow_id}"

        lock = self._get_state_lock(workflow_id)

        async with lock:
            # Get current state
            current_state = await self.get_workflow_state(workflow_id)

            # Apply updates
            updated_state = current_state.model_copy(update=state_updates)
            updated_state.last_updated = datetime.now(timezone.utc)
            updated_state.version += 1

            # Persist state
            state_document = {
                "id": str(uuid4()),
                "partition_key": partition_key,
                "type": "workflow_state",
                "workflow_id": workflow_id,
                "state": updated_state.model_dump(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            if self.cosmos_container:
                await self.cosmos_container.upsert_item(state_document)

            # Update cache
            if self.redis_client:
                await self.redis_client.setex(
                    f"workflow_state:{workflow_id}",
                    300,  # 5 minutes TTL
                    json.dumps(updated_state.model_dump()),
                )

            return updated_state

    async def get_shared_context(
        self, context_key: str, agent_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get shared context between multiple agents"""
        if not agent_ids:
            # Get all agents that have this context key
            if self.redis_client:
                try:
                    context_data = await self.redis_client.hgetall(f"shared_context:{context_key}")
                    if context_data:
                        return {k.decode(): json.loads(v.decode()) for k, v in context_data.items()}
                except Exception as e:
                    logger.warning(f"Redis shared context read failed: {e}")

            # Fall back to Cosmos DB
            if self.cosmos_container:
                try:
                    query = """
                    SELECT * FROM c 
                    WHERE c.type = 'shared_context' 
                    AND c.context_key = @context_key
                    """
                    parameters = [{"name": "@context_key", "value": context_key}]

                    items = self.cosmos_container.query_items(query=query, parameters=parameters)

                    context = {}
                    async for item in items:
                        agent_id = item["agent_id"]
                        context[agent_id] = item["context_value"]

                    return context
                except Exception as e:
                    logger.error(f"Cosmos DB shared context query failed: {e}")

        else:
            # Get context for specific agents
            context = {}
            for agent_id in agent_ids:
                state = await self.get_agent_state(agent_id)
                if context_key in state.context:
                    context[agent_id] = state.context[context_key]

            return context

        return {}

    async def update_shared_context(
        self, context_key: str, agent_id: str, context_value: Any
    ) -> None:
        """Update shared context for an agent"""
        # Update agent's local context
        await self.update_agent_state(agent_id, {"context": {context_key: context_value}})

        # Update shared storage
        if self.redis_client:
            await self.redis_client.hset(
                f"shared_context:{context_key}", agent_id, json.dumps(context_value)
            )
            await self.redis_client.expire(f"shared_context:{context_key}", 3600)

        if self.cosmos_container:
            document = {
                "id": str(uuid4()),
                "partition_key": f"context_{context_key}",
                "type": "shared_context",
                "context_key": context_key,
                "agent_id": agent_id,
                "context_value": context_value,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            await self.cosmos_container.upsert_item(document)

    async def create_state_snapshot(
        self, snapshot_name: str, agent_ids: Optional[List[str]] = None
    ) -> str:
        """Create a snapshot of current state"""
        snapshot_id = str(uuid4())
        snapshot_data = {
            "snapshot_id": snapshot_id,
            "name": snapshot_name,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "agent_states": {},
            "workflow_states": {},
        }

        # Collect agent states
        if agent_ids:
            for agent_id in agent_ids:
                state = await self.get_agent_state(agent_id)
                snapshot_data["agent_states"][agent_id] = state.model_dump()

        # Store snapshot
        if self.cosmos_container:
            snapshot_document = {
                "id": snapshot_id,
                "partition_key": "snapshots",
                "type": "state_snapshot",
                **snapshot_data,
            }
            await self.cosmos_container.upsert_item(snapshot_document)

        return snapshot_id

    async def restore_state_snapshot(self, snapshot_id: str) -> bool:
        """Restore state from a snapshot"""
        if not self.cosmos_container:
            return False

        try:
            # Get snapshot
            query = """
            SELECT * FROM c 
            WHERE c.id = @snapshot_id 
            AND c.type = 'state_snapshot'
            """
            parameters = [{"name": "@snapshot_id", "value": snapshot_id}]

            items = self.cosmos_container.query_items(
                query=query, parameters=parameters, max_item_count=1
            )

            async for item in items:
                snapshot_data = item

                # Restore agent states
                for agent_id, state_data in snapshot_data.get("agent_states", {}).items():
                    await self.update_agent_state(agent_id, state_data, merge=False)

                # Restore workflow states
                for workflow_id, state_data in snapshot_data.get("workflow_states", {}).items():
                    await self.update_workflow_state(workflow_id, state_data)

                logger.info(f"Restored state from snapshot: {snapshot_data.get('name')}")
                return True

        except Exception as e:
            logger.error(f"Failed to restore snapshot {snapshot_id}: {e}")

        return False

    async def _persist_agent_state(self, agent_id: str, state: AgentState) -> None:
        """Persist agent state to all storage layers"""
        state_data = {
            "agent_id": agent_id,
            "state": state.model_dump(),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": state.version,
        }

        # Update local cache
        self.local_cache[agent_id] = {
            "state": state.model_dump(),
            "cached_at": datetime.now(timezone.utc),
        }

        # Update Redis cache
        if self.redis_client:
            try:
                await self.redis_client.setex(
                    f"agent_state:{agent_id}", 300, json.dumps(state_data)  # 5 minutes TTL
                )
            except Exception as e:
                logger.warning(f"Redis cache write failed: {e}")

        # Update Cosmos DB
        if self.cosmos_container:
            document = {
                "id": str(uuid4()),
                "partition_key": f"agent_{agent_id}",
                "type": "agent_state",
                **state_data,
            }
            await self.cosmos_container.upsert_item(document)

    def _get_state_lock(self, key: str) -> asyncio.Lock:
        """Get or create a lock for a state key"""
        if key not in self.state_locks:
            self.state_locks[key] = asyncio.Lock()
        return self.state_locks[key]

    def _is_cache_valid(self, cached_data: Dict[str, Any]) -> bool:
        """Check if cached data is still valid"""
        cached_at = cached_data.get("cached_at")
        if not cached_at:
            return False

        if isinstance(cached_at, str):
            cached_at = datetime.fromisoformat(cached_at)

        return datetime.now(timezone.utc) - cached_at < self.cache_ttl

    async def cleanup_expired_states(self) -> None:
        """Clean up expired state data"""
        # This would be called periodically by a background task
        cutoff_time = datetime.now(timezone.utc) - timedelta(days=7)

        if self.cosmos_container:
            try:
                query = """
                SELECT c.id, c.partition_key 
                FROM c 
                WHERE c.timestamp < @cutoff_time
                AND (c.type = 'agent_state' OR c.type = 'workflow_state')
                """
                parameters = [{"name": "@cutoff_time", "value": cutoff_time.isoformat()}]

                items = self.cosmos_container.query_items(query=query, parameters=parameters)

                async for item in items:
                    await self.cosmos_container.delete_item(
                        item=item["id"], partition_key=item["partition_key"]
                    )

                logger.info("Cleaned up expired state data")
            except Exception as e:
                logger.error(f"Failed to cleanup expired states: {e}")
