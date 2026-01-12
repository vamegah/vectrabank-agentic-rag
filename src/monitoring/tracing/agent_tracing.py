# Agent tracing
# src/monitoring/tracing/agent_tracing.py
"""
Specialized tracing for multi-agent interactions
"""

from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
import time
import uuid
import functools

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode, Span, SpanKind
from opentelemetry.context import Context

from .distributed_tracing import DistributedTracer


@dataclass
class AgentTrace:
    """Trace data for agent interactions"""

    agent_id: str
    agent_type: str
    operation: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    input_tokens: int = 0
    output_tokens: int = 0
    success: bool = True
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None
    child_spans: List["AgentTrace"] = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if self.child_spans is None:
            self.child_spans = []

    def complete(self, success: bool = True, error_message: Optional[str] = None):
        """Mark trace as complete"""
        self.end_time = datetime.now(timezone.utc)
        self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
        self.success = success
        self.error_message = error_message

    def add_child(self, child_trace: "AgentTrace"):
        """Add a child trace"""
        self.child_spans.append(child_trace)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = asdict(self)
        result["start_time"] = self.start_time.isoformat() + "Z"
        if self.end_time:
            result["end_time"] = self.end_time.isoformat() + "Z"
        result["child_spans"] = [child.to_dict() for child in self.child_spans]
        return result


