"""
Ports (interfaces) for the application layer.
Following Hexagonal Architecture principles.
"""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from uuid import UUID

from ...domain.entities.banking_entities import Customer, Account, Transaction
from ...domain.value_objects.banking_context import BankingContext
from ...domain.value_objects.agent_state import AgentState, AgentMemory
from ...domain.aggregates.conversation_aggregate import ConversationAggregate


class CustomerRepository(ABC):
    """Repository interface for Customer entities"""

    @abstractmethod
    async def get_by_id(self, customer_id: UUID) -> Optional[Customer]:
        pass

    @abstractmethod
    async def get_by_email(self, email: str) -> Optional[Customer]:
        pass

    @abstractmethod
    async def save(self, customer: Customer) -> Customer:
        pass

    @abstractmethod
    async def update_risk_score(self, customer_id: UUID, new_score: float) -> bool:
        pass

    @abstractmethod
    async def search(self, criteria: Dict[str, Any]) -> List[Customer]:
        pass


class AccountRepository(ABC):
    """Repository interface for Account entities"""

    @abstractmethod
    async def get_by_id(self, account_id: UUID) -> Optional[Account]:
        pass

    @abstractmethod
    async def get_by_customer(self, customer_id: UUID) -> List[Account]:
        pass

    @abstractmethod
    async def get_by_number(self, account_number: str) -> Optional[Account]:
        pass

    @abstractmethod
    async def save(self, account: Account) -> Account:
        pass

    @abstractmethod
    async def update_balance(self, account_id: UUID, new_balance: float) -> bool:
        pass


class TransactionRepository(ABC):
    """Repository interface for Transaction entities"""

    @abstractmethod
    async def get_by_id(self, transaction_id: UUID) -> Optional[Transaction]:
        pass

    @abstractmethod
    async def get_by_account(self, account_id: UUID, limit: int = 100) -> List[Transaction]:
        pass

    @abstractmethod
    async def get_by_customer(self, customer_id: UUID, limit: int = 100) -> List[Transaction]:
        pass

    @abstractmethod
    async def save(self, transaction: Transaction) -> Transaction:
        pass

    @abstractmethod
    async def save_batch(self, transactions: List[Transaction]) -> List[Transaction]:
        pass


class AgentStateRepository(ABC):
    """Repository interface for AgentState persistence"""

    @abstractmethod
    async def get_state(self, agent_id: UUID) -> Optional[AgentState]:
        pass

    @abstractmethod
    async def save_state(self, agent_state: AgentState) -> AgentState:
        pass

    @abstractmethod
    async def update_status(self, agent_id: UUID, status: str) -> bool:
        pass

    @abstractmethod
    async def get_by_type(self, agent_type: str) -> List[AgentState]:
        pass


class AgentMemoryRepository(ABC):
    """Repository interface for AgentMemory persistence"""

    @abstractmethod
    async def get_memory(self, memory_id: UUID) -> Optional[AgentMemory]:
        pass

    @abstractmethod
    async def get_by_conversation(self, conversation_id: UUID) -> Optional[AgentMemory]:
        pass

    @abstractmethod
    async def save_memory(self, memory: AgentMemory) -> AgentMemory:
        pass

    @abstractmethod
    async def update_memory(self, memory_id: UUID, updates: Dict[str, Any]) -> bool:
        pass

    @abstractmethod
    async def cleanup_expired(self) -> int:
        pass


class ConversationRepository(ABC):
    """Repository interface for ConversationAggregate persistence"""

    @abstractmethod
    async def get_conversation(self, conversation_id: UUID) -> Optional[ConversationAggregate]:
        pass

    @abstractmethod
    async def save_conversation(self, conversation: ConversationAggregate) -> ConversationAggregate:
        pass

    @abstractmethod
    async def update_status(self, conversation_id: UUID, status: str) -> bool:
        pass

    @abstractmethod
    async def get_active_conversations(
        self, customer_id: Optional[UUID] = None
    ) -> List[ConversationAggregate]:
        pass


class VectorStore(ABC):
    """Interface for vector similarity search"""

    @abstractmethod
    async def search(
        self, query: str, top_k: int = 5, filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    async def add_documents(self, documents: List[Dict[str, Any]]) -> List[str]:
        pass

    @abstractmethod
    async def delete_documents(self, document_ids: List[str]) -> bool:
        pass

    @abstractmethod
    async def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        pass


class MessageBroker(ABC):
    """Interface for message brokering between agents"""

    @abstractmethod
    async def publish(self, topic: str, message: Dict[str, Any]) -> bool:
        pass

    @abstractmethod
    async def subscribe(self, topic: str, callback) -> str:
        pass

    @abstractmethod
    async def unsubscribe(self, subscription_id: str) -> bool:
        pass

    @abstractmethod
    async def request_response(
        self, topic: str, message: Dict[str, Any], timeout: int = 30
    ) -> Optional[Dict[str, Any]]:
        pass


class CacheStore(ABC):
    """Interface for caching layer"""

    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        pass

    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        pass

    @abstractmethod
    async def delete(self, key: str) -> bool:
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        pass

    @abstractmethod
    async def increment(self, key: str, amount: int = 1) -> int:
        pass


class AuthenticationService(ABC):
    """Interface for authentication services"""

    @abstractmethod
    async def authenticate(self, credentials: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    async def validate_token(self, token: str) -> Optional[Dict[str, Any]]:
        pass

    @abstractmethod
    async def refresh_token(self, refresh_token: str) -> Optional[Dict[str, Any]]:
        pass


class ComplianceService(ABC):
    """Interface for compliance checking services"""

    @abstractmethod
    async def check_aml(
        self, customer_data: Dict[str, Any], transaction_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def verify_kyc(self, document_data: Dict[str, Any]) -> Dict[str, Any]:
        pass

    @abstractmethod
    async def audit_action(self, action: str, actor: str, details: Dict[str, Any]) -> bool:
        pass
