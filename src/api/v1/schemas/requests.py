# Request schemas
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field, validator, ConfigDict
from uuid import UUID


# Enums
class ConversationType(str, Enum):
    GENERAL = "general"
    ACCOUNT = "account"
    TRANSACTION = "transaction"
    LOAN = "loan"
    FRAUD = "fraud"
    COMPLAINT = "complaint"


class AgentType(str, Enum):
    COORDINATOR = "coordinator"
    CUSTOMER_SERVICE = "customer_service"
    ACCOUNT = "account"
    TRANSACTION = "transaction"
    FRAUD_DETECTION = "fraud_detection"
    COMPLIANCE = "compliance"
    DOCUMENT_RETRIEVAL = "document_retrieval"
    POLICY = "policy"


# Base Request Models
class BaseRequest(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True, validate_assignment=True)
    request_id: str = Field(
        default_factory=lambda: str(UUID.uuid4()), description="Unique request identifier"
    )
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Request timestamp")


# Chat Request Models
class ChatRequest(BaseRequest):
    message: str = Field(..., min_length=1, max_length=1000, description="User message")
    conversation_id: Optional[str] = Field(None, description="Existing conversation ID")
    user_id: str = Field(..., description="User identifier")
    context: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Additional context"
    )
    conversation_type: ConversationType = Field(
        default=ConversationType.GENERAL, description="Type of conversation"
    )
    channel: str = Field(default="web", description="Communication channel (web, mobile, phone)")

    @validator("message")
    def validate_message(cls, v):
        if not v.strip():
            raise ValueError("Message cannot be empty")
        return v.strip()


class AgentQueryRequest(BaseRequest):
    query: str = Field(..., description="Agent query")
    agent_type: AgentType = Field(..., description="Target agent type")
    parameters: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Query parameters"
    )
    timeout_seconds: Optional[int] = Field(30, ge=5, le=300, description="Query timeout in seconds")


class WorkflowRequest(BaseRequest):
    workflow_name: str = Field(..., description="Workflow name")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Workflow parameters")
    priority: str = Field(default="normal", pattern="^(low|normal|high|critical)$")
    customer_id: Optional[str] = Field(None, description="Customer ID")


# Monitoring Requests
class MetricsQueryRequest(BaseRequest):
    metric_names: List[str] = Field(..., description="List of metric names to query")
    start_time: Optional[datetime] = Field(None, description="Start time for metrics")
    end_time: Optional[datetime] = Field(None, description="End time for metrics")
    aggregation: Optional[str] = Field("avg", pattern="^(avg|sum|min|max|count)$")


class AgentControlRequest(BaseRequest):
    agent_id: str = Field(..., description="Agent identifier")
    action: str = Field(
        ..., pattern="^(start|stop|restart|pause|resume|status)$", description="Control action"
    )
    parameters: Optional[Dict[str, Any]] = Field(
        default_factory=dict, description="Action parameters"
    )
