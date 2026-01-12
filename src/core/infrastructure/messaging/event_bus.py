# Event bus implementation
"""
Event bus implementation for domain events.
Supports publish-subscribe pattern for domain events.
"""

from typing import Dict, List, Callable, Any, Optional, Set
from uuid import UUID, uuid4
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime, timezone

from domain.aggregates.conversation_aggregate import ConversationAggregate


class DomainEvent(ABC):
    """Base class for domain events"""

    def __init__(self):
        self.event_id = uuid4()
        self.timestamp = datetime.now(timezone.utc)
        self.correlation_id = None
        self.causation_id = None

    @abstractmethod
    def get_event_type(self) -> str:
        pass

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_id": str(self.event_id),
            "event_type": self.get_event_type(),
            "timestamp": self.timestamp.isoformat(),
            "correlation_id": str(self.correlation_id) if self.correlation_id else None,
            "causation_id": str(self.causation_id) if self.causation_id else None,
        }


class ConversationStartedEvent(DomainEvent):
    """Event emitted when a conversation starts"""

    def __init__(self, conversation_id: UUID, customer_id: UUID, conversation_type: str):
        super().__init__()
        self.conversation_id = conversation_id
        self.customer_id = customer_id
        self.conversation_type = conversation_type

    def get_event_type(self) -> str:
        return "ConversationStarted"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "conversation_id": str(self.conversation_id),
                "customer_id": str(self.customer_id),
                "conversation_type": self.conversation_type,
            }
        )
        return data


class AgentAssignedEvent(DomainEvent):
    """Event emitted when an agent is assigned to a conversation"""

    def __init__(self, conversation_id: UUID, agent_id: UUID, agent_type: str):
        super().__init__()
        self.conversation_id = conversation_id
        self.agent_id = agent_id
        self.agent_type = agent_type

    def get_event_type(self) -> str:
        return "AgentAssigned"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "conversation_id": str(self.conversation_id),
                "agent_id": str(self.agent_id),
                "agent_type": self.agent_type,
            }
        )
        return data


class ConversationCompletedEvent(DomainEvent):
    """Event emitted when a conversation is completed"""

    def __init__(self, conversation_id: UUID, successful: bool, duration_seconds: float):
        super().__init__()
        self.conversation_id = conversation_id
        self.successful = successful
        self.duration_seconds = duration_seconds

    def get_event_type(self) -> str:
        return "ConversationCompleted"

    def to_dict(self) -> Dict[str, Any]:
        data = super().to_dict()
        data.update(
            {
                "conversation_id": str(self.conversation_id),
                "successful": self.successful,
                "duration_seconds": self.duration_seconds,
            }
        )
        return data


class EventHandler(ABC):
    """Base event handler interface"""

    @abstractmethod
    async def handle(self, event: DomainEvent):
        pass


