# Account agent
"""
Account Agent - Specialized agent for account-related queries and operations.
"""
from collections import defaultdict
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
import json
from decimal import Decimal

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.skill_agent import SkillAgent, SkillConfig
import logging

logger = logging.getLogger(__name__)


class AccountType(Enum):
    """Bank account types."""

    CHECKING = "checking"
    SAVINGS = "savings"
    CREDIT_CARD = "credit_card"
    LOAN = "loan"
    MORTGAGE = "mortgage"
    INVESTMENT = "investment"
    BUSINESS = "business"


class AccountStatus(Enum):
    """Account status."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    CLOSED = "closed"
    FROZEN = "frozen"
    PENDING = "pending"


class Transaction(BaseModel):
    """Transaction model."""

    transaction_id: str
    account_id: str
    type: str  # debit, credit, transfer
    amount: Decimal
    description: str
    date: datetime
    status: str = "completed"
    category: Optional[str] = None
    merchant: Optional[str] = None
    reference: Optional[str] = None


class AccountInfo(BaseModel):
    """Account information model."""

    account_id: str
    customer_id: str
    account_type: AccountType
    account_number: str
    routing_number: str
    nickname: Optional[str] = None
    balance: Decimal
    available_balance: Decimal
    currency: str = "USD"
    status: AccountStatus = AccountStatus.ACTIVE
    opened_date: datetime
    last_updated: datetime = datetime.now(timezone.utc)
    features: List[str] = []
    limits: Dict[str, Any] = {}


class AccountAgent(SkillAgent):
    """
    Account agent for handling account-related operations.

    Responsibilities:
    - Account balance inquiries
    - Account statement generation
    - Transaction history
    - Account management operations
    - Account alerts and notifications
    - Cross-account transfers
    """

    def __init__(
        self,
        agent_id: str = "account_agent_001",
        name: str = "Account Specialist",
        description: str = "Handles account-related queries and operations",
        skill_config: Optional[SkillConfig] = None,
        **kwargs,
    ):
        """
        Initialize Account Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
            skill_config: Skill configuration
        """
        if skill_config is None:
            skill_config = SkillConfig(
                kernel_config={
                    "azure_openai": {
                        "deployment_name": "gpt-4",
                        "endpoint": "https://your-resource.openai.azure.com/",
                        "api_key": "your-api-key",
                    }
                },
                plugins_directory="../plugins/banking_plugins",
                default_skills=["text_plugin", "math_plugin"],
                planning_enabled=True,
                max_plan_steps=8,
            )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.ACCOUNT,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.TEXT_GENERATION,
                AgentCapability.DATA_RETRIEVAL,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            skill_config=skill_config,
            **kwargs,
        )

        # In-memory account store (would be replaced with database in production)
        self.accounts: Dict[str, AccountInfo] = {}
        self.transactions: Dict[str, List[Transaction]] = defaultdict(list)

        # Security verification levels
        self.verification_levels = {
            "balance_check": 1,
            "transaction_history": 2,
            "account_details": 3,
            "transfer_initiation": 4,
        }

        # Initialize with sample data
        self._initialize_sample_data()

    def _initialize_sample_data(self):
        """Initialize with sample account data for demonstration."""
        sample_accounts = [
            AccountInfo(
                account_id="acc_001",
                customer_id="cust_001",
                account_type=AccountType.CHECKING,
                account_number="1234567890",
                routing_number="021000021",
                nickname="Primary Checking",
                balance=Decimal("15234.56"),
                available_balance=Decimal("15000.00"),
                opened_date=datetime(2020, 1, 15),
                features=["overdraft_protection", "debit_card", "mobile_banking"],
                limits={
                    "daily_withdrawal": 1000,
                    "daily_transfer": 5000,
                    "monthly_transactions": 100,
                },
            ),
            AccountInfo(
                account_id="acc_002",
                customer_id="cust_001",
                account_type=AccountType.SAVINGS,
                account_number="0987654321",
                routing_number="021000021",
                nickname="Emergency Fund",
                balance=Decimal("50000.00"),
                available_balance=Decimal("50000.00"),
                opened_date=datetime(2020, 1, 15),
                features=["high_yield", "auto_save"],
                limits={"monthly_withdrawals": 6, "minimum_balance": 100},
            ),
        ]

        for account in sample_accounts:
            self.accounts[account.account_id] = account

        # Sample transactions
        sample_transactions = [
            Transaction(
                transaction_id="txn_001",
                account_id="acc_001",
                type="debit",
                amount=Decimal("45.67"),
                description="Grocery Store Purchase",
                date=datetime.now(timezone.utc) - timedelta(days=1),
                category="Groceries",
                merchant="Fresh Market",
            ),
            Transaction(
                transaction_id="txn_002",
                account_id="acc_001",
                type="credit",
                amount=Decimal("2500.00"),
                description="Salary Deposit",
                date=datetime.now(timezone.utc) - timedelta(days=3),
                category="Income",
                merchant="ABC Corp",
            ),
            Transaction(
                transaction_id="txn_003",
                account_id="acc_002",
                type="credit",
                amount=Decimal("500.00"),
                description="Monthly Savings Transfer",
                date=datetime.now(timezone.utc) - timedelta(days=5),
                category="Transfer",
                reference="From Checking",
            ),
        ]

        for txn in sample_transactions:
            self.transactions[txn.account_id].append(txn)

    async def verify_customer_access(
        self, customer_id: str, account_id: str, verification_level: int = 1
    ) -> Tuple[bool, str]:
        """
        Verify customer has access to account.

        Args:
            customer_id: Customer identifier
            account_id: Account identifier
            verification_level: Required verification level

        Returns:
            Tuple of (success, reason)
        """
        if account_id not in self.accounts:
            return False, "Account not found"

        account = self.accounts[account_id]

        if account.customer_id != customer_id:
            return False, "Customer does not have access to this account"

        if account.status != AccountStatus.ACTIVE:
            return False, f"Account is {account.status.value}"

        # Check verification requirements based on operation
        if verification_level > 1:
            # In production, this would check MFA, biometrics, etc.
            logger.info(
                f"Verification level {verification_level} required for account {account_id}"
            )

        return True, "Access granted"

    async def get_account_balance(
        self, customer_id: str, account_id: str, include_pending: bool = False
    ) -> Dict[str, Any]:
        """
        Get account balance information.

        Args:
            customer_id: Customer identifier
            account_id: Account identifier
            include_pending: Whether to include pending transactions

        Returns:
            Balance information
        """
        verified, reason = await self.verify_customer_access(
            customer_id, account_id, self.verification_levels["balance_check"]
        )

        if not verified:
            return {"success": False, "error": reason}

        account = self.accounts[account_id]

        # Calculate available balance
        available_balance = account.available_balance

        if include_pending:
            # Calculate pending transactions
            pending_amount = sum(
                txn.amount
                for txn in self.transactions.get(account_id, [])
                if txn.status == "pending"
            )
            available_balance -= pending_amount

        return {
            "success": True,
            "account_id": account_id,
            "account_type": account.account_type.value,
            "account_nickname": account.nickname,
            "current_balance": float(account.balance),
            "available_balance": float(available_balance),
            "currency": account.currency,
            "last_updated": account.last_updated.isoformat(),
            "pending_transactions": include_pending,
        }

    async def get_account_statement(
        self,
        customer_id: str,
        account_id: str,
        start_date: datetime,
        end_date: datetime,
        format: str = "json",  # json, pdf, csv
    ) -> Dict[str, Any]:
        """
        Get account statement for a period.

        Args:
            customer_id: Customer identifier
            account_id: Account identifier
            start_date: Start date for statement
            end_date: End date for statement
            format: Output format

        Returns:
            Statement information
        """
        verified, reason = await self.verify_customer_access(
            customer_id, account_id, self.verification_levels["transaction_history"]
        )

        if not verified:
            return {"success": False, "error": reason}

        if start_date > end_date:
            return {"success": False, "error": "Start date must be before end date"}

        # Get transactions in date range
        account_transactions = self.transactions.get(account_id, [])
        period_transactions = [
            txn for txn in account_transactions if start_date <= txn.date <= end_date
        ]

        # Sort by date (most recent first)
        period_transactions.sort(key=lambda x: x.date, reverse=True)

        # Calculate totals
        total_debits = sum(txn.amount for txn in period_transactions if txn.type == "debit")
        total_credits = sum(txn.amount for txn in period_transactions if txn.type == "credit")
        net_change = total_credits - total_debits

        account = self.accounts[account_id]

        statement = {
            "account_id": account_id,
            "customer_id": customer_id,
            "statement_period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "account_summary": {
                "account_type": account.account_type.value,
                "account_number": account.account_number[-4:],  # Last 4 digits only
                "opening_balance": 0.0,  # Would need actual opening balance
                "closing_balance": float(account.balance),
                "total_debits": float(total_debits),
                "total_credits": float(total_credits),
                "net_change": float(net_change),
            },
            "transactions": [
                {
                    "date": txn.date.isoformat(),
                    "description": txn.description,
                    "type": txn.type,
                    "amount": float(txn.amount),
                    "category": txn.category,
                    "merchant": txn.merchant,
                    "status": txn.status,
                }
                for txn in period_transactions
            ],
            "transaction_count": len(period_transactions),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        return {"success": True, "statement": statement, "format": format}

    async def initiate_transfer(
        self,
        customer_id: str,
        from_account_id: str,
        to_account_id: str,
        amount: Decimal,
        description: str = "",
        scheduled_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Initiate a transfer between accounts.

        Args:
            customer_id: Customer identifier
            from_account_id: Source account ID
            to_account_id: Destination account ID
            amount: Transfer amount
            description: Transfer description
            scheduled_date: When to schedule the transfer

        Returns:
            Transfer result
        """
        # Verify access to source account
        verified, reason = await self.verify_customer_access(
            customer_id, from_account_id, self.verification_levels["transfer_initiation"]
        )

        if not verified:
            return {"success": False, "error": f"Source account: {reason}"}

        # Check destination account
        if to_account_id not in self.accounts:
            return {"success": False, "error": "Destination account not found"}

        from_account = self.accounts[from_account_id]
        to_account = self.accounts[to_account_id]

        # Check if transfer is to same customer
        if from_account.customer_id != to_account.customer_id:
            return {
                "success": False,
                "error": "Cross-customer transfers require additional verification",
            }

        # Check balance
        if from_account.available_balance < amount:
            return {"success": False, "error": "Insufficient funds"}

        # Check transfer limits
        daily_limit = from_account.limits.get("daily_transfer", 5000)

        # Calculate today's transfers (in production, this would query database)
        today = datetime.now(timezone.utc).date()
        todays_transfers = [
            txn
            for txn in self.transactions.get(from_account_id, [])
            if txn.date.date() == today and txn.type == "transfer"
        ]

        todays_total = sum(txn.amount for txn in todays_transfers)
        if todays_total + amount > daily_limit:
            return {"success": False, "error": f"Exceeds daily transfer limit of {daily_limit}"}

        # Create transfer transaction
        transfer_id = f"transfer_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

        debit_txn = Transaction(
            transaction_id=f"{transfer_id}_debit",
            account_id=from_account_id,
            type="debit",
            amount=amount,
            description=description or f"Transfer to {to_account.nickname}",
            date=scheduled_date or datetime.now(timezone.utc),
            status="pending" if scheduled_date else "processing",
            category="Transfer",
            reference=to_account_id,
        )

        credit_txn = Transaction(
            transaction_id=f"{transfer_id}_credit",
            account_id=to_account_id,
            type="credit",
            amount=amount,
            description=description or f"Transfer from {from_account.nickname}",
            date=scheduled_date or datetime.utcnow(),
            status="pending" if scheduled_date else "processing",
            category="Transfer",
            reference=from_account_id,
        )

        # Add transactions
        self.transactions[from_account_id].append(debit_txn)
        self.transactions[to_account_id].append(credit_txn)

        # Update balances if not scheduled
        if not scheduled_date:
            from_account.balance -= amount
            from_account.available_balance -= amount
            to_account.balance += amount
            to_account.available_balance += amount

            from_account.last_updated = datetime.now(timezone.utc)
            to_account.last_updated = datetime.now(timezone.utc)

            # Update transaction status
            debit_txn.status = "completed"
            credit_txn.status = "completed"

        return {
            "success": True,
            "transfer_id": transfer_id,
            "from_account": from_account_id,
            "to_account": to_account_id,
            "amount": float(amount),
            "status": "scheduled" if scheduled_date else "completed",
            "scheduled_date": scheduled_date.isoformat() if scheduled_date else None,
            "description": description,
            "new_balance": float(from_account.balance) if not scheduled_date else None,
        }

    async def get_account_summary(self, customer_id: str) -> Dict[str, Any]:
        """
        Get summary of all customer accounts.

        Args:
            customer_id: Customer identifier

        Returns:
            Account summary
        """
        customer_accounts = [
            acc for acc in self.accounts.values() if acc.customer_id == customer_id
        ]

        if not customer_accounts:
            return {"success": False, "error": "No accounts found for customer"}

        total_balance = sum(acc.balance for acc in customer_accounts)
        total_available = sum(acc.available_balance for acc in customer_accounts)

        accounts_summary = []
        for acc in customer_accounts:
            accounts_summary.append(
                {
                    "account_id": acc.account_id,
                    "account_type": acc.account_type.value,
                    "nickname": acc.nickname,
                    "balance": float(acc.balance),
                    "available_balance": float(acc.available_balance),
                    "status": acc.status.value,
                    "account_number": f"****{acc.account_number[-4:]}",
                }
            )

        return {
            "success": True,
            "customer_id": customer_id,
            "total_balance": float(total_balance),
            "total_available": float(total_available),
            "account_count": len(customer_accounts),
            "accounts": accounts_summary,
            "generated_at": datetime.utcnow().isoformat(),
        }

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process account-related queries.

        Args:
            message: AgentMessage with account query

        Returns:
            AgentResponse with account information
        """
        start_time = datetime.now(timezone.utc)

        try:
            content = message.content
            if not isinstance(content, dict):
                return AgentResponse(
                    success=False,
                    error="Message content must be a dictionary",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                )

            action = content.get("action", "")
            customer_id = content.get("customer_id")

            if not customer_id:
                return AgentResponse(
                    success=False,
                    error="Customer ID is required",
                    agent_id=self.agent_id,
                    execution_time=(datetime.utcnow() - start_time).total_seconds(),
                )

            result = None

            if action == "get_balance":
                account_id = content.get("account_id")
                include_pending = content.get("include_pending", False)

                if not account_id:
                    return AgentResponse(
                        success=False,
                        error="Account ID is required for balance check",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.get_account_balance(customer_id, account_id, include_pending)

            elif action == "get_statement":
                account_id = content.get("account_id")
                start_date_str = content.get("start_date")
                end_date_str = content.get("end_date")
                format = content.get("format", "json")

                if not all([account_id, start_date_str, end_date_str]):
                    return AgentResponse(
                        success=False,
                        error="Account ID, start_date, and end_date are required for statement",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                try:
                    start_date = datetime.fromisoformat(start_date_str.replace("Z", "+00:00"))
                    end_date = datetime.fromisoformat(end_date_str.replace("Z", "+00:00"))
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error="Invalid date format. Use ISO format (e.g., 2024-01-15T00:00:00Z)",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.get_account_statement(
                    customer_id, account_id, start_date, end_date, format
                )

            elif action == "initiate_transfer":
                from_account_id = content.get("from_account_id")
                to_account_id = content.get("to_account_id")
                amount_str = content.get("amount")
                description = content.get("description", "")
                scheduled_date_str = content.get("scheduled_date")

                if not all([from_account_id, to_account_id, amount_str]):
                    return AgentResponse(
                        success=False,
                        error="from_account_id, to_account_id, and amount are required for transfer",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                try:
                    amount = Decimal(str(amount_str))
                    if amount <= 0:
                        return AgentResponse(
                            success=False,
                            error="Amount must be greater than zero",
                            agent_id=self.agent_id,
                            execution_time=(datetime.utcnow() - start_time).total_seconds(),
                        )
                except:
                    return AgentResponse(
                        success=False,
                        error="Invalid amount format",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                scheduled_date = None
                if scheduled_date_str:
                    try:
                        scheduled_date = datetime.fromisoformat(
                            scheduled_date_str.replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid scheduled_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.utcnow() - start_time).total_seconds(),
                        )

                result = await self.initiate_transfer(
                    customer_id, from_account_id, to_account_id, amount, description, scheduled_date
                )

            elif action == "get_summary":
                result = await self.get_account_summary(customer_id)

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: get_balance, get_statement, initiate_transfer, get_summary",
                    agent_id=self.agent_id,
                    execution_time=(datetime.utcnow() - start_time).total_seconds(),
                )

            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            if result.get("success", False):
                return AgentResponse(
                    success=True,
                    data=result,
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=[],
                )
            else:
                return AgentResponse(
                    success=False,
                    error=result.get("error", "Unknown error"),
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=["retry", "contact_support"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_account_stats(self) -> Dict[str, Any]:
        """Get account agent statistics."""
        total_accounts = len(self.accounts)
        active_accounts = sum(
            1 for acc in self.accounts.values() if acc.status == AccountStatus.ACTIVE
        )

        total_balance = sum(acc.balance for acc in self.accounts.values())
        total_transactions = sum(len(txns) for txns in self.transactions.values())

        # Group by account type
        account_types = {}
        for acc in self.accounts.values():
            acc_type = acc.account_type.value
            if acc_type not in account_types:
                account_types[acc_type] = 0
            account_types[acc_type] += 1

        return {
            "total_accounts": total_accounts,
            "active_accounts": active_accounts,
            "total_balance": float(total_balance),
            "total_transactions": total_transactions,
            "account_types": account_types,
            "customers_served": len(set(acc.customer_id for acc in self.accounts.values())),
        }
