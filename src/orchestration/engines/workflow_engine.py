# Workflow engine
"""
Workflow Engine - Core orchestration engine for multi-agent workflows
"""
import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Awaitable
from uuid import uuid4

from azure.servicebus import ServiceBusMessage
from azure.servicebus.aio import ServiceBusClient
from pydantic import BaseModel, Field

from ...core.domain.entities.banking_entities import Customer, Account, Transaction
from ...core.domain.value_objects.agent_state import AgentState

logger = logging.getLogger(__name__)


class WorkflowStatus(Enum):
    """Workflow execution status"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"


class WorkflowStep(BaseModel):
    """Represents a step in a workflow"""

    step_id: str = Field(..., description="Unique step identifier")
    agent_name: str = Field(..., description="Name of the agent to execute")
    agent_config: Dict[str, Any] = Field(default_factory=dict)
    input_mapping: Dict[str, str] = Field(default_factory=dict)
    output_mapping: Dict[str, str] = Field(default_factory=dict)
    timeout_seconds: int = Field(default=30)
    retry_count: int = Field(default=3)
    depends_on: List[str] = Field(default_factory=list)

    class Config:
        arbitrary_types_allowed = True


class WorkflowDefinition(BaseModel):
    """Complete workflow definition"""

    workflow_id: str = Field(..., description="Unique workflow identifier")
    name: str = Field(..., description="Workflow name")
    version: str = Field(default="1.0.0")
    description: str = Field(default="")
    steps: List[WorkflowStep] = Field(default_factory=list)
    max_execution_time: int = Field(default=300)
    error_handling_policy: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        arbitrary_types_allowed = True


class WorkflowInstance(BaseModel):
    """Running instance of a workflow"""

    instance_id: str = Field(default_factory=lambda: str(uuid4()))
    workflow_id: str
    status: WorkflowStatus = Field(default=WorkflowStatus.PENDING)
    input_data: Dict[str, Any] = Field(default_factory=dict)
    output_data: Dict[str, Any] = Field(default_factory=dict)
    step_states: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_details: Optional[str] = None
    execution_context: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        arbitrary_types_allowed = True


class WorkflowEngine:
    """Main workflow orchestration engine"""

    def __init__(
        self,
        service_bus_connection_string: Optional[str] = None,
        redis_client: Optional[Any] = None,
        agent_registry: Optional[Any] = None,
    ):
        """Initialize workflow engine with dependencies"""
        self.service_bus_client = None
        if service_bus_connection_string:
            self.service_bus_client = ServiceBusClient.from_connection_string(
                service_bus_connection_string
            )

        self.redis_client = redis_client
        self.agent_registry = agent_registry or {}
        self.active_workflows: Dict[str, WorkflowInstance] = {}
        self.workflow_definitions: Dict[str, WorkflowDefinition] = {}
        self.execution_lock = asyncio.Lock()

        # Register built-in workflows
        self._register_builtin_workflows()

    async def register_workflow(self, definition: WorkflowDefinition) -> None:
        """Register a workflow definition"""
        async with self.execution_lock:
            self.workflow_definitions[definition.workflow_id] = definition
            logger.info(f"Registered workflow: {definition.name} (v{definition.version})")

    async def execute_workflow(
        self, workflow_id: str, input_data: Dict[str, Any], context: Optional[Dict[str, Any]] = None
    ) -> WorkflowInstance:
        """Execute a workflow with given input data"""
        if workflow_id not in self.workflow_definitions:
            raise ValueError(f"Workflow {workflow_id} not found")

        definition = self.workflow_definitions[workflow_id]
        instance = WorkflowInstance(
            workflow_id=workflow_id, input_data=input_data, execution_context=context or {}
        )

        async with self.execution_lock:
            self.active_workflows[instance.instance_id] = instance

        # Start workflow execution
        await self._execute_workflow_async(definition, instance)

        return instance

    async def _execute_workflow_async(
        self, definition: WorkflowDefinition, instance: WorkflowInstance
    ) -> None:
        """Execute workflow steps asynchronously"""
        try:
            instance.status = WorkflowStatus.RUNNING
            instance.started_at = datetime.now(timezone.utc)

            logger.info(f"Starting workflow {definition.name} - Instance: {instance.instance_id}")

            # Execute steps based on dependencies
            execution_graph = self._build_execution_graph(definition.steps)
            executed_steps = set()

            while len(executed_steps) < len(definition.steps):
                # Find steps whose dependencies are satisfied
                ready_steps = self._get_ready_steps(
                    definition.steps, execution_graph, executed_steps
                )

                if not ready_steps:
                    # Check for deadlock
                    if not self._has_pending_dependencies(definition.steps, executed_steps):
                        break
                    await asyncio.sleep(0.1)
                    continue

                # Execute ready steps in parallel
                tasks = []
                for step in ready_steps:
                    task = asyncio.create_task(self._execute_step(step, instance))
                    tasks.append(task)

                # Wait for all ready steps to complete
                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Update execution state
                for step, result in zip(ready_steps, results):
                    if isinstance(result, Exception):
                        logger.error(f"Step {step.step_id} failed: {result}")
                        await self._handle_step_failure(step, instance, str(result))
                    else:
                        executed_steps.add(step.step_id)
                        logger.info(f"Step {step.step_id} completed successfully")

            # Finalize workflow
            if instance.status == WorkflowStatus.RUNNING:
                instance.status = WorkflowStatus.COMPLETED
                instance.completed_at = datetime.now(timezone.utc)
                logger.info(f"Workflow {definition.name} completed successfully")

                # Publish completion event
                await self._publish_workflow_completion(instance)

        except asyncio.TimeoutError:
            instance.status = WorkflowStatus.TIMEOUT
            instance.error_details = "Workflow execution timeout"
            logger.error(f"Workflow {definition.name} timed out")

        except Exception as e:
            instance.status = WorkflowStatus.FAILED
            instance.error_details = str(e)
            logger.error(f"Workflow {definition.name} failed: {e}")

        finally:
            # Clean up
            async with self.execution_lock:
                if instance.instance_id in self.active_workflows:
                    del self.active_workflows[instance.instance_id]

    async def _execute_step(self, step: WorkflowStep, instance: WorkflowInstance) -> Dict[str, Any]:
        """Execute a single workflow step"""
        step_start_time = datetime.now(timezone.utc)

        try:
            # Get agent from registry
            agent = self.agent_registry.get(step.agent_name)
            if not agent:
                raise ValueError(f"Agent {step.agent_name} not found in registry")

            # Prepare step input
            step_input = self._prepare_step_input(step, instance)

            # Execute agent with timeout
            async with asyncio.timeout(step.timeout_seconds):
                step_output = await agent.execute(step_input)

            # Process step output
            processed_output = self._process_step_output(step, step_output, instance)

            # Update step state
            instance.step_states[step.step_id] = {
                "status": "completed",
                "output": processed_output,
                "start_time": step_start_time.isoformat(),
                "end_time": datetime.now(timezone.utc).isoformat(),
                "duration_ms": (datetime.now(timezone.utc) - step_start_time).total_seconds() * 1000,
            }

            # Map output to workflow context
            for output_key, context_key in step.output_mapping.items():
                if output_key in processed_output:
                    instance.output_data[context_key] = processed_output[output_key]

            return processed_output

        except Exception as e:
            # Handle step failure with retries
            await self._handle_step_retry(step, instance, e)
            raise

    def _build_execution_graph(self, steps: List[WorkflowStep]) -> Dict[str, List[str]]:
        """Build dependency graph for workflow steps"""
        graph = {step.step_id: step.depends_on for step in steps}
        return graph

    def _get_ready_steps(
        self, steps: List[WorkflowStep], graph: Dict[str, List[str]], executed_steps: set
    ) -> List[WorkflowStep]:
        """Get steps that are ready for execution"""
        ready_steps = []

        for step in steps:
            if step.step_id in executed_steps:
                continue

            # Check if all dependencies are satisfied
            dependencies_satisfied = all(dep in executed_steps for dep in graph[step.step_id])

            if dependencies_satisfied:
                ready_steps.append(step)

        return ready_steps

    def _prepare_step_input(self, step: WorkflowStep, instance: WorkflowInstance) -> Dict[str, Any]:
        """Prepare input data for a step"""
        step_input = step.agent_config.copy()

        # Map inputs from workflow context
        for context_key, input_key in step.input_mapping.items():
            if context_key in instance.input_data:
                step_input[input_key] = instance.input_data[context_key]
            elif context_key in instance.output_data:
                step_input[input_key] = instance.output_data[context_key]

        # Add execution context
        step_input["workflow_context"] = {
            "workflow_id": instance.workflow_id,
            "instance_id": instance.instance_id,
            "step_id": step.step_id,
            "execution_context": instance.execution_context,
        }

        return step_input

    def _process_step_output(
        self, step: WorkflowStep, step_output: Dict[str, Any], instance: WorkflowInstance
    ) -> Dict[str, Any]:
        """Process and validate step output"""
        # Add metadata to output
        processed_output = step_output.copy()
        processed_output["_metadata"] = {
            "step_id": step.step_id,
            "agent_name": step.agent_name,
            "processed_at": datetime.now(timezone.utc).isoformat(),
        }

        return processed_output

    async def _handle_step_failure(
        self, step: WorkflowStep, instance: WorkflowInstance, error: str
    ) -> None:
        """Handle step failure according to error handling policy"""
        # Update step state
        instance.step_states[step.step_id] = {
            "status": "failed",
            "error": error,
            "retry_count": step.retry_count,
        }

        # Check error handling policy
        error_policy = instance.execution_context.get("error_handling_policy", "continue")

        if error_policy == "abort":
            instance.status = WorkflowStatus.FAILED
            instance.error_details = f"Step {step.step_id} failed: {error}"
            raise Exception(instance.error_details)

    async def _handle_step_retry(
        self, step: WorkflowStep, instance: WorkflowInstance, error: Exception
    ) -> None:
        """Handle step retry logic"""
        current_retry = instance.step_states.get(step.step_id, {}).get("retry_count", 0)

        if current_retry < step.retry_count:
            # Schedule retry
            await asyncio.sleep(2**current_retry)  # Exponential backoff
            logger.info(f"Retrying step {step.step_id} (attempt {current_retry + 1})")
        else:
            logger.error(f"Step {step.step_id} failed after {step.retry_count} retries")

    async def _publish_workflow_completion(self, instance: WorkflowInstance) -> None:
        """Publish workflow completion event to Service Bus"""
        if not self.service_bus_client:
            return

        async with self.service_bus_client:
            sender = self.service_bus_client.get_topic_sender(topic_name="workflow-events")

            event_message = ServiceBusMessage(
                body=json.dumps(
                    {
                        "event_type": "workflow_completed",
                        "workflow_id": instance.workflow_id,
                        "instance_id": instance.instance_id,
                        "status": instance.status.value,
                        "completed_at": (
                            instance.completed_at.isoformat() if instance.completed_at else None
                        ),
                        "output_data": instance.output_data,
                    }
                ),
                application_properties={
                    "message_type": "workflow_event",
                    "workflow_id": instance.workflow_id,
                },
            )

            await sender.send_messages(event_message)

    def _has_pending_dependencies(self, steps: List[WorkflowStep], executed_steps: set) -> bool:
        """Check if there are steps with pending dependencies"""
        for step in steps:
            if step.step_id in executed_steps:
                continue

            # Check if this step has any dependencies that haven't been executed
            for dep in step.depends_on:
                if dep not in executed_steps:
                    return True

        return False

    def _register_builtin_workflows(self) -> None:
        """Register built-in banking workflows"""
        # This will be populated by workflow definitions from workflows/
        pass

    async def get_workflow_status(self, instance_id: str) -> Optional[WorkflowInstance]:
        """Get status of a workflow instance"""
        async with self.execution_lock:
            return self.active_workflows.get(instance_id)

    async def cancel_workflow(self, instance_id: str) -> bool:
        """Cancel a running workflow"""
        async with self.execution_lock:
            if instance_id in self.active_workflows:
                instance = self.active_workflows[instance_id]
                instance.status = WorkflowStatus.CANCELLED
                instance.completed_at = datetime.now(timezone.utc)
                return True
            return False
