# Agents endpoint
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import JSONResponse

from src.api.v1.schemas.requests import AgentQueryRequest
from src.api.v1.schemas.responses import (
    AgentQueryResponse,
    AgentInfo,
    ResponseStatus,
    ErrorResponse,
)
from src.api.v1.dependencies.auth import get_current_user, require_roles, require_scopes
from src.api.v1.dependencies.agents import (
    get_agent_factory,
    get_agent_service,
    validate_agent_availability,
)
from src.core.application.services.agent_orchestration import AgentOrchestrationService
from src.agents.factories.agent_factory import AgentFactory

router = APIRouter(prefix="/v1/agents", tags=["agents"])


@router.get(
    "",
    response_model=List[AgentInfo],
    summary="List all available agents",
    description="Get information about all available agents in the system",
)
async def list_agents(
    status_filter: Optional[str] = Query(None, regex="^(active|idle|busy|error|offline)$"),
    type_filter: Optional[str] = Query(None),
    current_user: Dict[str, Any] = Depends(require_scopes(["agents.view"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """List all available agents with optional filtering"""

    try:
        agents = await agent_service.list_agents()

        # Apply filters
        if status_filter:
            agents = [a for a in agents if a.get("status") == status_filter]

        if type_filter:
            agents = [a for a in agents if a.get("agent_type") == type_filter]

        return [AgentInfo(**agent) for agent in agents]

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list agents: {str(e)}",
        )


@router.get(
    "/{agent_id}",
    response_model=AgentInfo,
    summary="Get agent details",
    description="Get detailed information about a specific agent",
)
async def get_agent(
    agent_id: str,
    current_user: Dict[str, Any] = Depends(require_scopes(["agents.view"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Get detailed information about a specific agent"""

    try:
        agent_info = await agent_service.get_agent_details(agent_id)

        if not agent_info:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")

        return AgentInfo(**agent_info)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent details: {str(e)}",
        )


@router.post(
    "/query",
    response_model=AgentQueryResponse,
    responses={
        400: {"model": ErrorResponse},
        401: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
    },
    summary="Query a specific agent",
    description="Send a direct query to a specific agent type",
)
async def query_agent(
    request: AgentQueryRequest,
    current_user: Dict[str, Any] = Depends(require_scopes(["agents.query"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Query a specific agent directly"""

    try:
        # Validate agent availability
        await validate_agent_availability(request.agent_type, agent_service)

        # Add user context
        request.parameters.update(
            {"user_id": current_user.get("user_id"), "user_roles": current_user.get("roles", [])}
        )

        # Process query
        result = await agent_service.query_agent(
            agent_type=request.agent_type,
            query=request.query,
            parameters=request.parameters,
            timeout_seconds=request.timeout_seconds,
        )

        response = AgentQueryResponse(
            status=ResponseStatus.SUCCESS,
            message="Agent query processed successfully",
            request_id=request.request_id,
            agent_response=result["response"],
            agent_id=result["agent_id"],
            agent_type=result["agent_type"],
            reasoning=result.get("reasoning"),
            data_used=result.get("data_used", []),
            processing_time_ms=result.get("processing_time_ms"),
        )

        return response

    except HTTPException:
        raise
    except Exception as e:
        error_response = ErrorResponse(
            status=ResponseStatus.ERROR,
            message=f"Failed to query agent: {str(e)}",
            request_id=request.request_id,
            error_code="AGENT_QUERY_ERROR",
            error_details={"error": str(e)},
        )

        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=error_response.model_dump()
        )


@router.post(
    "/{agent_id}/control",
    response_model=Dict[str, Any],
    summary="Control agent state",
    description="Start, stop, restart, pause, or resume an agent",
)
async def control_agent(
    agent_id: str,
    action: str = Query(..., regex="^(start|stop|restart|pause|resume|status)$"),
    parameters: Optional[Dict[str, Any]] = None,
    current_user: Dict[str, Any] = Depends(require_roles(["admin", "agent_manager"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Control agent state (admin only)"""

    try:
        if action == "status":
            status_info = await agent_service.get_agent_status(agent_id)
            return {"status": "success", "agent_id": agent_id, "agent_status": status_info}

        # Perform control action
        result = await agent_service.control_agent(
            agent_id=agent_id, action=action, parameters=parameters or {}
        )

        return {
            "status": "success",
            "agent_id": agent_id,
            "action": action,
            "result": result,
            "message": f"Agent {agent_id} {action} command executed",
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to control agent: {str(e)}",
        )


@router.get(
    "/{agent_id}/metrics",
    response_model=Dict[str, Any],
    summary="Get agent metrics",
    description="Get performance metrics for a specific agent",
)
async def get_agent_metrics(
    agent_id: str,
    time_range: str = Query("1h", regex="^(1h|6h|24h|7d|30d)$"),
    current_user: Dict[str, Any] = Depends(require_scopes(["agents.metrics"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Get agent performance metrics"""

    try:
        metrics = await agent_service.get_agent_metrics(agent_id=agent_id, time_range=time_range)

        return {
            "status": "success",
            "agent_id": agent_id,
            "time_range": time_range,
            "metrics": metrics,
            "timestamp": str(uuid.uuid4()),
        }

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent metrics: {str(e)}",
        )


@router.post(
    "/batch/query",
    response_model=List[AgentQueryResponse],
    summary="Batch query agents",
    description="Send multiple queries to different agents in parallel",
)
async def batch_query_agents(
    requests: List[AgentQueryRequest],
    current_user: Dict[str, Any] = Depends(require_scopes(["agents.batch"])),
    agent_service: AgentOrchestrationService = Depends(get_agent_service),
):
    """Execute multiple agent queries in parallel"""

    try:
        import asyncio

        # Process all queries in parallel
        tasks = []
        for req in requests:
            task = agent_service.query_agent(
                agent_type=req.agent_type,
                query=req.query,
                parameters=req.parameters,
                timeout_seconds=req.timeout_seconds,
            )
            tasks.append(task)

        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Format responses
        responses = []
        for req, result in zip(requests, results):
            if isinstance(result, Exception):
                response = AgentQueryResponse(
                    status=ResponseStatus.ERROR,
                    message=f"Error: {str(result)}",
                    request_id=req.request_id,
                    agent_response="",
                    agent_id="",
                    agent_type=req.agent_type,
                    processing_time_ms=None,
                )
            else:
                response = AgentQueryResponse(
                    status=ResponseStatus.SUCCESS,
                    message="Agent query processed successfully",
                    request_id=req.request_id,
                    agent_response=result["response"],
                    agent_id=result["agent_id"],
                    agent_type=result["agent_type"],
                    reasoning=result.get("reasoning"),
                    data_used=result.get("data_used", []),
                    processing_time_ms=result.get("processing_time_ms"),
                )
            responses.append(response)

        return responses

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to execute batch query: {str(e)}",
        )


@router.get(
    "/types/capabilities",
    response_model=Dict[str, List[str]],
    summary="Get agent capabilities",
    description="Get capabilities of all agent types",
)
async def get_agent_capabilities(
    current_user: Dict[str, Any] = Depends(get_current_user),
    agent_factory: AgentFactory = Depends(get_agent_factory),
):
    """Get capabilities of all available agent types"""

    try:
        capabilities = await agent_factory.get_agent_capabilities()
        return capabilities

    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get agent capabilities: {str(e)}",
        )
