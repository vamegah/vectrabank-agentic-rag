"""
Banking Workflows for VectraBank Multi-Agent System

This module contains predefined banking workflows for common banking operations.
"""

from .customer_onboarding import (
    CustomerOnboardingWorkflow,
    CustomerOnboardingInput,
    CustomerOnboardingOutput,
)
from .loan_application import LoanApplicationWorkflow, LoanApplicationInput, LoanApplicationOutput
from .fraud_investigation import FraudInvestigationWorkflow, FraudAlertInput, InvestigationOutput
from .complaint_resolution import ComplaintResolutionWorkflow, ComplaintInput, ResolutionOutput

__all__ = [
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
