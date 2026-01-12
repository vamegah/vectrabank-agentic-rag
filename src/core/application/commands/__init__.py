"""
Command handlers for banking operations.
Following CQRS (Command Query Responsibility Segregation) pattern.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from uuid import UUID
from dataclasses import dataclass

from ...domain.entities.banking_entities import Transaction, Account


@dataclass
class Command:
    """Base command class"""

    command_id: UUID
    timestamp: str
    correlation_id: Optional[UUID] = None


@dataclass
class TransferFundsCommand(Command):
    """Command to transfer funds between accounts"""

    from_account_id: UUID = None
    to_account_id: UUID = None
    amount: float = 0.0
    currency: str = "USD"
    description: Optional[str] = None
    reference: Optional[str] = None


@dataclass
class CreateAccountCommand(Command):
    """Command to create a new account"""

    customer_id: UUID = None
    account_type: str = ""
    initial_deposit: float = 0.0
    currency: str = "USD"
    overdraft_limit: float = 0.0


@dataclass
class UpdateCustomerProfileCommand(Command):
    """Command to update customer profile"""

    customer_id: UUID = None
    updates: Dict[str, Any] = None
    updated_by: str = ""


@dataclass
class ReportFraudCommand(Command):
    """Command to report fraudulent activity"""

    transaction_id: UUID = None
    reporter_id: UUID = None
    reason: str = ""
    supporting_evidence: Optional[Dict[str, Any]] = None


class CommandHandler(ABC):
    """Base command handler interface"""

    @abstractmethod
    async def handle(self, command: Command) -> Dict[str, Any]:
        pass


class TransferFundsHandler(CommandHandler):
    """Handler for transfer funds command"""

    def __init__(self, account_repository, transaction_repository):
        self.account_repo = account_repository
        self.transaction_repo = transaction_repository

    async def handle(self, command: TransferFundsCommand) -> Dict[str, Any]:
        # Implementation would handle the transfer
        pass


class CommandBus:
    """Command bus for dispatching commands to handlers"""

    def __init__(self):
        self._handlers = {}

    def register_handler(self, command_type: type, handler: CommandHandler):
        self._handlers[command_type] = handler

    async def dispatch(self, command: Command) -> Dict[str, Any]:
        handler = self._handlers.get(type(command))
        if not handler:
            raise ValueError(f"No handler registered for {type(command).__name__}")

        return await handler.handle(command)
