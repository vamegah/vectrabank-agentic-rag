# Chat endpoint
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.responses import JSONResponse
import asyncio
import uuid

from src.api.v1.schemas.requests import ChatRequest
from src.api.v1.schemas.responses import (
    ChatResponse,
    ErrorResponse,
    ResponseStatus,
    ConversationHistory,
)
from src.api.v1.dependencies.auth import get_current_user, require_roles, require_scopes, rate_limit
from src.api.v1.dependencies.agents import get_agent_service, validate_agent_availability
from src.core.application.services.agent_orchestration import AgentOrchestrationService
from src.monitoring.metrics.performance_metrics import PerformanceMetrics

router = APIRouter(prefix="/v1/chat", tags=["chat"])


# Rate limiting: 60 requests per minute for chat
@router.post(
    "/conversation",
    response_model=ChatResponse,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
    summary="Start or continue a conversation",
    description="""
    Process a banking-related customer query using the multi-agent RAG system.
    
    The system will:
    1. Route to appropriate specialized agents
    2. Retrieve relevant banking information
    3. Generate accurate, compliant responses
    4. Maintain conversation context
    """,
)
async def chat(
    request: ChatRequest,
    background_tasks: BackgroundTasks,
    current_user: Dict[str, Any] = Depends(get_current_user),
    rate_limiter: Dict[str, Any] = Depends(rate_limit(60)),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Process customer chat message"""

    try:
        # Add user context to request
        request.context.update(
            {
                "user_id": current_user.get("user_id"),
                "user_roles": current_user.get("roles", []),
                "auth_method": current_user.get("auth_method"),
            }
        )

        # Record metrics
        metrics = PerformanceMetrics()
        metrics.record_request("chat_endpoint")

        # Process the chat request
        result = await agent_service.process_chat_request(request)

        # Record successful response
        metrics.record_success("chat_endpoint", result.get("processing_time_ms", 0))

        # Prepare response
        response = ChatResponse(
            status=ResponseStatus.SUCCESS,
            message="Message processed successfully",
            request_id=request.request_id,
            response=result["response"],
            conversation_id=result["conversation_id"],
            agent_type=result["agent_type"],
            confidence_score=result["confidence_score"],
            sources=result.get("sources", []),
            suggested_actions=result.get("suggested_actions", []),
            metadata=result.get("metadata", {}),
            processing_time_ms=result.get("processing_time_ms"),
        )

        # Background task: Log conversation
        background_tasks.add_task(_log_conversation, request, response, current_user)

        return response

    except HTTPException:
        raise
    except Exception as e:
        # Record error
        metrics = PerformanceMetrics()
        metrics.record_error("chat_endpoint", str(e))

        error_response = ErrorResponse(
            status=ResponseStatus.ERROR,
            message=f"Failed to process chat request: {str(e)}",
            request_id=request.request_id,
            error_code="CHAT_PROCESSING_ERROR",
            error_details={"error": str(e)},
        )

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=error_response.model_dump()
        )


@router.get(
    "/conversation/{conversation_id}",
    response_model=ConversationHistory,
    summary="Get conversation history",
    description="Retrieve the complete history of a conversation",
)
async def get_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(require_scopes(["chat.history"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Retrieve conversation history"""

    try:
        # Verify user owns this conversation
        history = await agent_service.get_conversation_history(conversation_id)

        if not history:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )

        # Check ownership (simplified - in production, use proper authorization)
        if history.get("user_id") != current_user.get("user_id"):
            if "admin" not in current_user.get("roles", []):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

        return ConversationHistory(**history)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve conversation: {str(e)}",
        )


@router.delete(
    "/conversation/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete conversation",
    description="Permanently delete a conversation history",
)
async def delete_conversation(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(require_scopes(["chat.delete"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Delete conversation history"""

    try:
        # Check if conversation exists and user has permission
        history = await agent_service.get_conversation_history(conversation_id)

        if not history:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )

        # Check ownership
        if history.get("user_id") != current_user.get("user_id"):
            if "admin" not in current_user.get("roles", []):
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")

        # Delete conversation
        await agent_service.delete_conversation(conversation_id)

        # Record deletion in audit log
        metrics = PerformanceMetrics()
        metrics.record_audit_event(
            "conversation_deleted",
            {
                "conversation_id": conversation_id,
                "user_id": current_user.get("user_id"),
                "timestamp": str(uuid.uuid4()),
            },
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete conversation: {str(e)}",
        )


@router.post(
    "/stream",
    summary="Stream chat responses",
    description="Stream chat responses in real-time using Server-Sent Events",
)
async def stream_chat(
    request: ChatRequest, current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Stream chat responses using SSE"""

    from fastapi.responses import StreamingResponse

    async def event_generator():
        """Generate Server-Sent Events"""
        try:
            # Initial response
            yield {"event": "status", "data": "Processing your request..."}

            # Simulate streaming response (in production, connect to actual stream)
            agent_service = await get_agent_service()
            async for chunk in agent_service.stream_chat_response(request):
                yield {"event": "chunk", "data": chunk}

            # Final response
            yield {"event": "complete", "data": "Response complete"}

        except Exception as e:
            yield {"event": "error", "data": f"Error: {str(e)}"}

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # Disable buffering for nginx
        },
    )


@router.get(
    "/suggestions/{conversation_id}",
    response_model=Dict[str, Any],
    summary="Get conversation suggestions",
    description="Get suggested next actions or questions based on conversation context",
)
async def get_suggestions(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Get suggested next actions"""

    try:
        suggestions = await agent_service.get_conversation_suggestions(conversation_id)

        return {
            "status": "success",
            "conversation_id": conversation_id,
            "suggestions": suggestions,
            "timestamp": str(uuid.uuid4()),
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get suggestions: {str(e)}",
        )


async def _log_conversation(request: ChatRequest, response: ChatResponse, user: Dict[str, Any]):
    """Background task to log conversation details"""

    try:
        # In production, log to structured logging system
        from src.monitoring.logging.structured_logging import StructuredLogger

        logger = StructuredLogger("chat_endpoint")

        log_data = {
            "request_id": request.request_id,
            "conversation_id": response.conversation_id,
            "user_id": user.get("user_id"),
            "message": request.message[:100],  # Truncate for logging
            "response_preview": response.response[:100],
            "agent_type": response.agent_type,
            "confidence_score": response.confidence_score,
            "processing_time_ms": response.processing_time_ms,
            "timestamp": str(uuid.uuid4()),
        }

        logger.info("Conversation processed", extra=log_data)

    except Exception as e:
        # Don't let logging errors affect the main response
        pass
