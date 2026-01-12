# Fan-out/fan-in pattern
"""
Fan-out Fan-in Pattern - Distribute work to multiple agents and aggregate results
"""
import asyncio
import logging
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum

from ..patterns.parallel_orchestration import ParallelOrchestrator

logger = logging.getLogger(__name__)


class DistributionStrategy(Enum):
    """Strategies for distributing work"""

    ROUND_ROBIN = "round_robin"
    LOAD_BALANCED = "load_balanced"
    CONTENT_AWARE = "content_aware"
    BROADCAST = "broadcast"


@dataclass
class FanOutConfig:
    """Configuration for fan-out phase"""

    distributor_agent: str
    worker_agents: List[str]
    distribution_strategy: DistributionStrategy = DistributionStrategy.BROADCAST
    chunk_size: Optional[int] = None
    max_workers_per_chunk: int = 5


@dataclass
class FanInConfig:
    """Configuration for fan-in phase"""

    aggregator_agent: str
    aggregation_strategy: str = "merge"  # merge, summarize, vote, etc.
    timeout: int = 60
    partial_results_allowed: bool = True


@dataclass
class FanOutFanInWorkflow:
    """Complete fan-out fan-in workflow configuration"""

    workflow_id: str
    name: str
    fan_out: FanOutConfig
    fan_in: FanInConfig
    max_execution_time: int = 300


