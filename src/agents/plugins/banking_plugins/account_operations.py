# Account operations plugin
"""
Account operations plugin for banking functions.
Handles account inquiries, balance checks, and account management.
"""
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from decimal import Decimal
import logging
from pydantic import Field
from semantic_kernel.functions.kernel_function_decorator import kernel_function
from semantic_kernel.functions.kernel_arguments import KernelArguments

from agents.plugins import BasePluginConfig, BasePlugin, PluginResult

logger = logging.getLogger(__name__)


class AccountConfig(BasePluginConfig):
    """Configuration for account operations plugin."""

    max_accounts_per_customer: int = Field(default=5, description="Maximum accounts per customer")
    min_balance_check_interval: int = Field(
        default=300, description="Minimum seconds between balance checks"
    )
    supported_account_types: List[str] = Field(
        default=["checking", "savings", "business", "joint"], description="Supported account types"
    )


class AccountOperationsPlugin(BasePlugin):
    """Plugin for account-related banking operations."""

    def __init__(self, config: Optional[AccountConfig] = None):
        if config is None:
            config = AccountConfig(
                name="account_operations", description="Handles banking account operations"
            )
        super().__init__(config)

        # Mock data store (in production, this would connect to a database)
        self._accounts = self._initialize_mock_accounts()

    def _initialize_mock_accounts(self) -> Dict[str, Dict[str, Any]]:
        """Initialize mock account data for demonstration."""
        return {
            "ACC001": {
                "account_number": "ACC001",
                "customer_id": "CUST001",
                "type": "checking",
                "balance": Decimal("1500.50"),
                "currency": "USD",
                "status": "active",
                "opened_date": datetime(2023, 1, 15),
                "last_transaction": datetime.now() - timedelta(days=2),
            },
            "ACC002": {
                "account_number": "ACC002",
                "customer_id": "CUST001",
                "type": "savings",
                "balance": Decimal("5000.00"),
                "currency": "USD",
                "status": "active",
                "opened_date": datetime(2022, 5, 20),
                "interest_rate": Decimal("2.5"),
            },
        }

    def _register_functions(self) -> Dict[str, Any]:
        """Register account operation functions."""
        return {
            "get_account_balance": self.get_account_balance,
            "get_account_details": self.get_account_details,
            "list_customer_accounts": self.list_customer_accounts,
            "check_account_status": self.check_account_status,
            "calculate_interest": self.calculate_interest,
            "transfer_funds": self.transfer_funds,
        }

    @kernel_function(
        name="get_account_balance", description="Get the current balance for a specific account"
    )
    async def get_account_balance(
        self, account_number: str, include_pending: bool = False
    ) -> PluginResult:
        """Get account balance with optional pending transactions."""
        try:
            if account_number not in self._accounts:
                return PluginResult(success=False, error=f"Account {account_number} not found")

            account = self._accounts[account_number]
            balance = account["balance"]

            # In a real implementation, we would fetch pending transactions
            if include_pending:
                # Mock pending transactions
                pending_amount = Decimal("0.0")
                balance_with_pending = balance + pending_amount

                return PluginResult(
                    success=True,
                    data={
                        "account_number": account_number,
                        "current_balance": float(balance),
                        "pending_balance": float(balance_with_pending),
                        "currency": account["currency"],
                        "last_updated": datetime.now().isoformat(),
                    },
                )

            return PluginResult(
                success=True,
                data={
                    "account_number": account_number,
                    "balance": float(balance),
                    "currency": account["currency"],
                    "as_of": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error getting account balance: {str(e)}")
            return PluginResult(success=False, error=f"Failed to retrieve balance: {str(e)}")

    @kernel_function(
        name="get_account_details", description="Get comprehensive details for an account"
    )
    async def get_account_details(
        self, account_number: str, include_transactions: bool = False, transaction_limit: int = 10
    ) -> PluginResult:
        """Get detailed account information."""
        try:
            if account_number not in self._accounts:
                return PluginResult(success=False, error=f"Account {account_number} not found")

            account = self._accounts[account_number].copy()

            # Convert Decimal to float for JSON serialization
            for key, value in account.items():
                if isinstance(value, Decimal):
                    account[key] = float(value)
                elif isinstance(value, datetime):
                    account[key] = value.isoformat()

            if include_transactions:
                # Mock recent transactions
                account["recent_transactions"] = self._get_mock_transactions(
                    account_number, transaction_limit
                )

            return PluginResult(success=True, data=account)

        except Exception as e:
            logger.error(f"Error getting account details: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to retrieve account details: {str(e)}"
            )

    @kernel_function(name="list_customer_accounts", description="List all accounts for a customer")
    async def list_customer_accounts(
        self, customer_id: str, account_type: Optional[str] = None, active_only: bool = True
    ) -> PluginResult:
        """List accounts for a specific customer."""
        try:
            customer_accounts = []

            for account in self._accounts.values():
                if account["customer_id"] == customer_id:
                    if account_type and account["type"] != account_type:
                        continue
                    if active_only and account["status"] != "active":
                        continue

                    # Prepare account summary
                    account_summary = {
                        "account_number": account["account_number"],
                        "type": account["type"],
                        "balance": float(account["balance"]),
                        "currency": account["currency"],
                        "status": account["status"],
                        "opened_date": account["opened_date"].isoformat(),
                    }
                    customer_accounts.append(account_summary)

            return PluginResult(
                success=True,
                data={
                    "customer_id": customer_id,
                    "accounts": customer_accounts,
                    "total_balance": sum(acc["balance"] for acc in customer_accounts),
                    "account_count": len(customer_accounts),
                },
            )

        except Exception as e:
            logger.error(f"Error listing customer accounts: {str(e)}")
            return PluginResult(success=False, error=f"Failed to list accounts: {str(e)}")

    @kernel_function(name="transfer_funds", description="Transfer funds between accounts")
    async def transfer_funds(
        self,
        from_account: str,
        to_account: str,
        amount: float,
        currency: str = "USD",
        description: str = "Fund transfer",
        reference_id: Optional[str] = None,
    ) -> PluginResult:
        """Transfer funds between two accounts."""
        try:
            # Validation
            if from_account not in self._accounts:
                return PluginResult(success=False, error=f"Source account {from_account} not found")

            if to_account not in self._accounts:
                return PluginResult(
                    success=False, error=f"Destination account {to_account} not found"
                )

            if amount <= 0:
                return PluginResult(success=False, error="Transfer amount must be positive")

            source_account = self._accounts[from_account]
            dest_account = self._accounts[to_account]

            # Check sufficient funds
            if source_account["balance"] < Decimal(str(amount)):
                return PluginResult(success=False, error="Insufficient funds in source account")

            # Check currency match
            if source_account["currency"] != currency:
                return PluginResult(
                    success=False,
                    error=f"Currency mismatch. Source account is in {source_account['currency']}",
                )

            # Perform transfer (in memory for demo)
            transfer_amount = Decimal(str(amount))
            source_account["balance"] -= transfer_amount
            dest_account["balance"] += transfer_amount

            # Create transaction record
            transaction = {
                "transaction_id": reference_id or f"TRX{datetime.now().timestamp()}",
                "from_account": from_account,
                "to_account": to_account,
                "amount": float(transfer_amount),
                "currency": currency,
                "description": description,
                "status": "completed",
                "timestamp": datetime.now().isoformat(),
                "new_source_balance": float(source_account["balance"]),
                "new_dest_balance": float(dest_account["balance"]),
            }

            return PluginResult(
                success=True,
                data=transaction,
                metadata={
                    "message": "Transfer completed successfully",
                    "source_balance": float(source_account["balance"]),
                    "destination_balance": float(dest_account["balance"]),
                },
            )

        except Exception as e:
            logger.error(f"Error transferring funds: {str(e)}")
            return PluginResult(success=False, error=f"Transfer failed: {str(e)}")

    def _get_mock_transactions(self, account_number: str, limit: int = 10) -> List[Dict]:
        """Generate mock transaction history."""
        transactions = []
        base_date = datetime.now()

        for i in range(limit):
            transaction_date = base_date - timedelta(days=i * 2)
            transaction = {
                "id": f"TXN{1000 + i}",
                "date": transaction_date.isoformat(),
                "description": f"Transaction {i+1}",
                "amount": float(Decimal(f"{100 * (i+1):.2f}")),
                "type": "debit" if i % 2 == 0 else "credit",
                "status": "completed",
                "balance_after": float(Decimal(f"{5000 - (i * 100):.2f}")),
            }
            transactions.append(transaction)

        return transactions

    @kernel_function(
        name="check_account_status", description="Check the status and health of an account"
    )
    async def check_account_status(self, account_number: str) -> PluginResult:
        """Check account status including any issues."""
        try:
            if account_number not in self._accounts:
                return PluginResult(success=False, error=f"Account {account_number} not found")

            account = self._accounts[account_number]
            status_checks = []

            # Check balance
            if account["balance"] < Decimal("0"):
                status_checks.append(
                    {"check": "balance", "status": "critical", "message": "Account is overdrawn"}
                )
            elif account["balance"] < Decimal("100"):
                status_checks.append(
                    {"check": "balance", "status": "warning", "message": "Low balance"}
                )
            else:
                status_checks.append(
                    {"check": "balance", "status": "healthy", "message": "Balance is sufficient"}
                )

            # Check activity
            last_activity = account.get("last_transaction")
            if last_activity:
                days_inactive = (datetime.now() - last_activity).days
                if days_inactive > 90:
                    status_checks.append(
                        {
                            "check": "activity",
                            "status": "warning",
                            "message": "Account inactive for 90+ days",
                        }
                    )
                else:
                    status_checks.append(
                        {
                            "check": "activity",
                            "status": "healthy",
                            "message": f"Active within {days_inactive} days",
                        }
                    )

            # Overall status
            critical_issues = any(check["status"] == "critical" for check in status_checks)
            warning_issues = any(check["status"] == "warning" for check in status_checks)

            overall_status = "healthy"
            if critical_issues:
                overall_status = "critical"
            elif warning_issues:
                overall_status = "warning"

            return PluginResult(
                success=True,
                data={
                    "account_number": account_number,
                    "overall_status": overall_status,
                    "status_checks": status_checks,
                    "last_checked": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error checking account status: {str(e)}")
            return PluginResult(success=False, error=f"Failed to check account status: {str(e)}")

    @kernel_function(
        name="calculate_interest", description="Calculate interest for savings accounts"
    )
    async def calculate_interest(self, account_number: str, period_days: int = 30) -> PluginResult:
        """Calculate interest for a savings account."""
        try:
            if account_number not in self._accounts:
                return PluginResult(success=False, error=f"Account {account_number} not found")

            account = self._accounts[account_number]

            if account["type"] != "savings":
                return PluginResult(
                    success=False, error="Interest calculation only available for savings accounts"
                )

            interest_rate = account.get("interest_rate", Decimal("1.5"))  # Default 1.5%
            balance = account["balance"]

            # Simple interest calculation
            daily_rate = interest_rate / Decimal("36500")  # Convert percentage to daily decimal
            interest = balance * daily_rate * Decimal(str(period_days))

            return PluginResult(
                success=True,
                data={
                    "account_number": account_number,
                    "balance": float(balance),
                    "interest_rate": float(interest_rate),
                    "period_days": period_days,
                    "interest_earned": float(interest),
                    "projected_balance": float(balance + interest),
                    "calculation_date": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error calculating interest: {str(e)}")
            return PluginResult(success=False, error=f"Failed to calculate interest: {str(e)}")
