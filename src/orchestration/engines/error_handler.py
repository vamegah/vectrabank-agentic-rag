# Error handler
"""
Error Handler - Comprehensive error handling and recovery for multi-agent workflows
"""
import asyncio
import json
import logging
import traceback
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Type
from dataclasses import dataclass

from azure.monitor.opentelemetry import configure_azure_monitor
from openai import AzureOpenAI
from opentelemetry import trace

from ...core.domain.value_objects.agent_state import AgentState

logger = logging.getLogger(__name__)
tracer = trace.get_tracer(__name__)


class ErrorSeverity(Enum):
    """Error severity levels"""

    LOW = "low"  # Minor issues, can continue
    MEDIUM = "medium"  # Requires attention but can recover
    HIGH = "high"  # Critical issue, requires intervention
    CRITICAL = "critical"  # System failure, immediate action needed


class ErrorCategory(Enum):
    """Error categories for banking workflows"""

    AGENT_ERROR = "agent_error"
    ORCHESTRATION_ERROR = "orchestration_error"
    DATA_ERROR = "data_error"
    NETWORK_ERROR = "network_error"
    TIMEOUT_ERROR = "timeout_error"
    VALIDATION_ERROR = "validation_error"
    COMPLIANCE_ERROR = "compliance_error"
    SECURITY_ERROR = "security_error"
    RESOURCE_ERROR = "resource_error"


@dataclass
class ErrorContext:
    """Context information for error handling"""

    workflow_id: Optional[str] = None
    instance_id: Optional[str] = None
    agent_id: Optional[str] = None
    step_id: Optional[str] = None
    retry_count: int = 0
    input_data: Optional[Dict[str, Any]] = None
    agent_state: Optional[AgentState] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc)


class ErrorRecoveryStrategy(ABC):
    """Base class for error recovery strategies"""

    @abstractmethod
    async def can_handle(self, error: Exception, context: ErrorContext) -> bool:
        """Check if this strategy can handle the error"""
        pass

    @abstractmethod
    async def recover(self, error: Exception, context: ErrorContext) -> Any:
        """Execute recovery strategy"""
        pass


class RetryStrategy(ErrorRecoveryStrategy):
    """Retry failed operations with exponential backoff"""

    def __init__(self, max_retries: int = 3, base_delay: float = 1.0):
        self.max_retries = max_retries
        self.base_delay = base_delay

    async def can_handle(self, error: Exception, context: ErrorContext) -> bool:
        """Handle transient errors"""
        transient_errors = ["timeout", "connection", "rate limit", "temporary", "busy"]
        error_str = str(error).lower()
        return any(term in error_str for term in transient_errors)

    async def recover(self, error: Exception, context: ErrorContext) -> Dict[str, Any]:
        """Execute retry with exponential backoff"""
        if context.retry_count >= self.max_retries:
            raise error

        delay = self.base_delay * (2**context.retry_count)
        logger.info(f"Retrying in {delay} seconds (attempt {context.retry_count + 1})")

        await asyncio.sleep(delay)

        return {"action": "retry", "delay_seconds": delay, "retry_count": context.retry_count + 1}


class FallbackAgentStrategy(ErrorRecoveryStrategy):
    """Fallback to alternative agent"""

    def __init__(self, agent_registry: Dict[str, Any]):
        self.agent_registry = agent_registry

    async def can_handle(self, error: Exception, context: ErrorContext) -> bool:
        """Handle agent-specific errors where alternatives exist"""
        return context.agent_id is not None

    async def recover(self, error: Exception, context: ErrorContext) -> Dict[str, Any]:
        """Find and execute alternative agent"""
        # Get primary agent capabilities
        primary_agent = self.agent_registry.get(context.agent_id)
        if not primary_agent:
            raise error

        # Find alternative agents with similar capabilities
        alternatives = []
        for agent_id, agent in self.agent_registry.items():
            if agent_id == context.agent_id:
                continue

            # Check if agent has compatible capabilities
            if hasattr(primary_agent, "capabilities") and hasattr(agent, "capabilities"):
                if set(primary_agent.capabilities).intersection(agent.capabilities):
                    alternatives.append(agent_id)

        if not alternatives:
            raise error

        # Try alternatives in order
        for alt_agent_id in alternatives:
            try:
                alt_agent = self.agent_registry[alt_agent_id]
                result = await alt_agent.execute(context.input_data or {})

                return {
                    "action": "fallback",
                    "original_agent": context.agent_id,
                    "fallback_agent": alt_agent_id,
                    "result": result,
                }
            except Exception as alt_error:
                logger.warning(f"Fallback agent {alt_agent_id} also failed: {alt_error}")
                continue

        raise error


