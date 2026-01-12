"""Semantic Kernel integration for VectraBank"""

from .kernel_factory import KernelFactory
from .sk_agent import SKAgent, SKRouterAgent, SKCoordinatorAgent
from .specialized_agents import (
    SKAccountAgent,
    SKLoanAgent,
    SKFraudAgent,
    SKDocumentAgent,
    SKSupportAgent
)
from .plugins import (
    AccountPlugin,
    TransactionPlugin,
    LoanPlugin,
    FraudDetectionPlugin,
    DocumentRetrievalPlugin
)

__all__ = [
    "KernelFactory",
    "SKAgent",
    "SKRouterAgent",
    "SKCoordinatorAgent",
    "SKAccountAgent",
    "SKLoanAgent",
    "SKFraudAgent",
    "SKDocumentAgent",
    "SKSupportAgent",
    "AccountPlugin",
    "TransactionPlugin",
    "LoanPlugin",
    "FraudDetectionPlugin",
    "DocumentRetrievalPlugin"
]
