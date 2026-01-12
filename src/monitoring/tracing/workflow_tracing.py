# Workflow tracing
# src/monitoring/tracing/workflow_tracing.py
"""
Workflow tracing for multi-agent orchestration
"""

from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import time
import uuid
import json
from enum import Enum

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode, Span, SpanKind

from .distributed_tracing import DistributedTracer
from .agent_tracing import AgentTracer


class WorkflowStatus(Enum):
    """Workflow status enumeration"""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class WorkflowStep:
    """Workflow step definition"""

    step_id: str
    agent_id: str
    agent_type: str
    operation: str
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    status: WorkflowStatus = WorkflowStatus.PENDING
    error_message: Optional[str] = None
    dependencies: List[str] = None

    def __post_init__(self):
        if self.dependencies is None:
            self.dependencies = []

    def start(self):
        """Mark step as started"""
        self.start_time = datetime.now(timezone.utc)
        self.status = WorkflowStatus.RUNNING

    def complete(self, output_data: Optional[Dict[str, Any]] = None, success: bool = True):
        """Mark step as completed"""
        self.end_time = datetime.now(timezone.utc)
        self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
        self.output_data = output_data
        self.status = WorkflowStatus.COMPLETED if success else WorkflowStatus.FAILED

    def fail(self, error_message: str):
        """Mark step as failed"""
        self.end_time = datetime.now(timezone.utc)
        if self.start_time:
            self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
        self.status = WorkflowStatus.FAILED
        self.error_message = error_message

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = asdict(self)
        result["status"] = self.status.value
        if self.start_time:
            result["start_time"] = self.start_time.isoformat() + "Z"
        if self.end_time:
            result["end_time"] = self.end_time.isoformat() + "Z"
        return result


@dataclass
class WorkflowTrace:
    """Complete workflow trace"""

    workflow_id: str
    workflow_type: str
    customer_id: Optional[str] = None
    session_id: Optional[str] = None
    start_time: datetime = None
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    status: WorkflowStatus = WorkflowStatus.PENDING
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    steps: Dict[str, WorkflowStep] = None
    execution_path: List[str] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.start_time is None:
            self.start_time = datetime.now(timezone.utc)
        if self.steps is None:
            self.steps = {}
        if self.execution_path is None:
            self.execution_path = []
        if self.metadata is None:
            self.metadata = {}

    def start(self):
        """Mark workflow as started"""
        self.status = WorkflowStatus.RUNNING

    def complete(self, output_data: Optional[Dict[str, Any]] = None):
        """Mark workflow as completed"""
        self.end_time = datetime.now(timezone.utc)
        self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
        self.output_data = output_data
        self.status = WorkflowStatus.COMPLETED

    def fail(self, error_message: str):
        """Mark workflow as failed"""
        self.end_time = datetime.now(timezone.utc)
        self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
        self.status = WorkflowStatus.FAILED
        self.error_message = error_message

    def add_step(self, step: WorkflowStep):
        """Add a step to the workflow"""
        self.steps[step.step_id] = step

    def record_step_execution(self, step_id: str):
        """Record step execution in path"""
        self.execution_path.append(step_id)

    def get_step(self, step_id: str) -> Optional[WorkflowStep]:
        """Get a step by ID"""
        return self.steps.get(step_id)

    def get_completed_steps(self) -> List[WorkflowStep]:
        """Get all completed steps"""
        return [step for step in self.steps.values() if step.status == WorkflowStatus.COMPLETED]

    def get_failed_steps(self) -> List[WorkflowStep]:
        """Get all failed steps"""
        return [step for step in self.steps.values() if step.status == WorkflowStatus.FAILED]

    def get_pending_steps(self) -> List[WorkflowStep]:
        """Get all pending steps"""
        return [step for step in self.steps.values() if step.status == WorkflowStatus.PENDING]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = asdict(self)
        result["status"] = self.status.value
        result["start_time"] = self.start_time.isoformat() + "Z"
        if self.end_time:
            result["end_time"] = self.end_time.isoformat() + "Z"
        result["steps"] = {step_id: step.to_dict() for step_id, step in self.steps.items()}
        return result


