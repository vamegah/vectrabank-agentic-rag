# State manager service
"""
State management service for multi-agent systems.
Manages agent states, conversation states, and shared context.
"""

from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from uuid import UUID, uuid4
from datetime import datetime, timedelta, timezone
import asyncio

from ...domain.value_objects.agent_state import AgentState, AgentMemory, AgentStatus
from ...domain.aggregates.conversation_aggregate import ConversationAggregate
from ..ports import AgentStateRepository, AgentMemoryRepository, ConversationRepository, CacheStore


class StateManager:
    """
    Centralized state management service for multi-agent systems.
    Provides consistency and coordination for agent states.
    """

    def __init__(
        self,
        agent_state_repository: AgentStateRepository,
        agent_memory_repository: AgentMemoryRepository,
        conversation_repository: ConversationRepository,
        cache_store: CacheStore,
    ):
        self.agent_state_repo = agent_state_repository
        self.agent_memory_repo = agent_memory_repository
        self.conversation_repo = conversation_repository
        self.cache = cache_store

        # In-memory cache for frequently accessed states
        self._agent_state_cache: Dict[UUID, AgentState] = {}
        self._conversation_cache: Dict[UUID, ConversationAggregate] = {}
        self._cache_ttl = 300  # 5 minutes

        # Locks for concurrent access
        self._locks: Dict[str, asyncio.Lock] = {}

    async def initialize_agent_state(
        self, agent_id: UUID, agent_type: str, capabilities: List[Dict[str, Any]]
    ) -> AgentState:
        """
        Initialize a new agent state.

        Args:
            agent_id: Unique agent identifier
            agent_type: Type of agent
            capabilities: List of agent capabilities

        Returns:
            Initialized AgentState
        """
        from ...domain.value_objects.agent_state import AgentState, AgentType, AgentCapability

        # Create capabilities objects
        capability_objects = []
        for cap in capabilities:
            capability = AgentCapability(
                capability_id=cap.get("id", str(uuid4())),
                name=cap["name"],
                description=cap.get("description", ""),
                version=cap.get("version", "1.0"),
                inputs=frozenset(cap.get("inputs", [])),
                outputs=frozenset(cap.get("outputs", [])),
                max_concurrent_tasks=cap.get("max_concurrent_tasks", 1),
                estimated_processing_time_ms=cap.get("estimated_processing_time_ms", 1000),
            )
            capability_objects.append(capability)

        # Create agent state
        agent_state = AgentState(
            agent_id=agent_id,
            agent_type=AgentType(agent_type),
            status=AgentStatus.IDLE,
            capabilities=capability_objects,
            performance_metrics={
                "tasks_completed": 0,
                "avg_processing_time_ms": 0,
                "success_rate": 1.0,
                "error_count": 0,
            },
        )

        # Save to repository
        saved_state = await self.agent_state_repo.save_state(agent_state)

        # Cache the state
        self._agent_state_cache[agent_id] = saved_state

        return saved_state

    async def get_agent_state(self, agent_id: UUID, use_cache: bool = True) -> Optional[AgentState]:
        """
        Get agent state, with optional caching.

        Args:
            agent_id: Agent identifier
            use_cache: Whether to use cache

        Returns:
            AgentState if found, None otherwise
        """
        # Check cache first
        if use_cache and agent_id in self._agent_state_cache:
            return self._agent_state_cache[agent_id]

        # Get from repository
        agent_state = await self.agent_state_repo.get_state(agent_id)

        if agent_state and use_cache:
            self._agent_state_cache[agent_id] = agent_state

        return agent_state

    async def update_agent_status(
        self, agent_id: UUID, new_status: str, task_id: Optional[UUID] = None
    ) -> bool:
        """
        Update agent status.

        Args:
            agent_id: Agent identifier
            new_status: New status value
            task_id: Optional current task ID

        Returns:
            True if successful
        """
        lock_key = f"agent_{agent_id}"
        if lock_key not in self._locks:
            self._locks[lock_key] = asyncio.Lock()

        async with self._locks[lock_key]:
            # Get current state
            agent_state = await self.get_agent_state(agent_id)
            if not agent_state:
                return False

            # Update status
            agent_state.update_status(AgentStatus(new_status), task_id)

            # Save updated state
            await self.agent_state_repo.save_state(agent_state)

            # Update cache
            self._agent_state_cache[agent_id] = agent_state

            # Update cache store for distributed access
            await self.cache.set(
                f"agent_status:{agent_id}",
                {
                    "status": new_status,
                    "task_id": str(task_id) if task_id else None,
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                },
                ttl=60,  # 1 minute TTL for status
            )

            return True

    async def record_agent_performance(
        self,
        agent_id: UUID,
        success: bool,
        processing_time_ms: int,
        error_message: Optional[str] = None,
    ) -> bool:
        """
        Record agent performance metrics.

        Args:
            agent_id: Agent identifier
            success: Whether task was successful
            processing_time_ms: Processing time in milliseconds
            error_message: Error message if failed

        Returns:
            True if successful
        """
        lock_key = f"agent_perf_{agent_id}"
        if lock_key not in self._locks:
            self._locks[lock_key] = asyncio.Lock()

        async with self._locks[lock_key]:
            # Get current state
            agent_state = await self.get_agent_state(agent_id)
            if not agent_state:
                return False

            if success:
                agent_state.record_success(processing_time_ms)
            else:
                agent_state.record_error(error_message or "Unknown error")

            # Save updated state
            await self.agent_state_repo.save_state(agent_state)

            # Update cache
            self._agent_state_cache[agent_id] = agent_state

            # Update aggregated metrics in cache
            await self._update_aggregated_metrics(agent_id, success, processing_time_ms)

            return True

    async def _update_aggregated_metrics(
        self, agent_id: UUID, success: bool, processing_time_ms: int
    ):
        """Update aggregated performance metrics in cache"""
        metrics_key = f"agent_metrics:{agent_id}:aggregated"

        current_metrics = await self.cache.get(metrics_key) or {
            "total_tasks": 0,
            "successful_tasks": 0,
            "total_processing_time": 0,
            "last_hour_tasks": 0,
            "last_hour_avg_time": 0,
        }

        current_metrics["total_tasks"] += 1
        current_metrics["total_processing_time"] += processing_time_ms

        if success:
            current_metrics["successful_tasks"] += 1

        # Calculate averages
        current_metrics["avg_processing_time"] = (
            current_metrics["total_processing_time"] / current_metrics["total_tasks"]
        )
        current_metrics["success_rate"] = (
            current_metrics["successful_tasks"] / current_metrics["total_tasks"]
        )

        # Update with 24-hour TTL
        await self.cache.set(metrics_key, current_metrics, ttl=86400)

    async def create_agent_memory(
        self,
        conversation_id: UUID,
        agent_id: UUID,
        initial_context: Optional[Dict[str, Any]] = None,
    ) -> AgentMemory:
        """
        Create a new agent memory for a conversation.

        Args:
            conversation_id: Conversation identifier
            agent_id: Agent identifier
            initial_context: Initial context variables

        Returns:
            Created AgentMemory
        """
        from ...domain.value_objects.agent_state import AgentMemory

        memory = AgentMemory(
            memory_id=uuid4(),
            conversation_id=conversation_id,
            agent_id=agent_id,
            context_variables=initial_context or {},
        )

        saved_memory = await self.agent_memory_repo.save_memory(memory)
        return saved_memory

    async def update_agent_memory(self, memory_id: UUID, updates: Dict[str, Any]) -> bool:
        """
        Update agent memory with new information.

        Args:
            memory_id: Memory identifier
            updates: Dictionary of updates

        Returns:
            True if successful
        """
        return await self.agent_memory_repo.update_memory(memory_id, updates)

    async def get_conversation_state(
        self, conversation_id: UUID, use_cache: bool = True
    ) -> Optional[ConversationAggregate]:
        """
        Get conversation state.

        Args:
            conversation_id: Conversation identifier
            use_cache: Whether to use cache

        Returns:
            ConversationAggregate if found
        """
        # Check cache first
        if use_cache and conversation_id in self._conversation_cache:
            return self._conversation_cache[conversation_id]

        # Get from repository
        conversation = await self.conversation_repo.get_conversation(conversation_id)

        if conversation and use_cache:
            self._conversation_cache[conversation_id] = conversation

        return conversation

    async def save_conversation_state(self, conversation: ConversationAggregate) -> bool:
        """
        Save conversation state.

        Args:
            conversation: Conversation to save

        Returns:
            True if successful
        """
        saved = await self.conversation_repo.save_conversation(conversation)
        if saved:
            self._conversation_cache[conversation.conversation_id] = saved
            return True
        return False

    async def get_shared_context(
        self, conversation_id: UUID, context_keys: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Get shared context for a conversation.

        Args:
            conversation_id: Conversation identifier
            context_keys: Specific keys to retrieve (all if None)

        Returns:
            Dictionary of context values
        """
        cache_key = f"conversation_context:{conversation_id}"

        # Try cache first
        cached_context = await self.cache.get(cache_key)
        if cached_context:
            if context_keys:
                return {k: v for k, v in cached_context.items() if k in context_keys}
            return cached_context

        # Build context from conversation and agent memories
        conversation = await self.get_conversation_state(conversation_id, use_cache=False)
        if not conversation:
            return {}

        # Get agent memories for this conversation
        # This would typically query the memory repository
        context = {
            "conversation_id": str(conversation_id),
            "status": conversation.status.value,
            "conversation_type": conversation.banking_context.conversation_type.value,
            "customer_tier": conversation.banking_context.customer_tier,
            "total_turns": conversation.total_turns,
            "active_agents": len([a for a in conversation.agent_assignments if not a.completed_at]),
        }

        # Cache the context
        await self.cache.set(cache_key, context, ttl=300)

        if context_keys:
            return {k: v for k, v in context.items() if k in context_keys}

        return context

    async def update_shared_context(self, conversation_id: UUID, updates: Dict[str, Any]) -> bool:
        """
        Update shared context for a conversation.

        Args:
            conversation_id: Conversation identifier
            updates: Dictionary of updates

        Returns:
            True if successful
        """
        cache_key = f"conversation_context:{conversation_id}"

        # Get current context
        current_context = await self.get_shared_context(conversation_id)

        # Apply updates
        current_context.update(updates)
        current_context["last_updated"] = datetime.now(timezone.utc).isoformat()

        # Save back to cache
        return await self.cache.set(cache_key, current_context, ttl=300)

    async def get_system_health(self) -> Dict[str, Any]:
        """
        Get overall system health and metrics.

        Returns:
            Dictionary with system health information
        """
        # Get all agent states
        all_agents = await self.agent_state_repo.get_by_type("all")

        # Calculate metrics
        total_agents = len(all_agents)
        idle_agents = len([a for a in all_agents if a.status == AgentStatus.IDLE])
        processing_agents = len([a for a in all_agents if a.status == AgentStatus.PROCESSING])
        error_agents = len([a for a in all_agents if a.status == AgentStatus.ERROR])

        # Calculate average success rate
        avg_success_rate = (
            sum(a.performance_metrics.get("success_rate", 0) for a in all_agents) / total_agents
            if total_agents > 0
            else 0
        )

        # Get active conversations
        active_conversations = await self.conversation_repo.get_active_conversations()

        # Get cache health
        cache_health = {
            "agent_states_cached": len(self._agent_state_cache),
            "conversations_cached": len(self._conversation_cache),
        }

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agents": {
                "total": total_agents,
                "idle": idle_agents,
                "processing": processing_agents,
                "error": error_agents,
                "avg_success_rate": avg_success_rate,
            },
            "conversations": {
                "active": len(active_conversations),
                "total_turns": sum(c.total_turns for c in active_conversations),
                "avg_response_time": (
                    sum(c.avg_response_time_ms for c in active_conversations)
                    / len(active_conversations)
                    if active_conversations
                    else 0
                ),
            },
            "cache": cache_health,
            "memory_usage_mb": sum(a.memory_usage_mb for a in all_agents),
            "overall_health": (
                "healthy" if avg_success_rate > 0.9 and error_agents == 0 else "degraded"
            ),
        }

    async def cleanup_expired_states(self) -> Dict[str, int]:
        """
        Clean up expired states and memories.

        Returns:
            Dictionary with cleanup counts
        """
        cleanup_stats = {}

        # Cleanup expired agent memories
        expired_memories = await self.agent_memory_repo.cleanup_expired()
        cleanup_stats["expired_memories"] = expired_memories

        # Cleanup old cache entries
        # This would typically involve scanning and removing expired cache keys

        # Cleanup in-memory caches
        now = datetime.now(timezone.utc)
        original_count = len(self._agent_state_cache)

        # Remove agents that haven't been active
        for agent_id in list(self._agent_state_cache.keys()):
            agent = self._agent_state_cache[agent_id]
            if (now - agent.last_heartbeat).total_seconds() > 3600:  # 1 hour
                del self._agent_state_cache[agent_id]

        cleanup_stats["cleaned_agent_cache"] = original_count - len(self._agent_state_cache)

        return cleanup_stats

    async def reset_agent_state(self, agent_id: UUID) -> bool:
        """
        Reset an agent's state to idle and clear current task.

        Args:
            agent_id: Agent identifier

        Returns:
            True if successful
        """
        agent_state = await self.get_agent_state(agent_id)
        if not agent_state:
            return False

        agent_state.update_status(AgentStatus.IDLE, None)
        agent_state.current_conversation_id = None
        agent_state.assigned_customer_id = None
        agent_state.error_details = None

        await self.agent_state_repo.save_state(agent_state)
        self._agent_state_cache[agent_id] = agent_state

        return True
