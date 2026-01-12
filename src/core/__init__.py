"""
VectraBank Core Module
Multi-Agent RAG System for Banking
"""

__version__ = "1.0.0"
__author__ = "VectraBank Team"

# Core domain exports
from .domain.entities.banking_entities import (
    Customer,
    Account,
    Transaction,
    Loan,
    Product,
    AccountType,
    TransactionType,
    TransactionStatus,
    CustomerTier,
)
from .domain.entities.customer_entities import (
    CustomerProfile,
    CustomerAddress,
    CustomerDocument,
    CustomerSegment,
    InteractionHistory,
)
from .domain.entities.transaction_entities import (
    TransactionBatch,
    Merchant,
    TransactionPattern,
    WireTransfer,
    RecurringTransaction,
    FraudAlert,
)
from .domain.value_objects.banking_context import (
    BankingContext,
    ConversationType,
    CustomerIntent,
    SessionContext,
    RegulatoryContext,
    ProductContext,
)
from .domain.value_objects.agent_state import (
    AgentState,
    AgentMemory,
    AgentConfiguration,
    AgentStatus,
    AgentType,
    AgentCapability,
)
from .domain.aggregates.conversation_aggregate import (
    ConversationAggregate,
    ConversationTurn,
    AgentAssignment,
    ConversationStatus,
    TurnType,
)

# Application services exports
from .application.services.agent_orchestration import (
    AgentOrchestrationService,
    OrchestrationStrategy,
    SequentialOrchestration,
    ParallelOrchestration,
)
from .application.services.state_manager import StateManager
from .application.services.context_builder import ContextBuilder, ContextExtractor

# Ports (interfaces) exports
from .application.ports import (
    CustomerRepository,
    AccountRepository,
    TransactionRepository,
    AgentStateRepository,
    AgentMemoryRepository,
    ConversationRepository,
    VectorStore,
    MessageBroker,
    CacheStore,
    AuthenticationService,
    ComplianceService,
)

# Commands and Queries
from .application.commands import (
    Command,
    TransferFundsCommand,
    CreateAccountCommand,
    UpdateCustomerProfileCommand,
    ReportFraudCommand,
    CommandHandler,
    CommandBus,
)
from .application.queries import (
    Query,
    GetCustomerAccountsQuery,
    GetAccountBalanceQuery,
    SearchTransactionsQuery,
    QueryHandler,
    QueryBus,
)

print(f"VectraBank Core Module v{__version__} loaded successfully")
