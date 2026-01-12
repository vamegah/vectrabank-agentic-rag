# Base agent class
"""
Base Agent class providing core functionality for all agents in the system.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
import uuid
import logging
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class AgentType(Enum):
    """Types of agents in the system."""

    COORDINATOR = "coordinator"
    ROUTER = "router"
    QUERY_HANDLER = "query_handler"
    ACCOUNT = "account"
    SUPPORT = "support"
    FRAUD_DETECTION = "fraud_detection"
    KYC = "kyc"
    AUDIT = "audit"
    TRANSACTION = "transaction"
    LOAN = "loan"
    INVESTMENT = "investment"
    DOCUMENT_RETRIEVAL = "document_retrieval"
    POLICY = "policy"
    FAQ = "faq"


class AgentState(Enum):
    """Agent state enumeration."""

    IDLE = "idle"
    PROCESSING = "processing"
    WAITING = "waiting"
    COMPLETED = "completed"
    ERROR = "error"
    RATE_LIMITED = "rate_limited"


class AgentCapability(Enum):
    """Agent capability enumeration."""

    TEXT_GENERATION = "text_generation"
    CODE_EXECUTION = "code_execution"
    DATA_RETRIEVAL = "data_retrieval"
    DECISION_MAKING = "decision_making"
    VALIDATION = "validation"
    APPROVAL = "approval"


@dataclass
class AgentContext:
    """Context shared between agents."""

    conversation_id: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    tenant_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class AgentMessage:
    """Message structure for agent communication."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    sender: str = ""
    recipient: str = ""
    content: Any = None
    context: Optional[AgentContext] = None
    message_type: str = "text"
    priority: int = 1
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)


class AgentResponse(BaseModel):
    """Standard response format for agents."""

    success: bool = Field(..., description="Whether the operation was successful")
    data: Optional[Any] = Field(None, description="Response data")
    error: Optional[str] = Field(None, description="Error message if any")
    agent_id: str = Field(..., description="ID of the agent that processed the request")
    execution_time: float = Field(..., description="Execution time in seconds")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    next_actions: List[str] = Field(default_factory=list, description="Suggested next actions")


class BaseAgent(ABC):
    """
    Abstract base class for all agents in the VectraBank system.

    This class provides common functionality including:
    - Agent lifecycle management
    - State tracking
    - Message handling
    - Error handling
    - Logging and monitoring
    """

    def __init__(
        self,
        agent_id: str,
        agent_type: AgentType,
        name: str,
        description: str = "",
        capabilities: Optional[List[AgentCapability]] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize the base agent.

        Args:
            agent_id: Unique identifier for the agent
            agent_type: Type of agent
            name: Human-readable name
            description: Agent description
            capabilities: List of agent capabilities
            config: Configuration dictionary
        """
        self.agent_id = agent_id
        self.agent_type = agent_type
        self.name = name
        self.description = description
        self.capabilities = capabilities or []
        self.config = config or {}

        # State management
        self._state = AgentState.IDLE
        self._context = None
        self._message_queue = []

        # Performance tracking
        self.metrics = {
            "requests_processed": 0,
            "average_response_time": 0.0,
            "errors": 0,
            "success_rate": 1.0,
        }

        # Initialize logging
        self.logger = logging.getLogger(f"{__name__}.{agent_id}")

        # Call initialization hook
        self._post_init()

    def _post_init(self):
        """Post-initialization hook for subclasses."""
        pass

    @property
    def state(self) -> AgentState:
        """Get current agent state."""
        return self._state

    @state.setter
    def state(self, value: AgentState):
        """Set agent state with validation."""
        if isinstance(value, AgentType):
            self._state = value
            self.logger.debug(f"Agent state changed to {value}")
        else:
            raise ValueError(f"Invalid state: {value}")

    @property
    def is_available(self) -> bool:
        """Check if agent is available to process requests."""
        return self._state in [AgentState.IDLE, AgentState.COMPLETED]

    @abstractmethod
    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process a message asynchronously.

        Args:
            message: AgentMessage to process

        Returns:
            AgentResponse with results
        """
        pass

    def validate_message(self, message: AgentMessage) -> bool:
        """
        Validate incoming message.

        Args:
            message: AgentMessage to validate

        Returns:
            bool: True if message is valid
        """
        if not message.content:
            self.logger.warning("Message content is empty")
            return False

        if not message.sender:
            self.logger.warning("Message sender is not specified")
            return False

        # Check if agent has required capabilities for this message
        if "required_capability" in message.metadata:
            required = message.metadata["required_capability"]
            if required not in [c.value for c in self.capabilities]:
                self.logger.warning(f"Agent lacks required capability: {required}")
                return False

        return True

    def add_capability(self, capability: AgentCapability):
        """Add a capability to the agent."""
        if capability not in self.capabilities:
            self.capabilities.append(capability)
            self.logger.info(f"Added capability: {capability}")

    def remove_capability(self, capability: AgentCapability):
        """Remove a capability from the agent."""
        if capability in self.capabilities:
            self.capabilities.remove(capability)
            self.logger.info(f"Removed capability: {capability}")

    def update_metrics(self, success: bool, execution_time: float):
        """Update agent performance metrics."""
        self.metrics["requests_processed"] += 1

        if success:
            self.metrics["success_rate"] = (
                self.metrics["success_rate"] * (self.metrics["requests_processed"] - 1) + 1
            ) / self.metrics["requests_processed"]
        else:
            self.metrics["errors"] += 1
            self.metrics["success_rate"] = (
                self.metrics["success_rate"] * (self.metrics["requests_processed"] - 1)
            ) / self.metrics["requests_processed"]

        # Update average response time (exponential moving average)
        alpha = 0.1  # Smoothing factor
        self.metrics["average_response_time"] = (
            alpha * execution_time + (1 - alpha) * self.metrics["average_response_time"]
        )

    def get_health_status(self) -> Dict[str, Any]:
        """Get agent health status."""
        return {
            "agent_id": self.agent_id,
            "agent_type": self.agent_type.value,
            "state": self.state.value,
            "is_available": self.is_available,
            "metrics": self.metrics,
            "capabilities": [c.value for c in self.capabilities],
            "queue_size": len(self._message_queue),
        }

    async def handle_error(self, error: Exception, message: AgentMessage) -> AgentResponse:
        """
        Handle errors during message processing.

        Args:
            error: Exception that occurred
            message: Original message

        Returns:
            Error response
        """
        self.logger.error(f"Error processing message: {error}", exc_info=True)

        return AgentResponse(
            success=False,
            error=f"{type(error).__name__}: {str(error)}",
            agent_id=self.agent_id,
            execution_time=0.0,
            next_actions=["retry", "escalate_to_human"],
        )

    def __str__(self) -> str:
        """String representation of the agent."""
        return f"{self.name} ({self.agent_type.value})"

    def __repr__(self) -> str:
        """Official string representation."""
        return f"BaseAgent(agent_id='{self.agent_id}', agent_type={self.agent_type}, name='{self.name}')"
