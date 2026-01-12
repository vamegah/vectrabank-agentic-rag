# Agents dependency
from typing import Optional, Dict, Any
from fastapi import Depends, HTTPException
from functools import lru_cache

from grpc import Status

from src.core.application.services.enhanced_orchestration_service import EnhancedSKOrchestrationService as AgentOrchestrationService
from src.core.application.services.state_manager import StateManager
from src.agents.factories.agent_factory import AgentFactory
from src.orchestration.engines.workflow_engine import WorkflowEngine


@lru_cache()
def get_agent_factory() -> AgentFactory:
    """Dependency injection for AgentFactory"""
    return AgentFactory()


@lru_cache()
def get_state_manager() -> StateManager:
    """Dependency injection for StateManager"""
    return StateManager()


@lru_cache()
def get_workflow_engine() -> WorkflowEngine:
    """Dependency injection for WorkflowEngine"""
    return WorkflowEngine()


async def get_agent_service(
    agent_type: Optional[str] = None,
    agent_factory: AgentFactory = Depends(get_agent_factory),
    state_manager: StateManager = Depends(get_state_manager),
) -> AgentOrchestrationService:
    """Dependency injection for AgentOrchestrationService"""
    return AgentOrchestrationService(agent_factory=agent_factory, state_manager=state_manager)


async def get_orchestration_service(
    workflow_engine: WorkflowEngine = Depends(get_workflow_engine),
    state_manager: StateManager = Depends(get_state_manager),
) -> AgentOrchestrationService:
    """Dependency injection for OrchestrationService"""
    return AgentOrchestrationService(workflow_engine=workflow_engine, state_manager=state_manager)


async def validate_agent_availability(
    agent_type: str, agent_service: AgentOrchestrationService = Depends(get_agent_service)
) -> Dict[str, Any]:
    """Validate if agent is available and healthy"""
    try:
        agent_info = await agent_service.get_agent_info(agent_type)

        if agent_info.get("status") != "active":
            raise HTTPException(
                status_code=Status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Agent {agent_type} is not available",
            )

        if agent_info.get("current_load", 0) >= agent_info.get("max_capacity", 1):
            raise HTTPException(
                status_code=Status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Agent {agent_type} is at capacity",
            )

        return agent_info

    except Exception as e:
        raise HTTPException(
            status_code=Status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to validate agent: {str(e)}",
        )