class EventBus:
    """
    Event bus for publishing and subscribing to domain events.
    Supports synchronous and asynchronous event handling.
    """

    def __init__(self):
        self._handlers: Dict[str, List[EventHandler]] = {}
        self._async_handlers: Dict[str, List[Callable]] = {}
        self._event_history: List[Dict[str, Any]] = []
        self._max_history_size = 1000

        # For correlation tracking
        self._correlation_chains: Dict[UUID, List[UUID]] = {}

    def subscribe(self, event_type: str, handler: EventHandler):
        """Subscribe a handler to an event type"""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def subscribe_async(self, event_type: str, handler: Callable):
        """Subscribe an async handler to an event type"""
        if event_type not in self._async_handlers:
            self._async_handlers[event_type] = []
        self._async_handlers[event_type].append(handler)

    def unsubscribe(self, event_type: str, handler: EventHandler):
        """Unsubscribe a handler from an event type"""
        if event_type in self._handlers:
            self._handlers[event_type] = [h for h in self._handlers[event_type] if h != handler]

    async def publish(self, event: DomainEvent):
        """
        Publish an event to all subscribers.

        Args:
            event: DomainEvent to publish
        """
        event_type = event.get_event_type()

        # Store event in history
        self._store_event(event)

        # Update correlation chain
        self._update_correlation_chain(event)

        # Notify synchronous handlers
        if event_type in self._handlers:
            for handler in self._handlers[event_type]:
                try:
                    await handler.handle(event)
                except Exception as e:
                    print(f"Error in event handler {handler.__class__.__name__}: {e}")

        # Notify asynchronous handlers
        if event_type in self._async_handlers:
            for handler in self._async_handlers[event_type]:
                try:
                    await handler(event)
                except Exception as e:
                    print(f"Error in async event handler: {e}")

    def _store_event(self, event: DomainEvent):
        """Store event in history"""
        event_data = event.to_dict()
        event_data["stored_at"] = datetime.now(timezone.utc).isoformat()

        self._event_history.append(event_data)

        # Trim history if too large
        if len(self._event_history) > self._max_history_size:
            self._event_history = self._event_history[-self._max_history_size :]

    def _update_correlation_chain(self, event: DomainEvent):
        """Update correlation chain for event"""
        if event.correlation_id:
            if event.correlation_id not in self._correlation_chains:
                self._correlation_chains[event.correlation_id] = []

            chain = self._correlation_chains[event.correlation_id]
            chain.append(event.event_id)

            # Set causation ID if there are previous events in the chain
            if len(chain) > 1:
                event.causation_id = chain[-2]

    def set_correlation_id(self, event: DomainEvent, correlation_id: UUID):
        """Set correlation ID for an event"""
        event.correlation_id = correlation_id

        # Initialize correlation chain if not exists
        if correlation_id not in self._correlation_chains:
            self._correlation_chains[correlation_id] = []

    async def publish_conversation_events(self, conversation: ConversationAggregate):
        """Publish all events from a conversation aggregate"""
        events = conversation.collect_events()

        for event_data in events:
            # Convert event data to appropriate DomainEvent
            event = self._create_event_from_data(event_data)
            if event:
                await self.publish(event)

    def _create_event_from_data(self, event_data: Dict[str, Any]) -> Optional[DomainEvent]:
        """Create DomainEvent from event data dictionary"""
        event_type = event_data.get("event_type")

        if event_type == "ConversationStarted":
            return ConversationStartedEvent(
                conversation_id=UUID(event_data["conversation_id"]),
                customer_id=UUID(event_data.get("customer_id", uuid4())),
                conversation_type=event_data.get("conversation_type", "unknown"),
            )

        elif event_type == "AgentAssigned":
            return AgentAssignedEvent(
                conversation_id=UUID(event_data["conversation_id"]),
                agent_id=UUID(event_data["agent_id"]),
                agent_type=event_data["agent_type"],
            )

        elif event_type == "ConversationCompleted":
            return ConversationCompletedEvent(
                conversation_id=UUID(event_data["conversation_id"]),
                successful=event_data.get("successful", True),
                duration_seconds=event_data.get("duration_seconds", 0),
            )

        return None

    def get_event_history(
        self, event_type: Optional[str] = None, limit: int = 100, offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get event history with optional filtering"""
        events = self._event_history

        if event_type:
            events = [e for e in events if e.get("event_type") == event_type]

        # Apply pagination
        start = offset
        end = offset + limit
        return events[start:end]

    def get_correlation_chain(self, correlation_id: UUID) -> List[UUID]:
        """Get correlation chain for a correlation ID"""
        return self._correlation_chains.get(correlation_id, [])

    def get_event_stats(self) -> Dict[str, Any]:
        """Get statistics about events"""
        event_counts = {}
        for event in self._event_history:
            event_type = event.get("event_type")
            event_counts[event_type] = event_counts.get(event_type, 0) + 1

        return {
            "total_events": len(self._event_history),
            "event_counts": event_counts,
            "correlation_chains": len(self._correlation_chains),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }


class AuditEventHandler(EventHandler):
    """Handler for auditing events"""

    def __init__(self, audit_logger):
        self.audit_logger = audit_logger

    async def handle(self, event: DomainEvent):
        """Log event for audit purposes"""
        await self.audit_logger.log_event(event)


class MetricsEventHandler(EventHandler):
    """Handler for updating metrics based on events"""

    def __init__(self, metrics_collector):
        self.metrics_collector = metrics_collector

    async def handle(self, event: DomainEvent):
        """Update metrics based on event"""
        event_type = event.get_event_type()

        if event_type == "ConversationStarted":
            await self.metrics_collector.increment_counter("conversations.started")

        elif event_type == "ConversationCompleted":
            await self.metrics_collector.increment_counter("conversations.completed")

            # Record duration if available
            if hasattr(event, "duration_seconds"):
                await self.metrics_collector.record_histogram(
                    "conversation.duration", event.duration_seconds
                )

        elif event_type == "AgentAssigned":
            await self.metrics_collector.increment_counter(f"agents.assigned.{event.agent_type}")
