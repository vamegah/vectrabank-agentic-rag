# Saga orchestration pattern
"""
Saga Pattern - Manage distributed transactions with compensation
"""
import asyncio
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Dict, Any, Optional, Callable
from uuid import uuid4

from ..engines.workflow_engine import WorkflowEngine, WorkflowStep, WorkflowDefinition

logger = logging.getLogger(__name__)


class SagaStatus(Enum):
    """Saga execution status"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    COMPENSATING = "compensating"
    COMPENSATED = "compensated"
    FAILED = "failed"


class SagaStepType(Enum):
    """Types of saga steps"""

    TRANSACTION = "transaction"
    COMPENSATION = "compensation"
    APPROVAL = "approval"
    NOTIFICATION = "notification"


@dataclass
class SagaStep:
    """A step in a saga"""

    step_id: str
    name: str
    step_type: SagaStepType
    agent_name: str
    agent_config: Dict[str, Any] = field(default_factory=dict)
    compensation_step_id: Optional[str] = None
    approval_required: bool = False
    timeout_seconds: int = 30
    retry_count: int = 3
    depends_on: List[str] = field(default_factory=list)


@dataclass
class SagaDefinition:
    """Complete saga definition"""

    saga_id: str
    name: str
    description: str = ""
    steps: List[SagaStep] = field(default_factory=list)
    compensation_policy: str = "forward"  # forward, backward, custom
    max_duration_seconds: int = 300
    requires_human_approval: bool = False


class SagaInstance:
    """Running instance of a saga"""

    def __init__(self, saga_id: str, definition: SagaDefinition, input_data: Dict[str, Any]):
        self.instance_id = str(uuid4())
        self.saga_id = saga_id
        self.definition = definition
        self.status = SagaStatus.PENDING
        self.input_data = input_data
        self.output_data: Dict[str, Any] = {}
        self.compensation_log: List[Dict[str, Any]] = []
        self.step_results: Dict[str, Dict[str, Any]] = {}
        self.created_at = datetime.now(timezone.utc)
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.error: Optional[str] = None
        self.current_step: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert instance to dictionary"""
        return {
            "instance_id": self.instance_id,
            "saga_id": self.saga_id,
            "status": self.status.value,
            "current_step": self.current_step,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "error": self.error,
            "step_results": self.step_results,
            "compensation_log": self.compensation_log,
        }


