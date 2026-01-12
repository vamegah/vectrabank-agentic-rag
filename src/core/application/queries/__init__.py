"""
Query handlers for banking data retrieval.
Following CQRS (Command Query Responsibility Segregation) pattern.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from uuid import UUID
from dataclasses import dataclass

from ...domain.entities.banking_entities import Customer, Account, Transaction


@dataclass
class Query:
    """Base query class"""

    query_id: UUID
    timestamp: str


@dataclass
class GetCustomerAccountsQuery(Query):
    """Query to get customer accounts"""

    customer_id: UUID
    include_closed: bool = False


@dataclass
class GetAccountBalanceQuery(Query):
    """Query to get account balance"""

    account_id: UUID


@dataclass
class SearchTransactionsQuery(Query):
    """Query to search transactions"""

    customer_id: Optional[UUID] = None
    account_id: Optional[UUID] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    min_amount: Optional[float] = None
    max_amount: Optional[float] = None
    transaction_type: Optional[str] = None
    limit: int = 100
    offset: int = 0


class QueryHandler(ABC):
    """Base query handler interface"""

    @abstractmethod
    async def handle(self, query: Query) -> Any:
        pass


class GetCustomerAccountsHandler(QueryHandler):
    """Handler for getting customer accounts"""

    def __init__(self, account_repository):
        self.account_repo = account_repository

    async def handle(self, query: GetCustomerAccountsQuery) -> List[Account]:
        accounts = await self.account_repo.get_by_customer(query.customer_id)

        if not query.include_closed:
            accounts = [acc for acc in accounts if acc.is_active]

        return accounts


class QueryBus:
    """Query bus for dispatching queries to handlers"""

    def __init__(self):
        self._handlers = {}

    def register_handler(self, query_type: type, handler: QueryHandler):
        self._handlers[query_type] = handler

    async def dispatch(self, query: Query) -> Any:
        handler = self._handlers.get(type(query))
        if not handler:
            raise ValueError(f"No handler registered for {type(query).__name__}")

        return await handler.handle(query)
