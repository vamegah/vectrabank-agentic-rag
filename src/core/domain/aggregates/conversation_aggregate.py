# Conversation aggregate
"""
Conversation aggregate root that coordinates multi-agent conversations.
This is the central point for managing conversation state and consistency.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any, Set
from uuid import UUID, uuid4

from ..value_objects.banking_context import BankingContext, ConversationType
from ..value_objects.agent_state import AgentStatus


class ConversationStatus(Enum):
    """Status of a conversation"""

    ACTIVE = "active"
    PAUSED = "paused"
    COMPLETED = "completed"
    ESCALATED = "escalated"
    FAILED = "failed"


class TurnType(Enum):
    """Types of conversation turns"""

    USER_INPUT = "user_input"
    AGENT_RESPONSE = "agent_response"
    SYSTEM_MESSAGE = "system_message"
    ERROR = "error"
    ESCALATION = "escalation"


@dataclass
class ConversationTurn:
    """A single turn in the conversation"""

    turn_id: UUID
    conversation_id: UUID
    turn_type: TurnType
    sequence_number: int

    # Content
    sender_id: str  # "user", "system", or agent_id
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Processing
    agent_id: Optional[UUID] = None
    processing_time_ms: Optional[int] = None
    confidence_score: Optional[float] = None

    # Timestamps
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    processed_at: Optional[datetime] = None

    def mark_processed(
        self, agent_id: UUID, processing_time_ms: int, confidence: Optional[float] = None
    ):
        """Mark this turn as processed by an agent"""
        self.processed_at = datetime.now(timezone.utc)
        self.agent_id = agent_id
        self.processing_time_ms = processing_time_ms
        self.confidence_score = confidence


@dataclass
class AgentAssignment:
    """Assignment of agents to a conversation"""

    assignment_id: UUID
    conversation_id: UUID
    agent_id: UUID
    agent_type: str
    assigned_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    status: AgentStatus = AgentStatus.IDLE
    assigned_tasks: List[str] = field(default_factory=list)

    def complete_assignment(self):
        """Mark assignment as completed"""
        self.completed_at = datetime.now(timezone.utc)
        self.status = AgentStatus.COMPLETED

    def add_task(self, task: str):
        """Add a task to this assignment"""
        self.assigned_tasks.append(task)


@dataclass
class ConversationAggregate:
    """
    Aggregate root for conversation management.
    Maintains consistency and coordinates multi-agent interactions.
    """

    conversation_id: UUID
    banking_context: BankingContext
    status: ConversationStatus = ConversationStatus.ACTIVE

    # Conversation flow
    turns: List[ConversationTurn] = field(default_factory=list)
    agent_assignments: List[AgentAssignment] = field(default_factory=list)

    # State tracking
    current_agent_id: Optional[UUID] = None
    escalation_reason: Optional[str] = None
    escalated_to: Optional[str] = None  # "human", "specialist", "manager"

    # Metrics
    start_time: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    end_time: Optional[datetime] = None
    total_turns: int = 0
    avg_response_time_ms: float = 0.0

    # Invariants
    _is_completed: bool = field(default=False, init=False)
    _domain_events: List[Any] = field(default_factory=list, init=False)

    def add_turn(
        self, turn_type: TurnType, sender_id: str, content: str, metadata: Optional[Dict] = None
    ) -> ConversationTurn:
        """Add a new turn to the conversation"""
        if self._is_completed:
            raise ValueError("Cannot add turns to completed conversation")

        self.total_turns += 1
        turn = ConversationTurn(
            turn_id=uuid4(),
            conversation_id=self.conversation_id,
            turn_type=turn_type,
            sequence_number=self.total_turns,
            sender_id=sender_id,
            content=content,
            metadata=metadata or {},
        )

        self.turns.append(turn)

        # Publish domain event
        self._domain_events.append(
            {
                "event_type": "TurnAdded",
                "conversation_id": str(self.conversation_id),
                "turn_id": str(turn.turn_id),
                "sequence_number": turn.sequence_number,
                "timestamp": datetime.now(timezone.utc),
            }
        )

        return turn

    def assign_agent(self, agent_id: UUID, agent_type: str, tasks: List[str]) -> AgentAssignment:
        """Assign an agent to this conversation"""
        assignment = AgentAssignment(
            assignment_id=uuid4(),
            conversation_id=self.conversation_id,
            agent_id=agent_id,
            agent_type=agent_type,
            assigned_tasks=tasks,
        )

        self.agent_assignments.append(assignment)
        self.current_agent_id = agent_id

        # Publish domain event
        self._domain_events.append(
            {
                "event_type": "AgentAssigned",
                "conversation_id": str(self.conversation_id),
                "agent_id": str(agent_id),
                "agent_type": agent_type,
                "timestamp": datetime.now(timezone.utc),
            }
        )

        return assignment

    def complete_turn(
        self,
        turn_id: UUID,
        agent_id: UUID,
        processing_time_ms: int,
        confidence: Optional[float] = None,
    ):
        """Mark a turn as completed by an agent"""
        turn = next((t for t in self.turns if t.turn_id == turn_id), None)
        if not turn:
            raise ValueError(f"Turn {turn_id} not found")

        turn.mark_processed(agent_id, processing_time_ms, confidence)

        # Update average response time
        completed_turns = [t for t in self.turns if t.processed_at]
        total_time = sum(t.processing_time_ms or 0 for t in completed_turns)
        self.avg_response_time_ms = total_time / len(completed_turns) if completed_turns else 0

        # Publish domain event
        self._domain_events.append(
            {
                "event_type": "TurnCompleted",
                "conversation_id": str(self.conversation_id),
                "turn_id": str(turn_id),
                "agent_id": str(agent_id),
                "processing_time_ms": processing_time_ms,
                "timestamp": datetime.now(timezone.utc),
            }
        )

    def escalate_conversation(self, reason: str, target: str = "human"):
        """Escalate conversation to human or specialist"""
        if self._is_completed:
            raise ValueError("Cannot escalate completed conversation")

        self.status = ConversationStatus.ESCALATED
        self.escalation_reason = reason
        self.escalated_to = target

        # Publish domain event
        self._domain_events.append(
            {
                "event_type": "ConversationEscalated",
                "conversation_id": str(self.conversation_id),
                "reason": reason,
                "target": target,
                "timestamp": datetime.now(timezone.utc),
            }
        )

    def complete_conversation(self, successful: bool = True):
        """Mark conversation as completed"""
        if self._is_completed:
            raise ValueError("Conversation already completed")

        self._is_completed = True
        self.end_time = datetime.now(timezone.utc)
        self.status = ConversationStatus.COMPLETED if successful else ConversationStatus.FAILED

        # Complete all agent assignments
        for assignment in self.agent_assignments:
            if not assignment.completed_at:
                assignment.complete_assignment()

        # Publish domain event
        self._domain_events.append(
            {
                "event_type": "ConversationCompleted",
                "conversation_id": str(self.conversation_id),
                "successful": successful,
                "duration_seconds": (self.end_time - self.start_time).total_seconds(),
                "total_turns": self.total_turns,
                "timestamp": datetime.now(timezone.utc),
            }
        )

    def get_recent_turns(self, count: int = 10) -> List[ConversationTurn]:
        """Get the most recent turns"""
        return self.turns[-count:] if self.turns else []

    def get_active_agents(self) -> List[AgentAssignment]:
        """Get currently active agent assignments"""
        return [a for a in self.agent_assignments if not a.completed_at]

    def get_conversation_summary(self) -> Dict[str, Any]:
        """Get a summary of the conversation"""
        return {
            "conversation_id": str(self.conversation_id),
            "status": self.status.value,
            "conversation_type": self.banking_context.conversation_type.value,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "total_turns": self.total_turns,
            "agent_count": len(self.agent_assignments),
            "escalated": self.status == ConversationStatus.ESCALATED,
            "escalation_reason": self.escalation_reason,
            "avg_response_time_ms": self.avg_response_time_ms,
        }

    def collect_events(self) -> List[Dict[str, Any]]:
        """Collect and clear domain events"""
        events = self._domain_events.copy()
        self._domain_events.clear()
        return events