class WorkflowTracer:
    """Tracer for multi-agent workflows"""

    def __init__(self, distributed_tracer: DistributedTracer, agent_tracer: AgentTracer):
        self.distributed_tracer = distributed_tracer
        self.agent_tracer = agent_tracer
        self.tracer = distributed_tracer.tracer

        # Store active workflows
        self.active_workflows: Dict[str, WorkflowTrace] = {}
        self.workflow_spans: Dict[str, Span] = {}

        # Workflow templates
        self.workflow_templates: Dict[str, Dict] = {}

    def start_workflow(
        self,
        workflow_type: str,
        workflow_id: Optional[str] = None,
        customer_id: Optional[str] = None,
        session_id: Optional[str] = None,
        input_data: Optional[Dict[str, Any]] = None,
        **metadata,
    ) -> tuple[str, Span, WorkflowTrace]:
        """Start a new workflow trace"""
        # Generate workflow ID if not provided
        if workflow_id is None:
            workflow_id = f"wf_{workflow_type}_{int(time.time())}_{uuid.uuid4().hex[:8]}"

        # Create OpenTelemetry span
        span = self.tracer.start_span(
            name=f"workflow.{workflow_type}",
            kind=SpanKind.INTERNAL,
            attributes={
                "workflow.id": workflow_id,
                "workflow.type": workflow_type,
                "customer.id": customer_id or "unknown",
                "session.id": session_id or "unknown",
                "component": "vectrabank-workflow",
                **metadata,
            },
        )

        # Create workflow trace
        workflow_trace = WorkflowTrace(
            workflow_id=workflow_id,
            workflow_type=workflow_type,
            customer_id=customer_id,
            session_id=session_id,
            input_data=input_data,
            metadata=metadata,
        )

        workflow_trace.start()

        # Store references
        self.active_workflows[workflow_id] = workflow_trace
        self.workflow_spans[workflow_id] = span

        return workflow_id, span, workflow_trace

    def add_workflow_step(
        self,
        workflow_id: str,
        step_id: str,
        agent_id: str,
        agent_type: str,
        operation: str,
        input_data: Optional[Dict[str, Any]] = None,
        dependencies: Optional[List[str]] = None,
    ) -> Optional[WorkflowStep]:
        """Add a step to a workflow"""
        if workflow_id not in self.active_workflows:
            return None

        workflow = self.active_workflows[workflow_id]

        step = WorkflowStep(
            step_id=step_id,
            agent_id=agent_id,
            agent_type=agent_type,
            operation=operation,
            input_data=input_data,
            dependencies=dependencies or [],
        )

        workflow.add_step(step)
        return step

    def start_workflow_step(
        self, workflow_id: str, step_id: str
    ) -> Optional[tuple[str, Span, WorkflowStep]]:
        """Start execution of a workflow step"""
        if workflow_id not in self.active_workflows:
            return None

        workflow = self.active_workflows[workflow_id]
        step = workflow.get_step(step_id)

        if not step:
            return None

        # Mark step as started
        step.start()

        # Record in execution path
        workflow.record_step_execution(step_id)

        # Create span for the step
        span = self.tracer.start_span(
            name=f"workflow.step.{step.operation}",
            kind=SpanKind.INTERNAL,
            attributes={
                "workflow.id": workflow_id,
                "workflow.type": workflow.workflow_type,
                "step.id": step_id,
                "agent.id": step.agent_id,
                "agent.type": step.agent_type,
                "step.operation": step.operation,
                "component": "vectrabank-workflow-step",
            },
        )

        return workflow_id, span, step

    def complete_workflow_step(
        self,
        workflow_id: str,
        step_id: str,
        span: Span,
        output_data: Optional[Dict[str, Any]] = None,
        success: bool = True,
        error_message: Optional[str] = None,
    ):
        """Complete a workflow step"""
        if workflow_id not in self.active_workflows:
            return

        workflow = self.active_workflows[workflow_id]
        step = workflow.get_step(step_id)

        if not step:
            return

        if success:
            step.complete(output_data, success=True)
            span.set_status(Status(StatusCode.OK))

            # Record step output
            if output_data:
                # Don't record sensitive data
                safe_output = {k: v for k, v in output_data.items() if not self._is_sensitive(k)}
                span.set_attribute("step.output", json.dumps(safe_output))
        else:
            step.fail(error_message or "Unknown error")
            span.set_status(Status(StatusCode.ERROR, error_message))
            if error_message:
                span.record_exception(Exception(error_message))

        span.end()

    def complete_workflow(
        self,
        workflow_id: str,
        output_data: Optional[Dict[str, Any]] = None,
        success: bool = True,
        error_message: Optional[str] = None,
    ):
        """Complete a workflow"""
        if workflow_id not in self.active_workflows:
            return

        workflow = self.active_workflows[workflow_id]
        span = self.workflow_spans.get(workflow_id)

        if success:
            workflow.complete(output_data)
            if span:
                span.set_status(Status(StatusCode.OK))
                # Record workflow output
                if output_data:
                    safe_output = {
                        k: v for k, v in output_data.items() if not self._is_sensitive(k)
                    }
                    span.set_attribute("workflow.output", json.dumps(safe_output))
        else:
            workflow.fail(error_message or "Workflow failed")
            if span:
                span.set_status(Status(StatusCode.ERROR, error_message))
                if error_message:
                    span.record_exception(Exception(error_message))

        if span:
            span.end()
            del self.workflow_spans[workflow_id]

        # Keep workflow trace for analysis (in production, store in database)
        # For now, we'll keep it in memory

    def _is_sensitive(self, key: str) -> bool:
        """Check if a key contains sensitive data"""
        sensitive_keywords = [
            "password",
            "secret",
            "token",
            "key",
            "credit",
            "card",
            "ssn",
            "social",
            "security",
            "account",
            "pin",
            "cvv",
        ]

        key_lower = key.lower()
        return any(keyword in key_lower for keyword in sensitive_keywords)

    def get_workflow_trace(self, workflow_id: str) -> Optional[WorkflowTrace]:
        """Get workflow trace by ID"""
        return self.active_workflows.get(workflow_id)

    def get_active_workflows(self) -> List[WorkflowTrace]:
        """Get all active workflows"""
        return [wf for wf in self.active_workflows.values() if wf.status == WorkflowStatus.RUNNING]

    def get_workflow_metrics(
        self, workflow_type: Optional[str] = None, time_window_hours: int = 24
    ) -> Dict[str, Any]:
        """Get workflow performance metrics"""
        workflows = list(self.active_workflows.values())

        # Filter by time window
        cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
        workflows = [wf for wf in workflows if wf.start_time >= cutoff]

        # Filter by type if specified
        if workflow_type:
            workflows = [wf for wf in workflows if wf.workflow_type == workflow_type]

        if not workflows:
            return {"total_workflows": 0}

        # Calculate metrics
        completed = [wf for wf in workflows if wf.status == WorkflowStatus.COMPLETED]
        failed = [wf for wf in workflows if wf.status == WorkflowStatus.FAILED]
        running = [wf for wf in workflows if wf.status == WorkflowStatus.RUNNING]

        total_duration = sum(wf.duration_ms or 0 for wf in completed)
        total_steps = sum(len(wf.steps) for wf in workflows)
        completed_steps = sum(len(wf.get_completed_steps()) for wf in workflows)

        # Step execution analysis
        step_durations = []
        step_success_rates = {}

        for wf in workflows:
            for step in wf.steps.values():
                if step.duration_ms:
                    step_durations.append(step.duration_ms)

                if step.operation not in step_success_rates:
                    step_success_rates[step.operation] = {"total": 0, "successful": 0}

                step_success_rates[step.operation]["total"] += 1
                if step.status == WorkflowStatus.COMPLETED:
                    step_success_rates[step.operation]["successful"] += 1

        # Calculate success rates per operation
        operation_metrics = {}
        for operation, counts in step_success_rates.items():
            success_rate = (
                (counts["successful"] / counts["total"]) * 100 if counts["total"] > 0 else 0
            )
            operation_metrics[operation] = {
                "total": counts["total"],
                "successful": counts["successful"],
                "success_rate": success_rate,
            }

        return {
            "time_window_hours": time_window_hours,
            "total_workflows": len(workflows),
            "completed_workflows": len(completed),
            "failed_workflows": len(failed),
            "running_workflows": len(running),
            "success_rate": (len(completed) / len(workflows)) * 100 if workflows else 0,
            "average_duration_ms": total_duration / len(completed) if completed else 0,
            "total_steps": total_steps,
            "completed_steps": completed_steps,
            "step_completion_rate": (completed_steps / total_steps) * 100 if total_steps > 0 else 0,
            "average_step_duration_ms": (
                sum(step_durations) / len(step_durations) if step_durations else 0
            ),
            "operation_metrics": operation_metrics,
            "common_workflow_errors": self._analyze_workflow_errors(failed),
        }

    def _analyze_workflow_errors(
        self, failed_workflows: List[WorkflowTrace]
    ) -> List[Dict[str, Any]]:
        """Analyze workflow failures"""
        error_patterns = {}

        for wf in failed_workflows:
            if wf.error_message:
                # Simple error categorization
                error_lower = wf.error_message.lower()

                if "timeout" in error_lower:
                    error_type = "timeout"
                elif "agent" in error_lower and "failed" in error_lower:
                    error_type = "agent_failure"
                elif "dependency" in error_lower:
                    error_type = "dependency_failure"
                elif "validation" in error_lower:
                    error_type = "validation_error"
                elif "resource" in error_lower:
                    error_type = "resource_unavailable"
                else:
                    error_type = "other"

                error_patterns[error_type] = error_patterns.get(error_type, 0) + 1

        # Also check which steps failed most often
        step_failures = {}
        for wf in failed_workflows:
            for step in wf.get_failed_steps():
                step_key = f"{step.agent_type}.{step.operation}"
                step_failures[step_key] = step_failures.get(step_key, 0) + 1

        return {
            "error_patterns": [
                {"error_type": error_type, "count": count}
                for error_type, count in sorted(
                    error_patterns.items(), key=lambda x: x[1], reverse=True
                )
            ],
            "step_failures": [
                {"step": step, "failure_count": count}
                for step, count in sorted(step_failures.items(), key=lambda x: x[1], reverse=True)[
                    :5
                ]  # Top 5 failing steps
            ],
        }

    def visualize_workflow_execution(self, workflow_id: str) -> Dict[str, Any]:
        """Create visualization data for workflow execution"""
        workflow = self.get_workflow_trace(workflow_id)
        if not workflow:
            return {"error": "Workflow not found"}

        # Create nodes for visualization
        nodes = []
        edges = []

        # Add workflow as root node
        nodes.append(
            {
                "id": workflow_id,
                "type": "workflow",
                "label": f"{workflow.workflow_type} ({workflow_id})",
                "status": workflow.status.value,
                "data": {
                    "start_time": workflow.start_time.isoformat() + "Z",
                    "duration_ms": workflow.duration_ms,
                },
            }
        )

        # Add step nodes
        for step_id, step in workflow.steps.items():
            nodes.append(
                {
                    "id": step_id,
                    "type": "step",
                    "label": f"{step.operation} ({step.agent_type})",
                    "status": step.status.value,
                    "data": {
                        "agent_id": step.agent_id,
                        "duration_ms": step.duration_ms,
                        "start_time": (
                            step.start_time.isoformat() + "Z" if step.start_time else None
                        ),
                        "end_time": step.end_time.isoformat() + "Z" if step.end_time else None,
                    },
                }
            )

            # Connect step to workflow
            edges.append({"from": workflow_id, "to": step_id, "type": "contains"})

            # Add dependency edges
            for dep_id in step.dependencies:
                if dep_id in workflow.steps:
                    edges.append({"from": dep_id, "to": step_id, "type": "depends_on"})

        # Create execution path edges
        for i in range(1, len(workflow.execution_path)):
            prev_step = workflow.execution_path[i - 1]
            curr_step = workflow.execution_path[i]

            edges.append({"from": prev_step, "to": curr_step, "type": "executed_after"})

        return {
            "workflow_id": workflow_id,
            "workflow_type": workflow.workflow_type,
            "status": workflow.status.value,
            "nodes": nodes,
            "edges": edges,
            "execution_path": workflow.execution_path,
            "statistics": {
                "total_steps": len(workflow.steps),
                "completed_steps": len(workflow.get_completed_steps()),
                "failed_steps": len(workflow.get_failed_steps()),
                "pending_steps": len(workflow.get_pending_steps()),
            },
        }

    def register_workflow_template(self, template_id: str, template: Dict[str, Any]):
        """Register a workflow template"""
        self.workflow_templates[template_id] = template

    def create_workflow_from_template(
        self,
        template_id: str,
        workflow_id: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Optional[tuple[str, WorkflowTrace]]:
        """Create a workflow from a template"""
        if template_id not in self.workflow_templates:
            return None

        template = self.workflow_templates[template_id]

        # Generate workflow ID if not provided
        if workflow_id is None:
            workflow_id = f"wf_{template_id}_{int(time.time())}_{uuid.uuid4().hex[:8]}"

        # Create workflow
        workflow_trace = WorkflowTrace(
            workflow_id=workflow_id,
            workflow_type=template_id,
            metadata={"template_id": template_id, "parameters": parameters or {}},
        )

        # Add steps from template
        if "steps" in template:
            for step_def in template["steps"]:
                step = WorkflowStep(
                    step_id=step_def.get("id", str(uuid.uuid4())),
                    agent_id=step_def.get("agent_id", "unknown"),
                    agent_type=step_def.get("agent_type", "unknown"),
                    operation=step_def.get("operation", "unknown"),
                    dependencies=step_def.get("dependencies", []),
                )
                workflow_trace.add_step(step)

        self.active_workflows[workflow_id] = workflow_trace

        return workflow_id, workflow_trace
