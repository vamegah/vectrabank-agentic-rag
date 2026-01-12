# Sequential orchestration pattern
"""
Sequential Orchestration - Execute agents in sequential order
"""
import asyncio
import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from ..engines.workflow_engine import WorkflowEngine, WorkflowStep

logger = logging.getLogger(__name__)


@dataclass
class SequentialWorkflowConfig:
    """Configuration for sequential workflow"""

    workflow_id: str
    name: str
    agent_sequence: List[str]
    agent_configs: Dict[str, Dict[str, Any]]
    step_timeout: int = 30
    step_retries: int = 3
    continue_on_error: bool = False


class SequentialOrchestrator:
    """Orchestrator for sequential agent execution"""

    def __init__(self, workflow_engine: WorkflowEngine):
        self.workflow_engine = workflow_engine
        self.active_sequences: Dict[str, asyncio.Task] = {}

    async def create_sequential_workflow(self, config: SequentialWorkflowConfig) -> str:
        """Create a sequential workflow definition"""
        steps = []

        for i, agent_name in enumerate(config.agent_sequence):
            step_id = f"step_{i+1:03d}"

            # Define dependencies (previous step)
            depends_on = []
            if i > 0:
                prev_step_id = f"step_{i:03d}"
                depends_on.append(prev_step_id)

            step = WorkflowStep(
                step_id=step_id,
                agent_name=agent_name,
                agent_config=config.agent_configs.get(agent_name, {}),
                timeout_seconds=config.step_timeout,
                retry_count=config.step_retries,
                depends_on=depends_on,
                input_mapping=self._create_input_mapping(i),
                output_mapping=self._create_output_mapping(i),
            )

            steps.append(step)

        # Create workflow definition
        from ..engines.workflow_engine import WorkflowDefinition

        workflow_def = WorkflowDefinition(
            workflow_id=config.workflow_id,
            name=config.name,
            steps=steps,
            error_handling_policy={
                "continue_on_error": config.continue_on_error,
                "retry_policy": "exponential_backoff",
            },
        )

        await self.workflow_engine.register_workflow(workflow_def)

        return config.workflow_id

    async def execute_sequence(
        self,
        workflow_id: str,
        initial_input: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute a sequential workflow"""
        instance = await self.workflow_engine.execute_workflow(workflow_id, initial_input, context)

        # Track execution
        task = asyncio.create_task(self._monitor_sequence_execution(instance.instance_id))
        self.active_sequences[instance.instance_id] = task

        return {
            "instance_id": instance.instance_id,
            "workflow_id": workflow_id,
            "status": instance.status.value,
        }

    async def _monitor_sequence_execution(self, instance_id: str) -> None:
        """Monitor sequence execution and cleanup"""
        try:
            while True:
                instance = await self.workflow_engine.get_workflow_status(instance_id)

                if not instance or instance.status.value in ["completed", "failed", "cancelled"]:
                    break

                await asyncio.sleep(1)

        finally:
            # Cleanup
            if instance_id in self.active_sequences:
                del self.active_sequences[instance_id]

    def _create_input_mapping(self, step_index: int) -> Dict[str, str]:
        """Create input mapping for sequential steps"""
        if step_index == 0:
            # First step uses initial input
            return {"initial_data": "input_data"}
        else:
            # Subsequent steps use output from previous step
            prev_output_key = f"step_{step_index:03d}_output"
            return {prev_output_key: "input_data"}

    def _create_output_mapping(self, step_index: int) -> Dict[str, str]:
        """Create output mapping for sequential steps"""
        output_key = f"step_{step_index + 1:03d}_output"
        return {"result": output_key}

    async def execute_agents_sequentially(
        self,
        agents: List[Any],
        initial_data: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Direct sequential execution without workflow definition"""
        current_data = initial_data.copy()
        execution_results = {}

        for i, agent in enumerate(agents):
            step_name = f"agent_{i+1}"
            logger.info(f"Executing {step_name} sequentially")

            try:
                # Prepare agent input
                agent_input = {
                    **current_data,
                    "_context": context or {},
                    "_step": i + 1,
                    "_total_steps": len(agents),
                }

                # Execute agent
                result = await agent.execute(agent_input)

                # Store result
                execution_results[step_name] = {
                    "success": True,
                    "result": result,
                    "agent_type": type(agent).__name__,
                }

                # Pass result to next agent
                if "output" in result:
                    current_data = {**current_data, **result["output"]}
                else:
                    current_data = {**current_data, "previous_result": result}

            except Exception as e:
                logger.error(f"Step {step_name} failed: {e}")
                execution_results[step_name] = {
                    "success": False,
                    "error": str(e),
                    "agent_type": type(agent).__name__,
                }
                break

        return {
            "sequential_execution": True,
            "total_steps": len(agents),
            "completed_steps": len([r for r in execution_results.values() if r["success"]]),
            "results": execution_results,
            "final_output": current_data,
        }
