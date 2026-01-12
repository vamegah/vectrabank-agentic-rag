# Agent state value object
"""
Value objects representing agent state in multi-agent systems.
These objects track the state, memory, and context of individual agents.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import List, Optional, Dict, Any, FrozenSet
from uuid import UUID


class AgentStatus(Enum):
    """Status of an agent in the system"""

    IDLE = "idle"
    PROCESSING = "processing"
    WAITING = "waiting"
    ERROR = "error"
    COMPLETED = "completed"
    ESCALATED = "escalated"


class AgentType(Enum):
    """Types of agents in the banking system"""

    ORCHESTRATOR = "orchestrator"
    ROUTER = "router"
    CUSTOMER_SERVICE = "customer_service"
    FRAUD_DETECTION = "fraud_detection"
    LOAN_ADVISOR = "loan_advisor"
    COMPLIANCE = "compliance"
    DOCUMENT_RETRIEVAL = "document_retrieval"
    KNOWLEDGE_BASE = "knowledge_base"
    REPORTING = "reporting"


@dataclass(frozen=True)
class AgentCapability:
    """Capabilities that an agent possesses"""

    capability_id: str
    name: str
    description: str
    version: str
    inputs: FrozenSet[str]  # Required input types
    outputs: FrozenSet[str]  # Produced output types
    max_concurrent_tasks: int = 1
    estimated_processing_time_ms: int = 1000

    def can_handle(self, required_inputs: FrozenSet[str]) -> bool:
        """Check if agent can handle the required inputs"""
        return required_inputs.issubset(self.inputs)


@dataclass
class AgentMemory:
    """Short-term memory for agents to maintain context"""

    memory_id: UUID
    agent_id: UUID
    conversation_id: UUID

    # Memory slots
    recent_messages: List[Dict[str, Any]] = field(default_factory=list)
    context_variables: Dict[str, Any] = field(default_factory=dict)
    retrieved_documents: List[Dict[str, Any]] = field(default_factory=list)
    processing_history: List[Dict[str, Any]] = field(default_factory=list)

    # Memory metadata
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_accessed: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    access_count: int = 0
    ttl_seconds: int = 3600  # Time to live in seconds

    def add_message(self, role: str, content: str, metadata: Optional[Dict] = None):
        """Add a message to memory"""
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc),
            "metadata": metadata or {},
        }
        self.recent_messages.append(message)
        self.last_accessed = datetime.now(timezone.utc)
        self.access_count += 1

    def get_context(self, max_messages: int = 10) -> List[Dict[str, Any]]:
        """Get recent context for processing"""
        self.last_accessed = datetime.now(timezone.utc)
        self.access_count += 1
        return self.recent_messages[-max_messages:] if self.recent_messages else []

    def set_variable(self, key: str, value: Any):
        """Set a context variable"""
        self.context_variables[key] = value
        self.last_accessed = datetime.now(timezone.utc)

    def get_variable(self, key: str, default: Any = None) -> Any:
        """Get a context variable"""
        self.last_accessed = datetime.now(timezone.utc)
        self.access_count += 1
        return self.context_variables.get(key, default)

    def is_expired(self) -> bool:
        """Check if memory has expired"""
        expiry_time = self.created_at + timedelta(seconds=self.ttl_seconds)
        return datetime.now(timezone.utc) > expiry_time


@dataclass
class AgentState:
    """State of an individual agent"""

    agent_id: UUID
    agent_type: AgentType
    status: AgentStatus = AgentStatus.IDLE
    current_task_id: Optional[UUID] = None
    capabilities: List[AgentCapability] = field(default_factory=list)
    performance_metrics: Dict[str, Any] = field(
        default_factory=lambda: {
            "tasks_completed": 0,
            "avg_processing_time_ms": 0,
            "success_rate": 1.0,
            "error_count": 0,
        }
    )

    # Resource usage
    memory_usage_mb: float = 0.0
    cpu_usage_percent: float = 0.0
    last_heartbeat: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # Context
    current_conversation_id: Optional[UUID] = None
    assigned_customer_id: Optional[UUID] = None
    error_details: Optional[str] = None

    def update_status(self, new_status: AgentStatus, task_id: Optional[UUID] = None):
        """Update agent status"""
        self.status = new_status
        if task_id:
            self.current_task_id = task_id
        self.last_heartbeat = datetime.now(timezone.utc)

    def record_success(self, processing_time_ms: int):
        """Record a successful task completion"""
        self.performance_metrics["tasks_completed"] += 1

        # Update average processing time
        current_avg = self.performance_metrics["avg_processing_time_ms"]
        completed = self.performance_metrics["tasks_completed"]
        self.performance_metrics["avg_processing_time_ms"] = (
            current_avg * (completed - 1) + processing_time_ms
        ) / completed

    def record_error(self, error_message: str):
        """Record an error"""
        self.performance_metrics["error_count"] += 1
        self.error_details = error_message
        self.status = AgentStatus.ERROR

        # Update success rate
        total_tasks = (
            self.performance_metrics["tasks_completed"] + self.performance_metrics["error_count"]
        )
        self.performance_metrics["success_rate"] = (
            self.performance_metrics["tasks_completed"] / total_tasks if total_tasks > 0 else 1.0
        )

    def get_capability_by_name(self, name: str) -> Optional[AgentCapability]:
        """Get a capability by name"""
        for capability in self.capabilities:
            if capability.name == name:
                return capability
        return None


@dataclass(frozen=True)
class AgentConfiguration:
    """Configuration for an agent instance"""

    agent_id: UUID
    agent_type: AgentType
    model_name: str
    temperature: float = 0.1
    max_tokens: int = 2000
    timeout_seconds: int = 30
    retry_count: int = 3
    fallback_agent_id: Optional[UUID] = None
    allowed_domains: FrozenSet[str] = field(default_factory=frozenset)
    blocked_domains: FrozenSet[str] = field(default_factory=frozenset)

    # Resource limits
    max_memory_mb: int = 512
    max_concurrent_tasks: int = 5

    # Behavior flags
    requires_confirmation: bool = False
    logs_interactions: bool = True
    can_escalate: bool = True

    def is_domain_allowed(self, domain: str) -> bool:
        """Check if domain is allowed for this agent"""
        if domain in self.blocked_domains:
            return False
        if self.allowed_domains and domain not in self.allowed_domains:
            return False
        return True
