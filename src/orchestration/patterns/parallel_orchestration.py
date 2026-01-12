# Parallel orchestration pattern
"""
Parallel Orchestration - Execute multiple agents in parallel
"""
import asyncio
import logging
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor

from ..engines.workflow_engine import WorkflowEngine, WorkflowStep

logger = logging.getLogger(__name__)


@dataclass
class ParallelWorkflowConfig:
    """Configuration for parallel workflow"""

    workflow_id: str
    name: str
    parallel_agents: List[str]
    agent_configs: Dict[str, Dict[str, Any]]
    max_concurrent: int = 5
    step_timeout: int = 30
    step_retries: int = 3
    wait_for_all: bool = True
    aggregator_agent: Optional[str] = None


class ParallelOrchestrator:
    """Orchestrator for parallel agent execution"""

    def __init__(self, workflow_engine: WorkflowEngine, max_workers: int = 10):
        self.workflow_engine = workflow_engine
        self.thread_pool = ThreadPoolExecutor(max_workers=max_workers)
        self.active_parallel_tasks: Dict[str, Set[asyncio.Task]] = {}

    async def create_parallel_workflow(self, config: ParallelWorkflowConfig) -> str:
        """Create a parallel workflow definition"""
        steps = []

        # Create parallel steps (no dependencies between them)
        for i, agent_name in enumerate(config.parallel_agents):
            step_id = f"parallel_step_{i+1:03d}"

            step = WorkflowStep(
                step_id=step_id,
                agent_name=agent_name,
                agent_config=config.agent_configs.get(agent_name, {}),
                timeout_seconds=config.step_timeout,
                retry_count=config.step_retries,
                depends_on=[],  # No dependencies for parallel execution
                input_mapping={"input_data": "input_data"},
                output_mapping={"result": f"{agent_name}_output"},
            )

            steps.append(step)

        # Add aggregator step if specified
        if config.aggregator_agent:
            # All parallel steps are dependencies for aggregator
            parallel_step_ids = [step.step_id for step in steps]

            aggregator_step = WorkflowStep(
                step_id="aggregator_step",
                agent_name=config.aggregator_agent,
                agent_config=config.agent_configs.get(config.aggregator_agent, {}),
                timeout_seconds=config.step_timeout * 2,
                retry_count=config.step_retries,
                depends_on=parallel_step_ids,
                input_mapping=self._create_aggregator_input_mapping(config.parallel_agents),
                output_mapping={"result": "final_output"},
            )

            steps.append(aggregator_step)

        # Create workflow definition
        from ..engines.workflow_engine import WorkflowDefinition

        workflow_def = WorkflowDefinition(
            workflow_id=config.workflow_id,
            name=config.name,
            steps=steps,
            error_handling_policy={
                "continue_on_error": not config.wait_for_all,
                "fail_fast": config.wait_for_all,
            },
        )

        await self.workflow_engine.register_workflow(workflow_def)

        return config.workflow_id

    async def execute_parallel(
        self, workflow_id: str, input_data: Dict[str, Any], context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Execute a parallel workflow"""
        instance = await self.workflow_engine.execute_workflow(workflow_id, input_data, context)

        return {
            "instance_id": instance.instance_id,
            "workflow_id": workflow_id,
            "status": instance.status.value,
        }

    async def execute_agents_parallel(
        self,
        agents: List[Any],
        input_data: Dict[str, Any],
        max_concurrent: int = 5,
        timeout_per_agent: int = 30,
    ) -> Dict[str, Any]:
        """Direct parallel execution of agents"""
        semaphore = asyncio.Semaphore(max_concurrent)
        tasks = []
        results = {}

        async def execute_with_semaphore(agent, agent_name):
            async with semaphore:
                return await self._execute_agent_with_timeout(
                    agent, input_data, agent_name, timeout_per_agent
                )

        # Create parallel tasks
        for i, agent in enumerate(agents):
            agent_name = f"agent_{i+1}"
            task = asyncio.create_task(execute_with_semaphore(agent, agent_name))
            tasks.append((agent_name, task))

        # Wait for all tasks to complete
        for agent_name, task in tasks:
            try:
                result = await task
                results[agent_name] = result
            except Exception as e:
                results[agent_name] = {
                    "success": False,
                    "error": str(e),
                    "agent_type": type(agent).__name__,
                }

        # Aggregate results
        successful_results = {
            name: result for name, result in results.items() if result.get("success", False)
        }

        failed_results = {
            name: result for name, result in results.items() if not result.get("success", True)
        }

        return {
            "parallel_execution": True,
            "total_agents": len(agents),
            "successful_agents": len(successful_results),
            "failed_agents": len(failed_results),
            "results": results,
            "aggregated_output": self._aggregate_parallel_results(successful_results),
        }

    async def _execute_agent_with_timeout(
        self, agent: Any, input_data: Dict[str, Any], agent_name: str, timeout: int
    ) -> Dict[str, Any]:
        """Execute agent with timeout"""
        try:
            async with asyncio.timeout(timeout):
                result = await agent.execute(input_data)
                return {
                    "success": True,
                    "result": result,
                    "agent_type": type(agent).__name__,
                    "agent_name": agent_name,
                    "execution_time": "measured",  # Would measure actual time
                }

        except asyncio.TimeoutError:
            return {
                "success": False,
                "error": f"Timeout after {timeout} seconds",
                "agent_type": type(agent).__name__,
                "agent_name": agent_name,
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "agent_type": type(agent).__name__,
                "agent_name": agent_name,
            }

    def _create_aggregator_input_mapping(self, agent_names: List[str]) -> Dict[str, str]:
        """Create input mapping for aggregator agent"""
        input_mapping = {}

        for agent_name in agent_names:
            output_key = f"{agent_name}_output"
            input_mapping[output_key] = f"{agent_name}_result"

        return input_mapping

    def _aggregate_parallel_results(self, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """Aggregate results from parallel execution"""
        aggregated = {"total_results": len(results), "individual_results": {}, "combined_data": {}}

        for agent_name, result_data in results.items():
            if result_data.get("success"):
                result = result_data.get("result", {})
                aggregated["individual_results"][agent_name] = result

                # Combine data (simple merge, could be more sophisticated)
                if isinstance(result, dict):
                    aggregated["combined_data"].update(result)

        return aggregated

    async def fan_out_fan_in(
        self,
        initial_agent: Any,
        parallel_agents: List[Any],
        aggregator_agent: Any,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Fan-out fan-in pattern: initial -> parallel -> aggregator"""
        # Step 1: Initial processing
        logger.info("Executing initial agent")
        initial_result = await initial_agent.execute(input_data)

        # Step 2: Parallel processing
        logger.info(f"Executing {len(parallel_agents)} agents in parallel")
        parallel_results = await self.execute_agents_parallel(
            parallel_agents, {**input_data, **initial_result}, max_concurrent=len(parallel_agents)
        )

        # Step 3: Aggregation
        logger.info("Aggregating parallel results")
        aggregation_input = {
            "initial_result": initial_result,
            "parallel_results": parallel_results,
            "original_input": input_data,
        }

        final_result = await aggregator_agent.execute(aggregation_input)

        return {
            "pattern": "fan_out_fan_in",
            "initial_result": initial_result,
            "parallel_results": parallel_results,
            "final_result": final_result,
            "total_steps": 3,
        }