class SagaOrchestrator:
    """Orchestrator for saga pattern"""

    def __init__(
        self, workflow_engine: WorkflowEngine, service_bus_connection_string: Optional[str] = None
    ):
        self.workflow_engine = workflow_engine
        self.service_bus_connection_string = service_bus_connection_string
        self.saga_definitions: Dict[str, SagaDefinition] = {}
        self.active_sagas: Dict[str, SagaInstance] = {}
        self.saga_locks: Dict[str, asyncio.Lock] = {}
        self.compensation_actions: Dict[str, Callable] = {}

        # Register built-in compensation actions
        self._register_builtin_compensations()

    async def register_saga(self, definition: SagaDefinition) -> None:
        """Register a saga definition"""
        # Validate saga definition
        self._validate_saga_definition(definition)

        self.saga_definitions[definition.saga_id] = definition
        logger.info(f"Registered saga: {definition.name}")

        # Also register as workflow for execution
        await self._register_as_workflow(definition)

    async def execute_saga(
        self, saga_id: str, input_data: Dict[str, Any], context: Optional[Dict[str, Any]] = None
    ) -> SagaInstance:
        """Execute a saga"""
        if saga_id not in self.saga_definitions:
            raise ValueError(f"Saga {saga_id} not found")

        definition = self.saga_definitions[saga_id]
        instance = SagaInstance(saga_id, definition, input_data)

        # Store instance
        self.active_sagas[instance.instance_id] = instance

        # Start execution
        asyncio.create_task(self._execute_saga_async(instance, context or {}))

        return instance

    async def _execute_saga_async(self, instance: SagaInstance, context: Dict[str, Any]) -> None:
        """Execute saga asynchronously"""
        lock = self._get_saga_lock(instance.instance_id)

        async with lock:
            try:
                instance.status = SagaStatus.RUNNING
                instance.started_at = datetime.now(timezone.utc)

                logger.info(
                    f"Starting saga {instance.definition.name} - Instance: {instance.instance_id}"
                )

                # Execute steps in order
                for step in instance.definition.steps:
                    instance.current_step = step.step_id

                    # Check if step dependencies are satisfied
                    if not self._are_dependencies_satisfied(step, instance):
                        await asyncio.sleep(0.1)
                        continue

                    # Execute step
                    step_result = await self._execute_saga_step(step, instance, context)

                    # Store result
                    instance.step_results[step.step_id] = step_result

                    if not step_result.get("success", False):
                        # Step failed, need to compensate
                        await self._compensate_saga(instance, step.step_id)
                        return

                # All steps completed successfully
                instance.status = SagaStatus.COMPLETED
                instance.completed_at = datetime.now(timezone.utc)

                logger.info(f"Saga {instance.definition.name} completed successfully")

                # Publish saga completion
                await self._publish_saga_event(instance, "completed")

            except Exception as e:
                instance.status = SagaStatus.FAILED
                instance.error = str(e)
                instance.completed_at = datetime.now(timezone.utc)

                logger.error(f"Saga {instance.definition.name} failed: {e}")

                # Publish saga failure
                await self._publish_saga_event(instance, "failed")

            finally:
                # Clean up
                if instance.instance_id in self.active_sagas:
                    del self.active_sagas[instance.instance_id]

    async def _execute_saga_step(
        self, step: SagaStep, instance: SagaInstance, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single saga step"""
        step_start = datetime.now(timezone.utc)

        try:
            # Prepare step input
            step_input = {
                **instance.input_data,
                **context,
                "saga_context": {
                    "instance_id": instance.instance_id,
                    "step_id": step.step_id,
                    "step_type": step.step_type.value,
                },
            }

            # Execute using workflow engine
            workflow_result = await self.workflow_engine.execute_workflow(
                f"saga_step_{step.step_id}", step_input, {"saga_instance": instance.instance_id}
            )

            # Process result
            if workflow_result.status.value == "completed":
                return {
                    "success": True,
                    "result": workflow_result.output_data,
                    "execution_time": (datetime.utcnow() - step_start).total_seconds(),
                    "step_type": step.step_type.value,
                }
            else:
                return {
                    "success": False,
                    "error": workflow_result.error_details,
                    "step_type": step.step_type.value,
                }

        except Exception as e:
            logger.error(f"Saga step {step.step_id} failed: {e}")
            return {"success": False, "error": str(e), "step_type": step.step_type.value}

    async def _compensate_saga(self, instance: SagaInstance, failed_step_id: str) -> None:
        """Compensate saga (rollback completed steps)"""
        logger.info(f"Compensating saga {instance.saga_id} due to failure at step {failed_step_id}")

        instance.status = SagaStatus.COMPENSATING

        # Find completed steps that need compensation
        completed_steps = self._get_completed_steps_for_compensation(
            instance.definition, failed_step_id
        )

        # Execute compensation in reverse order
        compensation_successful = True

        for step in reversed(completed_steps):
            compensation_result = await self._execute_compensation(step, instance)

            instance.compensation_log.append(
                {
                    "step_id": step.step_id,
                    "compensation_time": datetime.now(timezone.utc).isoformat(),
                    "result": compensation_result,
                }
            )

            if not compensation_result.get("success", False):
                compensation_successful = False
                logger.error(f"Compensation for step {step.step_id} failed")

        # Update saga status
        if compensation_successful:
            instance.status = SagaStatus.COMPENSATED
            logger.info(f"Saga {instance.saga_id} fully compensated")
        else:
            instance.status = SagaStatus.FAILED
            instance.error = "Compensation failed"
            logger.error(f"Saga {instance.saga_id} compensation failed")

        instance.completed_at = datetime.now(timezone.utc)

        # Publish compensation event
        await self._publish_saga_event(instance, "compensated")

    async def _execute_compensation(self, step: SagaStep, instance: SagaInstance) -> Dict[str, Any]:
        """Execute compensation for a saga step"""
        # Check if custom compensation is registered
        if step.compensation_step_id:
            # Execute defined compensation step
            compensation_step = self._get_step_by_id(instance.definition, step.compensation_step_id)

            if compensation_step:
                return await self._execute_saga_step(
                    compensation_step, instance, {"is_compensation": True}
                )

        # Check built-in compensation actions
        compensation_func = self.compensation_actions.get(f"{step.step_type.value}_compensation")

        if compensation_func:
            try:
                result = await compensation_func(
                    instance.step_results.get(step.step_id, {}), instance.input_data
                )
                return {"success": True, "result": result}
            except Exception as e:
                return {"success": False, "error": str(e)}

        # Default compensation (log only)
        logger.warning(f"No compensation defined for step {step.step_id}")
        return {"success": True, "message": "No compensation needed"}

    def _get_completed_steps_for_compensation(
        self, definition: SagaDefinition, failed_step_id: str
    ) -> List[SagaStep]:
        """Get completed steps that need compensation based on policy"""
        steps = definition.steps
        failed_step_index = self._get_step_index(definition, failed_step_id)

        if failed_step_index == -1:
            return []

        if definition.compensation_policy == "forward":
            # Forward recovery - don't compensate, try to continue
            return []

        elif definition.compensation_policy == "backward":
            # Backward recovery - compensate all completed steps
            return steps[:failed_step_index]

        else:
            # Custom policy - implement based on step metadata
            return self._get_custom_compensation_steps(definition, failed_step_id)

    async def _register_as_workflow(self, definition: SagaDefinition) -> None:
        """Register saga as a workflow for execution"""
        from ..engines.workflow_engine import WorkflowStep as WFStep

        workflow_steps = []

        for saga_step in definition.steps:
            workflow_step = WFStep(
                step_id=f"saga_{saga_step.step_id}",
                agent_name=saga_step.agent_name,
                agent_config=saga_step.agent_config,
                timeout_seconds=saga_step.timeout_seconds,
                retry_count=saga_step.retry_count,
                depends_on=saga_step.depends_on,
            )
            workflow_steps.append(workflow_step)

        workflow_def = WorkflowDefinition(
            workflow_id=f"saga_{definition.saga_id}",
            name=f"Saga: {definition.name}",
            steps=workflow_steps,
            max_execution_time=definition.max_duration_seconds,
        )

        await self.workflow_engine.register_workflow(workflow_def)

    def _validate_saga_definition(self, definition: SagaDefinition) -> None:
        """Validate saga definition"""
        if not definition.steps:
            raise ValueError("Saga must have at least one step")

        # Check for cycles in dependencies
        self._check_dependency_cycles(definition.steps)

        # Validate compensation steps exist
        for step in definition.steps:
            if step.compensation_step_id:
                if not self._get_step_by_id(definition, step.compensation_step_id):
                    raise ValueError(f"Compensation step {step.compensation_step_id} not found")

    def _check_dependency_cycles(self, steps: List[SagaStep]) -> None:
        """Check for cycles in step dependencies"""
        visited = set()
        recursion_stack = set()

        def has_cycle(step_id: str) -> bool:
            visited.add(step_id)
            recursion_stack.add(step_id)

            step = self._get_step_by_id_from_list(steps, step_id)
            if step:
                for dep in step.depends_on:
                    if dep not in visited:
                        if has_cycle(dep):
                            return True
                    elif dep in recursion_stack:
                        return True

            recursion_stack.remove(step_id)
            return False

        for step in steps:
            if step.step_id not in visited:
                if has_cycle(step.step_id):
                    raise ValueError(f"Cycle detected in saga dependencies")

    def _are_dependencies_satisfied(self, step: SagaStep, instance: SagaInstance) -> bool:
        """Check if all dependencies for a step are satisfied"""
        for dep_id in step.depends_on:
            if dep_id not in instance.step_results:
                return False

            if not instance.step_results[dep_id].get("success", False):
                return False

        return True

    def _get_step_by_id(self, definition: SagaDefinition, step_id: str) -> Optional[SagaStep]:
        """Get step by ID"""
        return self._get_step_by_id_from_list(definition.steps, step_id)

    def _get_step_by_id_from_list(self, steps: List[SagaStep], step_id: str) -> Optional[SagaStep]:
        """Get step by ID from list"""
        for step in steps:
            if step.step_id == step_id:
                return step
        return None

    def _get_step_index(self, definition: SagaDefinition, step_id: str) -> int:
        """Get index of a step in the saga"""
        for i, step in enumerate(definition.steps):
            if step.step_id == step_id:
                return i
        return -1

    def _get_custom_compensation_steps(
        self, definition: SagaDefinition, failed_step_id: str
    ) -> List[SagaStep]:
        """Get steps for custom compensation policy"""
        # Implement custom logic based on business rules
        # For now, return empty list
        return []

    def _get_saga_lock(self, instance_id: str) -> asyncio.Lock:
        """Get or create lock for a saga instance"""
        if instance_id not in self.saga_locks:
            self.saga_locks[instance_id] = asyncio.Lock()
        return self.saga_locks[instance_id]

    def _register_builtin_compensations(self) -> None:
        """Register built-in compensation actions"""

        async def transaction_compensation(
            result: Dict[str, Any], input_data: Dict[str, Any]
        ) -> Dict[str, Any]:
            """Compensation for transaction steps"""
            # In production, this would reverse the transaction
            logger.info(f"Compensating transaction with result: {result}")
            return {"status": "compensated", "action": "reversed"}

        async def notification_compensation(
            result: Dict[str, Any], input_data: Dict[str, Any]
        ) -> Dict[str, Any]:
            """Compensation for notification steps"""
            # Send follow-up notification
            logger.info("Sending compensation notification")
            return {"status": "notification_sent", "message": "Previous action was rolled back"}

        self.compensation_actions["transaction_compensation"] = transaction_compensation
        self.compensation_actions["notification_compensation"] = notification_compensation

    async def _publish_saga_event(self, instance: SagaInstance, event_type: str) -> None:
        """Publish saga event to Service Bus"""
        if not self.service_bus_connection_string:
            return

        try:
            from azure.servicebus.aio import ServiceBusClient
            from azure.servicebus import ServiceBusMessage

            async with ServiceBusClient.from_connection_string(
                self.service_bus_connection_string
            ) as client:
                sender = client.get_topic_sender(topic_name="saga-events")

                event_message = ServiceBusMessage(
                    body=json.dumps(
                        {
                            "event_type": f"saga_{event_type}",
                            "saga_id": instance.saga_id,
                            "instance_id": instance.instance_id,
                            "status": instance.status.value,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                            "data": instance.to_dict(),
                        }
                    ),
                    application_properties={
                        "message_type": "saga_event",
                        "saga_id": instance.saga_id,
                    },
                )

                await sender.send_messages(event_message)

        except Exception as e:
            logger.error(f"Failed to publish saga event: {e}")

    async def get_saga_status(self, instance_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a saga instance"""
        instance = self.active_sagas.get(instance_id)
        if instance:
            return instance.to_dict()
        return None

    async def register_custom_compensation(
        self, step_type: SagaStepType, compensation_func: Callable
    ) -> None:
        """Register custom compensation function for a step type"""
        key = f"{step_type.value}_custom_compensation"
        self.compensation_actions[key] = compensation_func
        logger.info(f"Registered custom compensation for {step_type.value}")
