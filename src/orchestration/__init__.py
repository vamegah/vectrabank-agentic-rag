"""
Orchestration Layer for VectraBank Multi-Agent System

This module provides workflow orchestration, state management, and error handling
for multi-agent banking workflows.
"""

from .engines.workflow_engine import (
    WorkflowEngine,
    WorkflowDefinition,
    WorkflowStep,
    WorkflowInstance,
    WorkflowStatus,
)
from .engines.state_coordinator import SharedStateManager
from .engines.error_handler import ErrorHandler, ErrorContext, ErrorRecoveryStrategy

from .patterns.sequential_orchestration import SequentialOrchestrator
from .patterns.parallel_orchestration import ParallelOrchestrator
from .patterns.fan_out_fan_in import FanOutFanInOrchestrator
from .patterns.saga_pattern import SagaOrchestrator, SagaDefinition, SagaStep

from .workflows.customer_onboarding import (
    CustomerOnboardingWorkflow,
    CustomerOnboardingInput,
    CustomerOnboardingOutput,
)
from .workflows.loan_application import (
    LoanApplicationWorkflow,
    LoanApplicationInput,
    LoanApplicationOutput,
)
from .workflows.fraud_investigation import (
    FraudInvestigationWorkflow,
    FraudAlertInput,
    InvestigationOutput,
)
from .workflows.complaint_resolution import (
    ComplaintResolutionWorkflow,
    ComplaintInput,
    ResolutionOutput,
)

__all__ = [
    # Engines
    "WorkflowEngine",
    "WorkflowDefinition",
    "WorkflowStep",
    "WorkflowInstance",
    "WorkflowStatus",
    "SharedStateManager",
    "ErrorHandler",
    "ErrorContext",
    "ErrorRecoveryStrategy",
    # Patterns
    "SequentialOrchestrator",
    "ParallelOrchestrator",
    "FanOutFanInOrchestrator",
    "SagaOrchestrator",
    "SagaDefinition",
    "SagaStep",
    # Workflows
    "CustomerOnboardingWorkflow",
    "CustomerOnboardingInput",
    "CustomerOnboardingOutput",
    "LoanApplicationWorkflow",
    "LoanApplicationInput",
    "LoanApplicationOutput",
    "FraudInvestigationWorkflow",
    "FraudAlertInput",
    "InvestigationOutput",
    "ComplaintResolutionWorkflow",
    "ComplaintInput",
    "ResolutionOutput",
]
