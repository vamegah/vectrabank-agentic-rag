# Response schemas
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field
from uuid import UUID


# Enums
class ResponseStatus(str, Enum):
    SUCCESS = "success"
    ERROR = "error"
    PENDING = "pending"
    PARTIAL = "partial"


class AgentStatus(str, Enum):
    ACTIVE = "active"
    IDLE = "idle"
    BUSY = "busy"
    ERROR = "error"
    OFFLINE = "offline"


# Base Response Models
class BaseResponse(BaseModel):
    status: ResponseStatus = Field(..., description="Response status")
    message: Optional[str] = Field(None, description="Response message")
    request_id: str = Field(..., description="Original request ID")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    processing_time_ms: Optional[float] = Field(None, description="Processing time")


# Chat Response Models
class ChatResponse(BaseResponse):
    response: str = Field(..., description="Agent response")
    conversation_id: str = Field(..., description="Conversation ID")
    agent_type: str = Field(..., description="Primary agent type")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence score")
    sources: List[Dict[str, Any]] = Field(default_factory=list, description="Source documents")
    suggested_actions: List[str] = Field(default_factory=list, description="Suggested next actions")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class ConversationHistory(BaseModel):
    conversation_id: str
    messages: List[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any]


# Agent Response Models
class AgentQueryResponse(BaseResponse):
    agent_response: str = Field(..., description="Agent response")
    agent_id: str = Field(..., description="Agent identifier")
    agent_type: str = Field(..., description="Agent type")
    reasoning: Optional[str] = Field(None, description="Agent reasoning")
    data_used: List[Dict[str, Any]] = Field(default_factory=list, description="Data sources used")


class AgentInfo(BaseModel):
    agent_id: str
    agent_type: str
    status: AgentStatus
    capabilities: List[str]
    current_load: int = Field(..., ge=0)
    max_capacity: int = Field(..., ge=1)
    last_active: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


# Workflow Response Models
class WorkflowResponse(BaseResponse):
    workflow_id: str = Field(..., description="Workflow instance ID")
    current_step: str = Field(..., description="Current workflow step")
    status: str = Field(..., description="Workflow status")
    results: Optional[Dict[str, Any]] = Field(None, description="Workflow results")
    next_actions: List[str] = Field(default_factory=list, description="Next available actions")


# Monitoring Response Models
class MetricsResponse(BaseResponse):
    metrics: Dict[str, Any] = Field(..., description="Requested metrics")
    time_range: Dict[str, datetime] = Field(..., description="Time range for metrics")


class HealthCheckResponse(BaseModel):
    status: str = Field(..., description="Overall status")
    components: Dict[str, Dict[str, Any]] = Field(..., description="Component health status")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    version: str = Field(..., description="API version")


class ErrorResponse(BaseResponse):
    error_code: str = Field(..., description="Error code")
    error_details: Optional[Dict[str, Any]] = Field(None, description="Error details")
    trace_id: Optional[str] = Field(None, description="Trace ID for debugging")