class FanOutFanInOrchestrator:
    """Orchestrator for fan-out fan-in pattern"""

    def __init__(self, workflow_engine: Any, parallel_orchestrator: ParallelOrchestrator):
        self.workflow_engine = workflow_engine
        self.parallel_orchestrator = parallel_orchestrator
        self.distribution_strategies: Dict[DistributionStrategy, Callable] = {
            DistributionStrategy.ROUND_ROBIN: self._distribute_round_robin,
            DistributionStrategy.BROADCAST: self._distribute_broadcast,
            DistributionStrategy.CONTENT_AWARE: self._distribute_content_aware,
        }

    async def create_fan_out_fan_in_workflow(self, config: FanOutFanInWorkflow) -> str:
        """Create a fan-out fan-in workflow definition"""
        from ..engines.workflow_engine import WorkflowDefinition, WorkflowStep

        steps = []

        # Step 1: Distributor Agent
        distributor_step = WorkflowStep(
            step_id="distributor_step",
            agent_name=config.fan_out.distributor_agent,
            agent_config={
                "distribution_strategy": config.fan_out.distribution_strategy.value,
                "chunk_size": config.fan_out.chunk_size,
                "worker_count": len(config.fan_out.worker_agents),
            },
            timeout_seconds=30,
            retry_count=3,
            depends_on=[],
            input_mapping={"input_data": "input_data"},
            output_mapping={"work_chunks": "work_chunks", "distribution_plan": "distribution_plan"},
        )
        steps.append(distributor_step)

        # Step 2: Parallel Worker Steps (fan-out)
        worker_steps = []
        for i, worker_agent in enumerate(config.fan_out.worker_agents):
            step_id = f"worker_step_{i+1:03d}"

            step = WorkflowStep(
                step_id=step_id,
                agent_name=worker_agent,
                agent_config={
                    "worker_id": i + 1,
                    "total_workers": len(config.fan_out.worker_agents),
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["distributor_step"],  # Wait for distributor
                input_mapping={
                    "work_chunks": f"worker_{i+1}_chunk",
                    "distribution_plan": "distribution_plan",
                },
                output_mapping={"result": f"worker_{i+1}_result"},
            )
            worker_steps.append(step)

        steps.extend(worker_steps)

        # Step 3: Aggregator Step (fan-in)
        # All worker steps are dependencies for aggregator
        worker_step_ids = [step.step_id for step in worker_steps]

        aggregator_step = WorkflowStep(
            step_id="aggregator_step",
            agent_name=config.fan_in.aggregator_agent,
            agent_config={
                "aggregation_strategy": config.fan_in.aggregation_strategy,
                "partial_results_allowed": config.fan_in.partial_results_allowed,
            },
            timeout_seconds=config.fan_in.timeout,
            retry_count=2,
            depends_on=worker_step_ids,
            input_mapping=self._create_aggregator_input_mapping(len(config.fan_out.worker_agents)),
            output_mapping={"result": "final_output"},
        )
        steps.append(aggregator_step)

        # Create workflow definition
        workflow_def = WorkflowDefinition(
            workflow_id=config.workflow_id,
            name=config.name,
            steps=steps,
            max_execution_time=config.max_execution_time,
            error_handling_policy={
                "partial_results_allowed": config.fan_in.partial_results_allowed,
                "worker_failure_handling": "continue",
            },
        )

        await self.workflow_engine.register_workflow(workflow_def)

        return config.workflow_id

    async def execute_fan_out_fan_in(
        self,
        distributor_agent: Any,
        worker_agents: List[Any],
        aggregator_agent: Any,
        input_data: Dict[str, Any],
        distribution_strategy: DistributionStrategy = DistributionStrategy.BROADCAST,
    ) -> Dict[str, Any]:
        """Execute fan-out fan-in pattern directly"""
        # Phase 1: Distribution (fan-out)
        logger.info("Phase 1: Distributing work")

        distribution_func = self.distribution_strategies.get(
            distribution_strategy, self._distribute_broadcast
        )

        work_chunks, distribution_plan = await distribution_func(
            distributor_agent, input_data, worker_agents
        )

        # Phase 2: Parallel processing (fan-out)
        logger.info(
            f"Phase 2: Processing {len(work_chunks)} chunks with {len(worker_agents)} workers"
        )

        worker_tasks = []
        for i, (worker_agent, chunk) in enumerate(zip(worker_agents, work_chunks)):
            task = asyncio.create_task(self._process_chunk(worker_agent, chunk, i + 1))
            worker_tasks.append(task)

        worker_results = await asyncio.gather(*worker_tasks, return_exceptions=True)

        # Process worker results
        processed_results = []
        failed_workers = []

        for i, result in enumerate(worker_results):
            if isinstance(result, Exception):
                logger.error(f"Worker {i+1} failed: {result}")
                failed_workers.append(i + 1)
            else:
                processed_results.append(result)

        # Phase 3: Aggregation (fan-in)
        logger.info("Phase 3: Aggregating results")

        aggregation_input = {
            "worker_results": processed_results,
            "distribution_plan": distribution_plan,
            "failed_workers": failed_workers,
            "total_workers": len(worker_agents),
            "input_data": input_data,
        }

        final_result = await aggregator_agent.execute(aggregation_input)

        return {
            "pattern": "fan_out_fan_in",
            "distribution_strategy": distribution_strategy.value,
            "total_chunks": len(work_chunks),
            "successful_workers": len(processed_results),
            "failed_workers": len(failed_workers),
            "worker_results": processed_results,
            "final_result": final_result,
        }

    async def _distribute_round_robin(
        self, distributor_agent: Any, input_data: Dict[str, Any], worker_agents: List[Any]
    ) -> tuple:
        """Distribute work using round-robin strategy"""
        # For now, use simple chunking
        # In production, distributor agent would intelligently chunk data
        chunks = self._create_simple_chunks(input_data, len(worker_agents))

        distribution_plan = {
            "strategy": "round_robin",
            "chunk_count": len(chunks),
            "worker_count": len(worker_agents),
            "assignment": [
                {"chunk_id": i, "worker_id": i % len(worker_agents)} for i in range(len(chunks))
            ],
        }

        return chunks, distribution_plan

    async def _distribute_broadcast(
        self, distributor_agent: Any, input_data: Dict[str, Any], worker_agents: List[Any]
    ) -> tuple:
        """Broadcast same data to all workers"""
        # Each worker gets the same input
        chunks = [input_data.copy() for _ in worker_agents]

        distribution_plan = {
            "strategy": "broadcast",
            "chunk_count": len(chunks),
            "worker_count": len(worker_agents),
            "assignment": [
                {"chunk_id": i, "worker_id": i, "data_same": True} for i in range(len(chunks))
            ],
        }

        return chunks, distribution_plan

    async def _distribute_content_aware(
        self, distributor_agent: Any, input_data: Dict[str, Any], worker_agents: List[Any]
    ) -> tuple:
        """Distribute work based on content analysis"""
        # Use distributor agent to analyze and chunk data
        distribution_result = await distributor_agent.execute(
            {
                "input_data": input_data,
                "worker_count": len(worker_agents),
                "strategy": "content_aware",
            }
        )

        chunks = distribution_result.get("chunks", [input_data])
        distribution_plan = distribution_result.get("distribution_plan", {})

        return chunks, distribution_plan

    async def _process_chunk(
        self, worker_agent: Any, chunk: Dict[str, Any], worker_id: int
    ) -> Dict[str, Any]:
        """Process a single chunk with a worker agent"""
        try:
            worker_input = {"chunk_data": chunk, "worker_id": worker_id, "chunk_id": id(chunk)}

            result = await worker_agent.execute(worker_input)

            return {
                "worker_id": worker_id,
                "success": True,
                "result": result,
                "chunk_id": id(chunk),
            }

        except Exception as e:
            logger.error(f"Worker {worker_id} failed to process chunk: {e}")
            return {
                "worker_id": worker_id,
                "success": False,
                "error": str(e),
                "chunk_id": id(chunk),
            }

    def _create_simple_chunks(self, data: Dict[str, Any], num_chunks: int) -> List[Dict[str, Any]]:
        """Create simple chunks from data"""
        # Simplified chunking - in production would be more sophisticated
        if "items" in data and isinstance(data["items"], list):
            items = data["items"]
            chunk_size = max(1, len(items) // num_chunks)

            chunks = []
            for i in range(num_chunks):
                start_idx = i * chunk_size
                end_idx = start_idx + chunk_size if i < num_chunks - 1 else len(items)

                chunk = data.copy()
                chunk["items"] = items[start_idx:end_idx]
                chunk["chunk_info"] = {
                    "chunk_id": i,
                    "start_idx": start_idx,
                    "end_idx": end_idx,
                    "total_items": len(items),
                }

                chunks.append(chunk)

            return chunks

        # If data can't be chunked, broadcast it
        return [data.copy() for _ in range(num_chunks)]

    def _create_aggregator_input_mapping(self, num_workers: int) -> Dict[str, str]:
        """Create input mapping for aggregator agent"""
        input_mapping = {}

        for i in range(num_workers):
            output_key = f"worker_{i+1}_result"
            input_mapping[output_key] = f"worker_{i+1}_output"

        return input_mapping

    async def execute_map_reduce(
        self, mapper_agents: List[Any], reducer_agent: Any, input_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute map-reduce pattern (special case of fan-out fan-in)"""
        # Map phase (parallel)
        map_results = await self.parallel_orchestrator.execute_agents_parallel(
            mapper_agents, input_data, max_concurrent=len(mapper_agents)
        )

        # Prepare data for reduce phase
        mapped_data = []
        for result in map_results.get("results", {}).values():
            if result.get("success"):
                mapped_data.append(result.get("result", {}))

        # Reduce phase
        reduce_input = {
            "mapped_data": mapped_data,
            "total_mappers": len(mapper_agents),
            "successful_mappers": len(mapped_data),
            "original_input": input_data,
        }

        reduced_result = await reducer_agent.execute(reduce_input)

        return {
            "pattern": "map_reduce",
            "map_phase": map_results,
            "reduce_phase": reduced_result,
            "final_result": reduced_result,
        }