class AgentTracer:
    """Specialized tracer for agent operations"""

    def __init__(self, distributed_tracer: DistributedTracer):
        self.distributed_tracer = distributed_tracer
        self.tracer = distributed_tracer.tracer

        # Store active agent traces
        self.active_traces: Dict[str, AgentTrace] = {}
        self.trace_hierarchy: Dict[str, List[str]] = {}  # parent -> children

    def start_agent_trace(
        self,
        agent_id: str,
        agent_type: str,
        operation: str,
        parent_trace_id: Optional[str] = None,
        **metadata,
    ) -> tuple[str, Span]:
        """Start a trace for an agent operation"""
        # Generate trace ID
        trace_id = f"agent_{agent_id}_{int(time.time())}_{uuid.uuid4().hex[:8]}"

        # Get parent context if available
        parent_context = None
        if parent_trace_id and parent_trace_id in self.active_traces:
            # In a real implementation, we would get the parent span context
            # For now, we'll create a new span
            pass

        # Create OpenTelemetry span
        span = self.tracer.start_span(
            name=f"agent.{agent_type}.{operation}",
            kind=SpanKind.INTERNAL,
            attributes={
                "agent.id": agent_id,
                "agent.type": agent_type,
                "agent.operation": operation,
                "component": "vectrabank-agent",
                "trace.id": trace_id,
                **metadata,
            },
        )

        # Create agent trace
        agent_trace = AgentTrace(
            agent_id=agent_id,
            agent_type=agent_type,
            operation=operation,
            start_time=datetime.now(timezone.utc),
            metadata=metadata,
        )

        # Store trace
        self.active_traces[trace_id] = agent_trace

        # Update hierarchy
        if parent_trace_id:
            if parent_trace_id not in self.trace_hierarchy:
                self.trace_hierarchy[parent_trace_id] = []
            self.trace_hierarchy[parent_trace_id].append(trace_id)

        return trace_id, span

    def complete_agent_trace(
        self,
        trace_id: str,
        span: Span,
        success: bool = True,
        error_message: Optional[str] = None,
        input_tokens: int = 0,
        output_tokens: int = 0,
        **additional_metadata,
    ):
        """Complete an agent trace"""
        if trace_id not in self.active_traces:
            return

        agent_trace = self.active_traces[trace_id]

        # Update trace
        agent_trace.complete(success, error_message)
        agent_trace.input_tokens = input_tokens
        agent_trace.output_tokens = output_tokens
        agent_trace.metadata.update(additional_metadata)

        # Update span
        span.set_attribute("agent.input_tokens", input_tokens)
        span.set_attribute("agent.output_tokens", output_tokens)
        span.set_attribute("agent.success", success)

        if success:
            span.set_status(Status(StatusCode.OK))
        else:
            span.set_status(Status(StatusCode.ERROR, error_message))
            if error_message:
                span.record_exception(Exception(error_message))

        span.end()

        # Remove from active traces if no parent or parent is complete
        # (In production, we might want to keep them for a while for analysis)

    def trace_agent_operation(
        self, agent_id: str, agent_type: str, operation: Optional[str] = None
    ):
        """Decorator to trace agent operations"""

        def decorator(func):
            operation_name = operation or func.__name__

            @functools.wraps(func)
            def wrapper(*args, **kwargs):
                # Extract parent trace ID from context if available
                parent_trace_id = kwargs.pop("parent_trace_id", None)

                # Start trace
                trace_id, span = self.start_agent_trace(
                    agent_id=agent_id,
                    agent_type=agent_type,
                    operation=operation_name,
                    parent_trace_id=parent_trace_id,
                    function=func.__name__,
                    module=func.__module__,
                )

                try:
                    # Execute function
                    result = func(*args, **kwargs, trace_id=trace_id)

                    # Complete trace
                    self.complete_agent_trace(trace_id=trace_id, span=span, success=True)

                    return result

                except Exception as e:
                    # Complete trace with error
                    self.complete_agent_trace(
                        trace_id=trace_id,
                        span=span,
                        success=False,
                        error_message=str(e),
                        error_type=type(e).__name__,
                    )
                    raise

            return wrapper

        return decorator

    def record_agent_decision(
        self,
        trace_id: str,
        decision: str,
        confidence: float,
        alternatives: Optional[List[str]] = None,
        reasoning: Optional[str] = None,
    ):
        """Record an agent decision in the trace"""
        if trace_id in self.active_traces:
            span = trace.get_current_span()

            span.add_event(
                "agent.decision",
                attributes={
                    "agent.decision": decision,
                    "agent.confidence": confidence,
                    "agent.alternatives": str(alternatives) if alternatives else "",
                    "agent.reasoning": reasoning or "",
                },
            )

    def record_agent_retrieval(
        self,
        trace_id: str,
        query: str,
        documents_retrieved: int,
        sources: List[str],
        retrieval_time_ms: float,
    ):
        """Record a retrieval operation in the trace"""
        if trace_id in self.active_traces:
            span = trace.get_current_span()

            span.add_event(
                "agent.retrieval",
                attributes={
                    "retrieval.query": query[:100],  # Truncate
                    "retrieval.documents_count": documents_retrieved,
                    "retrieval.sources": ", ".join(sources),
                    "retrieval.time_ms": retrieval_time_ms,
                },
            )

    def record_agent_generation(
        self,
        trace_id: str,
        prompt: str,
        response: str,
        model: str,
        generation_time_ms: float,
        tokens_used: int,
    ):
        """Record a generation operation in the trace"""
        if trace_id in self.active_traces:
            span = trace.get_current_span()

            span.add_event(
                "agent.generation",
                attributes={
                    "generation.model": model,
                    "generation.prompt_length": len(prompt),
                    "generation.response_length": len(response),
                    "generation.tokens_used": tokens_used,
                    "generation.time_ms": generation_time_ms,
                },
            )

    def get_agent_trace(self, trace_id: str) -> Optional[AgentTrace]:
        """Get an agent trace by ID"""
        return self.active_traces.get(trace_id)

    def get_agent_traces(
        self,
        agent_id: Optional[str] = None,
        agent_type: Optional[str] = None,
        operation: Optional[str] = None,
        time_window_minutes: Optional[int] = None,
    ) -> List[AgentTrace]:
        """Get agent traces with filters"""
        traces = list(self.active_traces.values())

        # Apply filters
        if agent_id:
            traces = [t for t in traces if t.agent_id == agent_id]

        if agent_type:
            traces = [t for t in traces if t.agent_type == agent_type]

        if operation:
            traces = [t for t in traces if t.operation == operation]

        if time_window_minutes:
            cutoff = datetime.now(timezone.utc) - timedelta(minutes=time_window_minutes)
            traces = [t for t in traces if t.start_time >= cutoff]

        return sorted(traces, key=lambda t: t.start_time, reverse=True)

    def analyze_agent_performance(
        self, agent_id: str, time_window_hours: int = 24
    ) -> Dict[str, Any]:
        """Analyze agent performance from traces"""
        traces = self.get_agent_traces(
            agent_id=agent_id, time_window_minutes=time_window_hours * 60
        )

        if not traces:
            return {"agent_id": agent_id, "total_traces": 0}

        # Calculate metrics
        successful_traces = [t for t in traces if t.success]
        failed_traces = [t for t in traces if not t.success]

        total_duration = sum(t.duration_ms or 0 for t in traces if t.duration_ms)
        total_input_tokens = sum(t.input_tokens for t in traces)
        total_output_tokens = sum(t.output_tokens for t in traces)

        # Group by operation
        operations = {}
        for trace in traces:
            op = trace.operation
            if op not in operations:
                operations[op] = {
                    "count": 0,
                    "successful": 0,
                    "failed": 0,
                    "total_duration_ms": 0,
                    "avg_duration_ms": 0,
                }

            ops = operations[op]
            ops["count"] += 1
            if trace.success:
                ops["successful"] += 1
            else:
                ops["failed"] += 1

            if trace.duration_ms:
                ops["total_duration_ms"] += trace.duration_ms

        # Calculate averages
        for op in operations:
            ops = operations[op]
            if ops["count"] > 0:
                ops["success_rate"] = (ops["successful"] / ops["count"]) * 100
                ops["avg_duration_ms"] = ops["total_duration_ms"] / ops["count"]

        return {
            "agent_id": agent_id,
            "time_window_hours": time_window_hours,
            "total_traces": len(traces),
            "successful_traces": len(successful_traces),
            "failed_traces": len(failed_traces),
            "success_rate": (len(successful_traces) / len(traces)) * 100 if traces else 0,
            "average_duration_ms": total_duration / len(traces) if traces else 0,
            "total_input_tokens": total_input_tokens,
            "total_output_tokens": total_output_tokens,
            "tokens_per_second": (
                (total_input_tokens + total_output_tokens) / (total_duration / 1000)
                if total_duration > 0
                else 0
            ),
            "operations": operations,
            "common_errors": self._extract_common_errors(failed_traces),
        }

    def _extract_common_errors(self, traces: List[AgentTrace]) -> List[Dict[str, Any]]:
        """Extract common errors from failed traces"""
        error_counts = {}

        for trace in traces:
            if trace.error_message:
                # Simple error categorization
                error_lower = trace.error_message.lower()

                if "timeout" in error_lower:
                    error_type = "timeout"
                elif "rate limit" in error_lower:
                    error_type = "rate_limit"
                elif "authentication" in error_lower or "auth" in error_lower:
                    error_type = "authentication"
                elif "not found" in error_lower:
                    error_type = "not_found"
                elif "validation" in error_lower:
                    error_type = "validation"
                else:
                    error_type = "other"

                error_counts[error_type] = error_counts.get(error_type, 0) + 1

        return [
            {"error_type": error_type, "count": count}
            for error_type, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
        ]

    def export_traces_for_analysis(
        self,
        output_format: str = "json",
        include_completed: bool = True,
        include_active: bool = False,
    ) -> Any:
        """Export traces for external analysis"""
        traces_to_export = []

        if include_completed:
            # Get all traces that have end_time (completed)
            completed = [t for t in self.active_traces.values() if t.end_time]
            traces_to_export.extend(completed)

        if include_active:
            # Get active traces
            active = [t for t in self.active_traces.values() if not t.end_time]
            traces_to_export.extend(active)

        # Sort by start time
        traces_to_export.sort(key=lambda t: t.start_time)

        if output_format == "json":
            return [t.to_dict() for t in traces_to_export]
        elif output_format == "csv":
            # Convert to CSV format
            import csv
            import io

            output = io.StringIO()
            writer = csv.DictWriter(
                output,
                fieldnames=[
                    "agent_id",
                    "agent_type",
                    "operation",
                    "start_time",
                    "end_time",
                    "duration_ms",
                    "input_tokens",
                    "output_tokens",
                    "success",
                    "error_message",
                ],
            )

            writer.writeheader()
            for trace in traces_to_export:
                row = {
                    "agent_id": trace.agent_id,
                    "agent_type": trace.agent_type,
                    "operation": trace.operation,
                    "start_time": trace.start_time.isoformat() + "Z",
                    "end_time": trace.end_time.isoformat() + "Z" if trace.end_time else "",
                    "duration_ms": trace.duration_ms or 0,
                    "input_tokens": trace.input_tokens,
                    "output_tokens": trace.output_tokens,
                    "success": trace.success,
                    "error_message": trace.error_message or "",
                }
                writer.writerow(row)

            return output.getvalue()
        else:
            raise ValueError(f"Unsupported output format: {output_format}")
