# Coordinator agent
"""
Coordinator Agent for managing multi-agent workflows and collaboration.
"""
from typing import Dict, List, Any, Optional, Set
import asyncio
from datetime import datetime, timezone
import json
from enum import Enum

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent
import logging

logger = logging.getLogger(__name__)


class WorkflowState(Enum):
    """Workflow execution states."""

    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class WorkflowStep(BaseModel):
    """Represents a step in a workflow."""

    step_id: str
    agent_id: str
    input_template: Dict[str, Any]
    expected_output: Optional[Dict[str, Any]] = None
    timeout_seconds: int = 30
    retry_count: int = 3
    dependencies: List[str] = []
    is_parallel: bool = False


class WorkflowDefinition(BaseModel):
    """Definition of a multi-agent workflow."""

    workflow_id: str
    name: str
    description: str
    steps: List[WorkflowStep]
    max_execution_time: int = 300  # 5 minutes default
    created_at: datetime = datetime.now(timezone.utc)
    version: str = "1.0"


class CoordinatorAgent(BaseAgent):
    """
    Coordinator agent that orchestrates multi-agent workflows.

    Responsibilities:
    - Managing workflow definitions
    - Executing multi-agent workflows
    - Handling dependencies between agents
    - Monitoring workflow execution
    - Error handling and retries
    """

    def __init__(
        self,
        agent_id: str = "coordinator_001",
        name: str = "Workflow Coordinator",
        description: str = "Orchestrates multi-agent workflows for banking operations",
        **kwargs,
    ):
        """
        Initialize Coordinator Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.COORDINATOR,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            **kwargs,
        )

        # Workflow management
        self._workflows: Dict[str, WorkflowDefinition] = {}
        self._active_executions: Dict[str, Dict[str, Any]] = {}
        self._agent_registry: Dict[str, BaseAgent] = {}

        # Default workflows
        self._register_default_workflows()

    def _register_default_workflows(self):
        """Register default banking workflows."""
        # Customer onboarding workflow
        onboarding_workflow = WorkflowDefinition(
            workflow_id="customer_onboarding_v1",
            name="Customer Onboarding",
            description="Complete customer onboarding workflow including KYC, account creation, and initial setup",
            steps=[
                WorkflowStep(
                    step_id="kyc_verification",
                    agent_id="kyc_agent_001",
                    input_template={
                        "customer_data": "{{customer_data}}",
                        "documents": "{{documents}}",
                    },
                    timeout_seconds=60,
                ),
                WorkflowStep(
                    step_id="fraud_check",
                    agent_id="fraud_detection_001",
                    input_template={
                        "customer_id": "{{customer_data.id}}",
                        "transaction_history": "[]",
                    },
                    dependencies=["kyc_verification"],
                    timeout_seconds=45,
                ),
                WorkflowStep(
                    step_id="account_creation",
                    agent_id="account_agent_001",
                    input_template={
                        "customer_id": "{{customer_data.id}}",
                        "account_type": "{{account_type}}",
                    },
                    dependencies=["fraud_check"],
                    timeout_seconds=30,
                ),
                WorkflowStep(
                    step_id="welcome_communication",
                    agent_id="support_agent_001",
                    input_template={
                        "customer_id": "{{customer_data.id}}",
                        "account_details": "{{account_details}}",
                    },
                    dependencies=["account_creation"],
                    timeout_seconds=20,
                ),
            ],
        )

        self.register_workflow(onboarding_workflow)

    def register_agent(self, agent: BaseAgent):
        """
        Register an agent with the coordinator.

        Args:
            agent: Agent instance to register
        """
        self._agent_registry[agent.agent_id] = agent
        logger.info(f"Registered agent: {agent.agent_id} ({agent.agent_type})")

    def register_workflow(self, workflow: WorkflowDefinition):
        """
        Register a workflow definition.

        Args:
            workflow: Workflow definition
        """
        self._workflows[workflow.workflow_id] = workflow
        logger.info(f"Registered workflow: {workflow.workflow_id} - {workflow.name}")

    async def execute_workflow(
        self,
        workflow_id: str,
        initial_input: Dict[str, Any],
        context: Optional[AgentContext] = None,
    ) -> AgentResponse:
        """
        Execute a registered workflow.

        Args:
            workflow_id: ID of the workflow to execute
            initial_input: Initial input data for the workflow
            context: Agent context

        Returns:
            AgentResponse with execution results
        """
        start_time = datetime.now(timezone.utc)

        if workflow_id not in self._workflows:
            return AgentResponse(
                success=False,
                error=f"Workflow {workflow_id} not found",
                agent_id=self.agent_id,
                execution_time=0.0,
                timestamp=start_time,
            )

        workflow = self._workflows[workflow_id]
        execution_id = f"{workflow_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

        # Initialize execution tracking
        self._active_executions[execution_id] = {
            "workflow": workflow,
            "state": WorkflowState.RUNNING,
            "start_time": start_time,
            "steps_completed": 0,
            "steps_failed": 0,
            "results": {},
            "context": context or AgentContext(conversation_id=execution_id),
        }

        try:
            logger.info(f"Starting workflow execution: {execution_id}")

            # Execute workflow steps
            results = await self._execute_workflow_steps(
                workflow, initial_input, execution_id, context
            )

            # Calculate execution time
            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            # Update execution state
            self._active_executions[execution_id]["state"] = WorkflowState.COMPLETED
            self._active_executions[execution_id]["results"] = results

            return AgentResponse(
                success=True,
                data={
                    "execution_id": execution_id,
                    "workflow_id": workflow_id,
                    "results": results,
                    "execution_time": execution_time,
                    "steps_completed": len(results),
                    "status": "completed",
                },
                agent_id=self.agent_id,
                execution_time=execution_time,
                next_actions=["notify_completion", "generate_report"],
            )

        except Exception as e:
            logger.error(f"Workflow execution failed: {e}")
            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            self._active_executions[execution_id]["state"] = WorkflowState.FAILED

            return AgentResponse(
                success=False,
                error=f"Workflow execution failed: {str(e)}",
                agent_id=self.agent_id,
                execution_time=execution_time,
                next_actions=["retry_workflow", "escalate_to_human"],
            )

    async def _execute_workflow_steps(
        self,
        workflow: WorkflowDefinition,
        initial_input: Dict[str, Any],
        execution_id: str,
        context: Optional[AgentContext],
    ) -> Dict[str, Any]:
        """
        Execute individual workflow steps.

        Args:
            workflow: Workflow definition
            initial_input: Initial input data
            execution_id: Execution identifier
            context: Agent context

        Returns:
            Dictionary of step results
        """
        results = {}
        pending_steps = {step.step_id: step for step in workflow.steps}
        completed_steps = set()

        while pending_steps:
            # Find steps whose dependencies are satisfied
            executable_steps = [
                step
                for step in pending_steps.values()
                if all(dep in completed_steps for dep in step.dependencies)
            ]

            if not executable_steps:
                # Deadlock detection
                logger.error(f"Workflow deadlock detected in execution {execution_id}")
                raise RuntimeError(
                    "Workflow deadlock: no executable steps and dependencies not satisfied"
                )

            # Execute steps (parallel if specified)
            execution_tasks = []
            for step in executable_steps:
                if step.is_parallel:
                    # Execute in parallel
                    task = self._execute_workflow_step(
                        step, initial_input, results, execution_id, context
                    )
                    execution_tasks.append((step.step_id, task))
                else:
                    # Execute sequentially
                    result = await self._execute_workflow_step(
                        step, initial_input, results, execution_id, context
                    )
                    results[step.step_id] = result
                    completed_steps.add(step.step_id)
                    del pending_steps[step.step_id]

            # Wait for parallel tasks
            if execution_tasks:
                step_results = await asyncio.gather(
                    *[task for _, task in execution_tasks], return_exceptions=True
                )

                for (step_id, _), result in zip(execution_tasks, step_results):
                    if isinstance(result, Exception):
                        logger.error(f"Parallel step {step_id} failed: {result}")
                        results[step_id] = {"error": str(result), "success": False}
                    else:
                        results[step_id] = result

                    completed_steps.add(step_id)
                    del pending_steps[step_id]

            # Update execution tracking
            self._active_executions[execution_id]["steps_completed"] = len(completed_steps)

        return results

    async def _execute_workflow_step(
        self,
        step: WorkflowStep,
        initial_input: Dict[str, Any],
        previous_results: Dict[str, Any],
        execution_id: str,
        context: Optional[AgentContext],
    ) -> Dict[str, Any]:
        """
        Execute a single workflow step.

        Args:
            step: Workflow step definition
            initial_input: Initial input data
            previous_results: Results from previous steps
            execution_id: Execution identifier
            context: Agent context

        Returns:
            Step execution result
        """
        logger.info(f"Executing step {step.step_id} with agent {step.agent_id}")

        # Prepare input data by merging initial input and previous results
        input_data = self._prepare_step_input(step.input_template, initial_input, previous_results)

        # Get the agent
        if step.agent_id not in self._agent_registry:
            raise ValueError(f"Agent {step.agent_id} not registered with coordinator")

        agent = self._agent_registry[step.agent_id]

        # Create message for the agent
        message = AgentMessage(
            sender=self.agent_id,
            recipient=step.agent_id,
            content=input_data,
            context=context,
            message_type="workflow_step",
            metadata={
                "workflow_execution_id": execution_id,
                "step_id": step.step_id,
                "timeout_seconds": step.timeout_seconds,
            },
        )

        # Execute with retries
        for attempt in range(step.retry_count):
            try:
                # Set timeout for agent execution
                response = await asyncio.wait_for(
                    agent.process(message), timeout=step.timeout_seconds
                )

                if response.success:
                    logger.info(f"Step {step.step_id} completed successfully")
                    return {
                        "success": True,
                        "data": response.data,
                        "agent_response": response.model_dump(),
                        "attempt": attempt + 1,
                    }
                else:
                    logger.warning(
                        f"Step {step.step_id} attempt {attempt + 1} failed: {response.error}"
                    )

            except asyncio.TimeoutError:
                logger.warning(f"Step {step.step_id} attempt {attempt + 1} timed out")
            except Exception as e:
                logger.error(f"Step {step.step_id} attempt {attempt + 1} raised exception: {e}")

            # Wait before retry (exponential backoff)
            if attempt < step.retry_count - 1:
                wait_time = 2**attempt  # Exponential backoff
                await asyncio.sleep(wait_time)

        # All retries failed
        raise RuntimeError(f"Step {step.step_id} failed after {step.retry_count} attempts")

    def _prepare_step_input(
        self,
        template: Dict[str, Any],
        initial_input: Dict[str, Any],
        previous_results: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Prepare input data for a workflow step using template.

        Args:
            template: Input template with placeholders
            initial_input: Initial input data
            previous_results: Results from previous steps

        Returns:
            Prepared input data
        """
        # Convert template to string for processing
        template_str = json.dumps(template)

        # Replace placeholders from initial input
        for key, value in initial_input.items():
            placeholder = f"{{{{{key}}}}}"
            if placeholder in template_str:
                template_str = template_str.replace(placeholder, json.dumps(value))

        # Replace placeholders from previous results
        for step_id, result in previous_results.items():
            if isinstance(result, dict) and "data" in result:
                for key, value in result["data"].items():
                    placeholder = f"{{{{{step_id}.{key}}}}}"
                    if placeholder in template_str:
                        template_str = template_str.replace(placeholder, json.dumps(value))

        # Parse back to dict
        return json.loads(template_str)

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process incoming messages.

        Args:
            message: AgentMessage to process

        Returns:
            AgentResponse
        """
        start_time = datetime.now(timezone.utc)

        try:
            content = message.content

            if isinstance(content, dict):
                action = content.get("action", "")

                if action == "execute_workflow":
                    workflow_id = content.get("workflow_id")
                    initial_input = content.get("input", {})

                    response = await self.execute_workflow(
                        workflow_id, initial_input, message.context
                    )

                elif action == "register_agent":
                    # This would require agent instance in content
                    response = AgentResponse(
                        success=False,
                        error="Agent registration requires direct method call",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                elif action == "get_workflow_status":
                    execution_id = content.get("execution_id")
                    if execution_id in self._active_executions:
                        execution = self._active_executions[execution_id]
                        response = AgentResponse(
                            success=True,
                            data=execution,
                            agent_id=self.agent_id,
                            execution_time=(
                                datetime.now(timezone.utc) - start_time
                            ).total_seconds(),
                        )
                    else:
                        response = AgentResponse(
                            success=False,
                            error=f"Execution {execution_id} not found",
                            agent_id=self.agent_id,
                            execution_time=(
                                datetime.now(timezone.utc) - start_time
                            ).total_seconds(),
                        )

                else:
                    response = AgentResponse(
                        success=False,
                        error=f"Unknown action: {action}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        next_actions=["list_available_actions"],
                    )
            else:
                response = AgentResponse(
                    success=False,
                    error="Message content must be a dictionary",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                )

            return response

        except Exception as e:
            return await self.handle_error(e, message)

    def get_workflow_status(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a workflow execution."""
        return self._active_executions.get(execution_id)

    def list_workflows(self) -> List[Dict[str, Any]]:
        """List all registered workflows."""
        return [
            {
                "workflow_id": wf.workflow_id,
                "name": wf.name,
                "description": wf.description,
                "steps_count": len(wf.steps),
                "version": wf.version,
            }
            for wf in self._workflows.values()
        ]

    def list_registered_agents(self) -> List[Dict[str, Any]]:
        """List all registered agents."""
        return [
            {
                "agent_id": agent.agent_id,
                "name": agent.name,
                "type": agent.agent_type.value,
                "capabilities": [c.value for c in agent.capabilities],
            }
            for agent in self._agent_registry.values()
        ]