class CompensationStrategy(ErrorRecoveryStrategy):
    """Execute compensation actions for failed workflows (Saga pattern)"""

    def __init__(self, compensation_registry: Dict[str, Callable]):
        self.compensation_registry = compensation_registry

    async def can_handle(self, error: Exception, context: ErrorContext) -> bool:
        """Handle errors in multi-step workflows"""
        return context.workflow_id is not None and context.step_id is not None

    async def recover(self, error: Exception, context: ErrorContext) -> Dict[str, Any]:
        """Execute compensation for completed steps"""
        if not context.agent_state:
            raise error

        # Get completed steps from agent state
        completed_steps = context.agent_state.context.get("completed_steps", [])

        # Execute compensation in reverse order
        compensation_results = []
        for step_id in reversed(completed_steps):
            if step_id in self.compensation_registry:
                try:
                    compensation_func = self.compensation_registry[step_id]
                    result = await compensation_func(context.input_data or {})
                    compensation_results.append({"step_id": step_id, "compensation_result": result})
                except Exception as comp_error:
                    logger.error(f"Compensation for step {step_id} failed: {comp_error}")
                    compensation_results.append({"step_id": step_id, "error": str(comp_error)})

        return {
            "action": "compensation",
            "compensated_steps": compensation_results,
            "status": "partially_compensated" if compensation_results else "compensation_failed",
        }


