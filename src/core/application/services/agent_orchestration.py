# Agent orchestration service
"""
Agent orchestration service for coordinating multi-agent workflows.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Set
from uuid import UUID, uuid4
from datetime import datetime, timezone
import asyncio

from ...domain.value_objects.agent_state import AgentState, AgentType, AgentStatus, AgentCapability
from ...domain.value_objects.banking_context import BankingContext, CustomerIntent
from ...domain.aggregates.conversation_aggregate import (
    ConversationAggregate,
    ConversationTurn,
    TurnType,
)
from ..ports import AgentStateRepository, ConversationRepository, MessageBroker


class OrchestrationStrategy(ABC):
    """Abstract base class for orchestration strategies"""

    @abstractmethod
    async def select_agents(
        self, context: BankingContext, available_agents: List[AgentState]
    ) -> List[AgentState]:
        """Select appropriate agents for the given context"""
        pass

    @abstractmethod
    async def determine_workflow(
        self, context: BankingContext, selected_agents: List[AgentState]
    ) -> List[Dict[str, Any]]:
        """Determine the workflow order and dependencies"""
        pass


class SequentialOrchestration(OrchestrationStrategy):
    """Sequential orchestration where agents work one after another"""

    async def select_agents(
        self, context: BankingContext, available_agents: List[AgentState]
    ) -> List[AgentState]:
        """Select agents based on conversation type"""
        selected_agents = []

        # Always start with router/orchestrator
        router_agents = [a for a in available_agents if a.agent_type == AgentType.ROUTER]
        if router_agents:
            selected_agents.append(router_agents[0])

        # Add specialized agents based on conversation type
        if context.conversation_type.value == "account_inquiry":
            customer_service = [
                a for a in available_agents if a.agent_type == AgentType.CUSTOMER_SERVICE
            ]
            if customer_service:
                selected_agents.append(customer_service[0])

        elif context.conversation_type.value == "fraud_report":
            fraud_agents = [
                a for a in available_agents if a.agent_type == AgentType.FRAUD_DETECTION
            ]
            if fraud_agents:
                selected_agents.append(fraud_agents[0])
            compliance_agents = [
                a for a in available_agents if a.agent_type == AgentType.COMPLIANCE
            ]
            if compliance_agents:
                selected_agents.append(compliance_agents[0])

        # Add document retrieval for knowledge-intensive tasks
        if any(
            intent in context.detected_intents
            for intent in [
                CustomerIntent.APPLY_LOAN,
                CustomerIntent.OPEN_ACCOUNT,
                CustomerIntent.GET_STATEMENT,
            ]
        ):
            doc_agents = [
                a for a in available_agents if a.agent_type == AgentType.DOCUMENT_RETRIEVAL
            ]
            if doc_agents:
                selected_agents.append(doc_agents[0])

        return selected_agents

    async def determine_workflow(
        self, context: BankingContext, selected_agents: List[AgentState]
    ) -> List[Dict[str, Any]]:
        """Create sequential workflow"""
        workflow = []

        for i, agent in enumerate(selected_agents):
            step = {
                "step_id": uuid4(),
                "agent_id": agent.agent_id,
                "agent_type": agent.agent_type.value,
                "order": i,
                "dependencies": [i - 1] if i > 0 else [],
                "timeout_seconds": 30,
                "retry_count": 3,
            }
            workflow.append(step)

        return workflow


class ParallelOrchestration(OrchestrationStrategy):
    """Parallel orchestration where agents work concurrently"""

    async def select_agents(
        self, context: BankingContext, available_agents: List[AgentState]
    ) -> List[AgentState]:
        """Select agents that can work in parallel"""
        selected_agents = []

        # Router first
        router_agents = [a for a in available_agents if a.agent_type == AgentType.ROUTER]
        if router_agents:
            selected_agents.append(router_agents[0])

        # Then parallel agents based on multiple intents
        if len(context.detected_intents) > 1:
            # For multiple intents, use parallel processing
            intent_to_agent = {
                CustomerIntent.CHECK_BALANCE: AgentType.CUSTOMER_SERVICE,
                CustomerIntent.TRANSFER_MONEY: AgentType.CUSTOMER_SERVICE,
                CustomerIntent.APPLY_LOAN: AgentType.LOAN_ADVISOR,
                CustomerIntent.REPORT_FRAUD: AgentType.FRAUD_DETECTION,
                CustomerIntent.DISPUTE_CHARGE: AgentType.COMPLIANCE,
            }

            for intent in context.detected_intents:
                if intent in intent_to_agent:
                    agent_type = intent_to_agent[intent]
                    matching_agents = [a for a in available_agents if a.agent_type == agent_type]
                    if matching_agents and matching_agents[0] not in selected_agents:
                        selected_agents.append(matching_agents[0])

        return selected_agents

    async def determine_workflow(
        self, context: BankingContext, selected_agents: List[AgentState]
    ) -> List[Dict[str, Any]]:
        """Create parallel workflow"""
        workflow = []

        # Router is first
        router_step = None
        for agent in selected_agents:
            if agent.agent_type == AgentType.ROUTER:
                router_step = {
                    "step_id": uuid4(),
                    "agent_id": agent.agent_id,
                    "agent_type": agent.agent_type.value,
                    "order": 0,
                    "dependencies": [],
                    "timeout_seconds": 30,
                }
                workflow.append(router_step)
                break

        # Parallel steps after router
        parallel_agents = [a for a in selected_agents if a.agent_type != AgentType.ROUTER]
        for i, agent in enumerate(parallel_agents):
            step = {
                "step_id": uuid4(),
                "agent_id": agent.agent_id,
                "agent_type": agent.agent_type.value,
                "order": 1,  # All parallel steps have same order
                "dependencies": [0] if router_step else [],  # Depend on router
                "timeout_seconds": 60,
                "can_run_parallel": True,
            }
            workflow.append(step)

        return workflow


class AgentOrchestrationService:
    """
    Main orchestration service for coordinating multi-agent workflows.
    Implements the Mediator pattern for agent coordination.
    """

    def __init__(
        self,
        agent_repository: AgentStateRepository,
        conversation_repository: ConversationRepository,
        message_broker: MessageBroker,
        strategy: OrchestrationStrategy = None,
    ):
        self.agent_repository = agent_repository
        self.conversation_repository = conversation_repository
        self.message_broker = message_broker
        self.strategy = strategy or SequentialOrchestration()

        # Cache for active workflows
        self._active_workflows: Dict[UUID, Dict[str, Any]] = {}
        self._agent_subscriptions: Dict[UUID, str] = {}

    async def initialize(self):
        """Initialize the orchestration service"""
        # Subscribe to agent status updates
        subscription_id = await self.message_broker.subscribe(
            "agent.status", self._handle_agent_status_update
        )
        self._agent_subscriptions["agent.status"] = subscription_id

        # Subscribe to task completion events
        subscription_id = await self.message_broker.subscribe(
            "task.completed", self._handle_task_completion
        )
        self._agent_subscriptions["task.completed"] = subscription_id

    async def orchestrate_conversation(
        self, conversation: ConversationAggregate, user_input: str, context: BankingContext
    ) -> Dict[str, Any]:
        """
        Orchestrate a conversation turn with multiple agents.

        Args:
            conversation: The conversation aggregate
            user_input: User's message
            context: Banking context

        Returns:
            Dict containing orchestration results
        """
        try:
            # Add user turn to conversation
            user_turn = conversation.add_turn(
                turn_type=TurnType.USER_INPUT,
                sender_id="user",
                content=user_input,
                metadata={"context": context.__dict__},
            )

            # Get available agents
            available_agents = await self._get_available_agents()

            # Select agents using strategy
            selected_agents = await self.strategy.select_agents(context, available_agents)

            if not selected_agents:
                raise ValueError("No suitable agents available")

            # Determine workflow
            workflow = await self.strategy.determine_workflow(context, selected_agents)

            # Create workflow execution plan
            workflow_id = uuid4()
            workflow_plan = {
                "workflow_id": workflow_id,
                "conversation_id": conversation.conversation_id,
                "user_turn_id": user_turn.turn_id,
                "context": context.__dict__,
                "steps": workflow,
                "status": "pending",
                "current_step": 0,
                "results": {},
                "errors": [],
                "started_at": datetime.now(timezone.utc),
                "completed_at": None,
            }

            self._active_workflows[workflow_id] = workflow_plan

            # Execute workflow
            result = await self._execute_workflow(workflow_plan, conversation)

            # Update conversation
            await self.conversation_repository.save_conversation(conversation)

            return result

        except Exception as e:
            # Handle orchestration errors
            error_turn = conversation.add_turn(
                turn_type=TurnType.ERROR,
                sender_id="system",
                content=f"Orchestration error: {str(e)}",
                metadata={"error": str(e), "traceback": ""},
            )

            # Try to escalate
            if conversation.banking_context.needs_human_escalation:
                conversation.escalate_conversation(reason="Orchestration failure", target="human")

            await self.conversation_repository.save_conversation(conversation)

            return {
                "success": False,
                "error": str(e),
                "escalated": conversation.status.value == "escalated",
            }

    async def _get_available_agents(self) -> List[AgentState]:
        """Get list of available agents"""
        all_agents = await self.agent_repository.get_by_type("all")

        # Filter for idle agents
        available_agents = [
            agent
            for agent in all_agents
            if agent.status == AgentStatus.IDLE
            and agent.performance_metrics.get("success_rate", 0) > 0.8
        ]

        return available_agents

    async def _execute_workflow(
        self, workflow_plan: Dict[str, Any], conversation: ConversationAggregate
    ) -> Dict[str, Any]:
        """Execute a workflow plan"""
        results = {}

        for step in workflow_plan["steps"]:
            try:
                # Update agent status
                await self.agent_repository.update_status(
                    step["agent_id"], AgentStatus.PROCESSING.value
                )

                # Create task message
                task_message = {
                    "task_id": str(uuid4()),
                    "workflow_id": str(workflow_plan["workflow_id"]),
                    "step_id": str(step["step_id"]),
                    "agent_id": str(step["agent_id"]),
                    "conversation_id": str(conversation.conversation_id),
                    "input": {
                        "content": conversation.get_recent_turns(5),
                        "context": workflow_plan["context"],
                    },
                    "timeout": step.get("timeout_seconds", 30),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }

                # Publish task to agent
                topic = f"agent.{step['agent_type']}.tasks"
                success = await self.message_broker.publish(topic, task_message)

                if not success:
                    raise Exception(f"Failed to publish task to {topic}")

                # Wait for response (with timeout)
                response = await self._wait_for_response(
                    step["step_id"], step.get("timeout_seconds", 30)
                )

                if response:
                    results[str(step["step_id"])] = response

                    # Add agent response to conversation
                    agent_turn = conversation.add_turn(
                        turn_type=TurnType.AGENT_RESPONSE,
                        sender_id=str(step["agent_id"]),
                        content=response.get("content", ""),
                        metadata={
                            "agent_type": step["agent_type"],
                            "confidence": response.get("confidence", 0.0),
                            "processing_time": response.get("processing_time_ms", 0),
                        },
                    )

                    # Mark turn as completed
                    conversation.complete_turn(
                        agent_turn.turn_id,
                        step["agent_id"],
                        response.get("processing_time_ms", 0),
                        response.get("confidence", 0.0),
                    )

                else:
                    raise TimeoutError(f"Agent {step['agent_type']} timed out")

                # Update agent status back to idle
                await self.agent_repository.update_status(step["agent_id"], AgentStatus.IDLE.value)

            except Exception as e:
                # Handle step failure
                workflow_plan["errors"].append(
                    {
                        "step_id": step["step_id"],
                        "agent_id": step["agent_id"],
                        "error": str(e),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                )

                # Update agent status to error
                await self.agent_repository.update_status(step["agent_id"], AgentStatus.ERROR.value)

                # Check if we should continue based on error tolerance
                if not step.get("can_fail", False):
                    workflow_plan["status"] = "failed"
                    break

        # Update workflow status
        if workflow_plan["status"] != "failed":
            workflow_plan["status"] = "completed"
            workflow_plan["completed_at"] = datetime.now(timezone.utc)
            workflow_plan["results"] = results

        self._active_workflows[workflow_plan["workflow_id"]] = workflow_plan

        return {
            "workflow_id": workflow_plan["workflow_id"],
            "status": workflow_plan["status"],
            "results": results,
            "errors": workflow_plan["errors"],
            "steps_completed": len(results),
            "total_steps": len(workflow_plan["steps"]),
        }

    async def _wait_for_response(self, step_id: UUID, timeout: int) -> Optional[Dict[str, Any]]:
        """Wait for agent response with timeout"""
        try:
            response = await self.message_broker.request_response(
                f"step.{step_id}.response", {"step_id": str(step_id)}, timeout
            )
            return response
        except asyncio.TimeoutError:
            return None

    async def _handle_agent_status_update(self, message: Dict[str, Any]):
        """Handle agent status updates"""
        agent_id = UUID(message.get("agent_id"))
        new_status = message.get("status")

        # Update agent in repository
        await self.agent_repository.update_status(agent_id, new_status)

    async def _handle_task_completion(self, message: Dict[str, Any]):
        """Handle task completion events"""
        step_id = UUID(message.get("step_id"))
        workflow_id = UUID(message.get("workflow_id"))

        if workflow_id in self._active_workflows:
            # Store result in workflow
            self._active_workflows[workflow_id]["results"][str(step_id)] = message

    async def get_workflow_status(self, workflow_id: UUID) -> Optional[Dict[str, Any]]:
        """Get status of a workflow"""
        return self._active_workflows.get(workflow_id)

    async def cancel_workflow(self, workflow_id: UUID) -> bool:
        """Cancel an ongoing workflow"""
        if workflow_id in self._active_workflows:
            workflow = self._active_workflows[workflow_id]
            workflow["status"] = "cancelled"
            workflow["completed_at"] = datetime.now(timezone.utc)
            return True
        return False

    async def cleanup(self):
        """Clean up resources"""
        # Unsubscribe from all topics
        for topic, subscription_id in self._agent_subscriptions.items():
            await self.message_broker.unsubscribe(subscription_id)

        # Clean up expired workflows
        now = datetime.now(timezone.utc)
        expired_workflows = [
            wf_id
            for wf_id, wf in self._active_workflows.items()
            if wf.get("completed_at") and (now - wf["completed_at"]).days > 1
        ]

        for wf_id in expired_workflows:
            del self._active_workflows[wf_id]