class AIAssistedRecoveryStrategy(ErrorRecoveryStrategy):
    """Use AI to analyze and recover from errors"""

    def __init__(self, openai_client: Optional[AzureOpenAI] = None):
        self.openai_client = openai_client

    async def can_handle(self, error: Exception, context: ErrorContext) -> bool:
        """Handle complex errors that require analysis"""
        return self.openai_client is not None

    async def recover(self, error: Exception, context: ErrorContext) -> Dict[str, Any]:
        """Analyze error with AI and suggest recovery"""
        error_analysis = await self._analyze_error(error, context)

        if error_analysis.get("suggested_action") == "retry":
            # Try with modified parameters
            modified_input = self._modify_input_based_on_analysis(
                context.input_data or {}, error_analysis
            )

            return {
                "action": "ai_guided_retry",
                "analysis": error_analysis,
                "modified_input": modified_input,
                "suggestion": error_analysis.get("suggestion", ""),
            }

        elif error_analysis.get("suggested_action") == "escalate":
            # Human intervention needed
            await self._create_support_ticket(context, error_analysis)

            return {
                "action": "escalated",
                "ticket_created": True,
                "priority": error_analysis.get("priority", "medium"),
                "analysis": error_analysis,
            }

        else:
            raise error

    async def _analyze_error(self, error: Exception, context: ErrorContext) -> Dict[str, Any]:
        """Use AI to analyze the error and suggest recovery"""
        prompt = f"""
        Analyze this banking workflow error and suggest recovery:
        
        Error: {str(error)}
        Error Type: {type(error).__name__}
        Workflow: {context.workflow_id}
        Agent: {context.agent_id}
        Step: {context.step_id}
        Retry Count: {context.retry_count}
        
        Context:
        {json.dumps(context.input_data, indent=2) if context.input_data else 'No input data'}
        
        Provide:
        1. Error category (agent_error, data_error, network_error, etc.)
        2. Severity (low, medium, high, critical)
        3. Root cause analysis
        4. Suggested recovery action (retry, fallback, compensation, escalate)
        5. Specific parameters for retry if applicable
        6. Whether human intervention is needed
        """

        try:
            response = await asyncio.to_thread(
                self.openai_client.chat.completions.create,
                model="gpt-4",
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert in banking workflow error analysis.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.1,
                max_tokens=500,
            )

            analysis_text = response.choices[0].message.content

            # Parse the analysis (simplified - in practice would use structured output)
            return {
                "analysis": analysis_text,
                "suggested_action": "retry" if "retry" in analysis_text.lower() else "escalate",
                "priority": "high" if "critical" in analysis_text.lower() else "medium",
            }

        except Exception as e:
            logger.error(f"AI error analysis failed: {e}")
            return {
                "analysis": "AI analysis unavailable",
                "suggested_action": "escalate",
                "priority": "medium",
            }

    def _modify_input_based_on_analysis(
        self, input_data: Dict[str, Any], analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Modify input parameters based on AI analysis"""
        # Simplified implementation
        modified_input = input_data.copy()

        # Add retry context
        modified_input["_retry_context"] = {
            "reason": "ai_suggested_modification",
            "analysis_summary": analysis.get("analysis", ""),
        }

        return modified_input

    async def _create_support_ticket(self, context: ErrorContext, analysis: Dict[str, Any]) -> None:
        """Create support ticket for human intervention"""
        # Implementation would integrate with ticketing system
        logger.info(f"Creating support ticket for workflow {context.workflow_id}")
        logger.info(f"Error analysis: {analysis.get('analysis')}")


class ErrorHandler:
    """Main error handler orchestrating multiple recovery strategies"""

    def __init__(
        self,
        service_bus_connection_string: Optional[str] = None,
        openai_client: Optional[AzureOpenAI] = None,
        agent_registry: Optional[Dict[str, Any]] = None,
    ):
        """Initialize error handler with recovery strategies"""
        self.service_bus_connection_string = service_bus_connection_string
        self.openai_client = openai_client
        self.agent_registry = agent_registry or {}

        # Register recovery strategies
        self.strategies: List[ErrorRecoveryStrategy] = [
            RetryStrategy(max_retries=3),
            FallbackAgentStrategy(agent_registry),
            CompensationStrategy({}),
            AIAssistedRecoveryStrategy(openai_client),
        ]

        # Configure Azure Monitor for error telemetry
        self._configure_telemetry()

    def _configure_telemetry(self) -> None:
        """Configure telemetry for error tracking"""
        try:
            configure_azure_monitor()
            logger.info("Azure Monitor configured for error tracking")
        except Exception as e:
            logger.warning(f"Azure Monitor configuration failed: {e}")

    async def handle_error(
        self, error: Exception, context: ErrorContext, workflow_engine: Optional[Any] = None
    ) -> Dict[str, Any]:
        """Handle error with appropriate recovery strategy"""
        with tracer.start_as_current_span("error_handling") as span:
            # Log error with context
            self._log_error_with_context(error, context)

            # Record error telemetry
            self._record_error_telemetry(error, context)

            # Try recovery strategies in order
            recovery_result = None

            for strategy in self.strategies:
                try:
                    if await strategy.can_handle(error, context):
                        logger.info(f"Attempting recovery with {strategy.__class__.__name__}")

                        recovery_result = await strategy.recover(error, context)

                        if recovery_result:
                            span.set_attribute("recovery.strategy", strategy.__class__.__name__)
                            span.set_attribute("recovery.success", True)

                            logger.info(f"Recovery successful with {strategy.__class__.__name__}")
                            break

                except Exception as recovery_error:
                    logger.warning(
                        f"Recovery strategy {strategy.__class__.__name__} failed: {recovery_error}"
                    )
                    continue

            # If no strategy succeeded, escalate
            if not recovery_result:
                recovery_result = await self._escalate_to_human(error, context)
                span.set_attribute("recovery.escalated", True)

            # Update workflow state if workflow engine is provided
            if workflow_engine and context.instance_id:
                await self._update_workflow_state(
                    workflow_engine, context.instance_id, error, recovery_result
                )

            # Publish error event
            await self._publish_error_event(error, context, recovery_result)

            return recovery_result or {
                "action": "unknown",
                "status": "unrecoverable",
                "error": str(error),
            }

    async def register_compensation_action(self, step_id: str, compensation_func: Callable) -> None:
        """Register compensation action for a workflow step"""
        for strategy in self.strategies:
            if isinstance(strategy, CompensationStrategy):
                strategy.compensation_registry[step_id] = compensation_func
                logger.info(f"Registered compensation for step: {step_id}")
                break

    async def register_custom_strategy(
        self, strategy: ErrorRecoveryStrategy, priority: int = 0
    ) -> None:
        """Register custom recovery strategy"""
        self.strategies.insert(priority, strategy)
        logger.info(f"Registered custom recovery strategy: {strategy.__class__.__name__}")

    def _log_error_with_context(self, error: Exception, context: ErrorContext) -> None:
        """Log error with full context"""
        error_details = {
            "error_type": type(error).__name__,
            "error_message": str(error),
            "traceback": traceback.format_exc(),
            "context": {
                "workflow_id": context.workflow_id,
                "instance_id": context.instance_id,
                "agent_id": context.agent_id,
                "step_id": context.step_id,
                "retry_count": context.retry_count,
                "timestamp": context.timestamp.isoformat(),
            },
        }

        logger.error(json.dumps(error_details, indent=2))

    def _record_error_telemetry(self, error: Exception, context: ErrorContext) -> None:
        """Record error telemetry for monitoring"""
        # This would integrate with Azure Application Insights
        error_category = self._categorize_error(error)

        telemetry_data = {
            "error_category": error_category.value,
            "workflow_id": context.workflow_id,
            "agent_id": context.agent_id,
            "retry_count": context.retry_count,
            "exception_type": type(error).__name__,
        }

        logger.info(f"Error telemetry recorded: {telemetry_data}")

    def _categorize_error(self, error: Exception) -> ErrorCategory:
        """Categorize error for telemetry"""
        error_str = str(error).lower()

        if any(term in error_str for term in ["timeout", "timed out"]):
            return ErrorCategory.TIMEOUT_ERROR

        elif any(term in error_str for term in ["connection", "network", "socket"]):
            return ErrorCategory.NETWORK_ERROR

        elif any(term in error_str for term in ["validation", "invalid", "format"]):
            return ErrorCategory.VALIDATION_ERROR

        elif any(term in error_str for term in ["compliance", "regulation", "policy"]):
            return ErrorCategory.COMPLIANCE_ERROR

        elif any(term in error_str for term in ["auth", "security", "permission"]):
            return ErrorCategory.SECURITY_ERROR

        else:
            return ErrorCategory.AGENT_ERROR

    async def _escalate_to_human(self, error: Exception, context: ErrorContext) -> Dict[str, Any]:
        """Escalate error to human support"""
        # Create support ticket
        ticket_data = {
            "title": f"Workflow Error: {context.workflow_id}",
            "description": f"Error: {str(error)}\nContext: {json.dumps(context.__dict__, default=str)}",
            "priority": "high",
            "category": "workflow_error",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }

        logger.warning(f"Error escalated to human support: {ticket_data}")

        return {
            "action": "human_intervention",
            "ticket_created": True,
            "ticket_data": ticket_data,
            "message": "Error requires human intervention",
        }

    async def _update_workflow_state(
        self,
        workflow_engine: Any,
        instance_id: str,
        error: Exception,
        recovery_result: Dict[str, Any],
    ) -> None:
        """Update workflow state with error and recovery info"""
        try:
            instance = await workflow_engine.get_workflow_status(instance_id)
            if instance:
                error_info = {
                    "error": str(error),
                    "recovery_action": recovery_result.get("action"),
                    "recovery_timestamp": datetime.now(timezone.utc).isoformat(),
                }

                if "error_info" not in instance.execution_context:
                    instance.execution_context["error_info"] = []

                instance.execution_context["error_info"].append(error_info)

        except Exception as e:
            logger.error(f"Failed to update workflow state: {e}")

    async def _publish_error_event(
        self, error: Exception, context: ErrorContext, recovery_result: Dict[str, Any]
    ) -> None:
        """Publish error event to Service Bus"""
        if not self.service_bus_connection_string:
            return

        try:
            from azure.servicebus.aio import ServiceBusClient
            from azure.servicebus import ServiceBusMessage

            async with ServiceBusClient.from_connection_string(
                self.service_bus_connection_string
            ) as client:
                sender = client.get_topic_sender(topic_name="error-events")

                event_message = ServiceBusMessage(
                    body=json.dumps(
                        {
                            "event_type": "workflow_error",
                            "error": str(error),
                            "error_type": type(error).__name__,
                            "context": context.__dict__,
                            "recovery_result": recovery_result,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    ),
                    application_properties={
                        "message_type": "error_event",
                        "severity": "high",
                        "workflow_id": context.workflow_id,
                    },
                )

                await sender.send_messages(event_message)
                logger.info("Error event published to Service Bus")

        except Exception as e:
            logger.error(f"Failed to publish error event: {e}")

    async def get_error_statistics(
        self, start_time: datetime, end_time: datetime
    ) -> Dict[str, Any]:
        """Get error statistics for monitoring and reporting"""
        # This would query telemetry data
        return {
            "period": {"start": start_time.isoformat(), "end": end_time.isoformat()},
            "total_errors": 0,
            "by_category": {},
            "by_severity": {},
            "recovery_success_rate": 0.0,
            "most_common_error": None,
        }
