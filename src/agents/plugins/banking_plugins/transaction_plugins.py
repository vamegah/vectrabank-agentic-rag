# Transaction plugins
"""
Transaction plugins for handling banking transactions.
"""
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from decimal import Decimal
import uuid
import logging

from pydantic import Field
from agents.plugins import BasePlugin, BasePluginConfig, PluginResult
from semantic_kernel.functions.kernel_function_decorator import kernel_function

logger = logging.getLogger(__name__)


class TransactionConfig(BasePluginConfig):
    """Configuration for transaction plugin."""

    max_daily_transactions: int = Field(
        default=20, description="Maximum transactions per day per account"
    )
    max_transaction_amount: float = Field(
        default=10000.00, description="Maximum single transaction amount"
    )
    require_2fa_over: float = Field(default=1000.00, description="Amount requiring 2FA")
    supported_transaction_types: List[str] = Field(
        default=["transfer", "payment", "deposit", "withdrawal", "bill_pay"],
        description="Supported transaction types",
    )


class TransactionPlugins(BasePlugin):
    """Plugin for transaction operations."""

    def __init__(self, config: Optional[TransactionConfig] = None):
        if config is None:
            config = TransactionConfig(
                name="transaction_plugins", description="Handles banking transactions and payments"
            )
        super().__init__(config)

        # Mock transaction history
        self._transactions = self._initialize_mock_transactions()
        self._transaction_history = {}

    def _initialize_mock_transactions(self) -> Dict[str, Dict[str, Any]]:
        """Initialize mock transaction data."""
        return {
            "TXN001": {
                "transaction_id": "TXN001",
                "account_number": "ACC001",
                "type": "transfer",
                "amount": Decimal("100.00"),
                "currency": "USD",
                "description": "Monthly rent payment",
                "status": "completed",
                "timestamp": datetime.now() - timedelta(days=1),
                "counterparty": {"name": "Landlord LLC", "account": "LLC001"},
            },
            "TXN002": {
                "transaction_id": "TXN002",
                "account_number": "ACC001",
                "type": "payment",
                "amount": Decimal("50.00"),
                "currency": "USD",
                "description": "Utility bill",
                "status": "completed",
                "timestamp": datetime.now() - timedelta(days=2),
                "counterparty": {"name": "Power Company", "account": "PWR001"},
            },
        }

    def _register_functions(self) -> Dict[str, Any]:
        """Register transaction functions."""
        return {
            "process_transaction": self.process_transaction,
            "get_transaction_history": self.get_transaction_history,
            "search_transactions": self.search_transactions,
            "schedule_payment": self.schedule_payment,
            "cancel_transaction": self.cancel_transaction,
            "validate_transaction": self.validate_transaction,
            "get_transaction_status": self.get_transaction_status,
        }

    @kernel_function(name="process_transaction", description="Process a new transaction")
    async def process_transaction(
        self,
        account_number: str,
        transaction_type: str,
        amount: float,
        description: str,
        currency: str = "USD",
        counterparty: Optional[Dict[str, str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Process a new transaction."""
        try:
            # Input validation
            if transaction_type not in self.config.supported_transaction_types:
                return PluginResult(
                    success=False, error=f"Unsupported transaction type: {transaction_type}"
                )

            if amount <= 0:
                return PluginResult(success=False, error="Transaction amount must be positive")

            if amount > self.config.max_transaction_amount:
                return PluginResult(
                    success=False,
                    error=f"Amount exceeds maximum limit of {self.config.max_transaction_amount}",
                )

            # Check daily transaction limit (mock implementation)
            daily_count = self._get_daily_transaction_count(account_number)
            if daily_count >= self.config.max_daily_transactions:
                return PluginResult(success=False, error="Daily transaction limit reached")

            # Create transaction record
            transaction_id = f"TXN{str(uuid.uuid4())[:8].upper()}"
            transaction = {
                "transaction_id": transaction_id,
                "account_number": account_number,
                "type": transaction_type,
                "amount": Decimal(str(amount)),
                "currency": currency,
                "description": description,
                "status": "pending",
                "timestamp": datetime.now(),
                "counterparty": counterparty or {},
                "metadata": metadata or {},
                "requires_2fa": amount > self.config.require_2fa_over,
            }

            # Store transaction
            self._transactions[transaction_id] = transaction

            # In a real system, this would initiate actual processing
            # For demo, we'll simulate processing
            await self._simulate_transaction_processing(transaction_id)

            return PluginResult(
                success=True,
                data={
                    "transaction_id": transaction_id,
                    "status": "processing",
                    "message": "Transaction submitted for processing",
                    "estimated_completion": (datetime.now() + timedelta(minutes=5)).isoformat(),
                    "requires_2fa": amount > self.config.require_2fa_over,
                },
            )

        except Exception as e:
            logger.error(f"Error processing transaction: {str(e)}")
            return PluginResult(success=False, error=f"Transaction processing failed: {str(e)}")

    @kernel_function(
        name="get_transaction_history", description="Get transaction history for an account"
    )
    async def get_transaction_history(
        self,
        account_number: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> PluginResult:
        """Get transaction history with filtering."""
        try:
            # Parse dates
            start_datetime = None
            end_datetime = None

            if start_date:
                start_datetime = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
            if end_date:
                end_datetime = datetime.fromisoformat(end_date.replace("Z", "+00:00"))

            # Filter transactions
            filtered_transactions = []

            for tx in self._transactions.values():
                if tx["account_number"] != account_number:
                    continue

                if start_datetime and tx["timestamp"] < start_datetime:
                    continue
                if end_datetime and tx["timestamp"] > end_datetime:
                    continue

                # Convert for JSON serialization
                tx_copy = tx.copy()
                tx_copy["amount"] = float(tx_copy["amount"])
                tx_copy["timestamp"] = tx_copy["timestamp"].isoformat()

                filtered_transactions.append(tx_copy)

            # Apply pagination
            total_count = len(filtered_transactions)
            paginated_transactions = filtered_transactions[offset : offset + limit]

            return PluginResult(
                success=True,
                data={
                    "account_number": account_number,
                    "transactions": paginated_transactions,
                    "pagination": {
                        "total": total_count,
                        "limit": limit,
                        "offset": offset,
                        "has_more": (offset + limit) < total_count,
                    },
                    "summary": {
                        "total_amount": sum(float(tx["amount"]) for tx in paginated_transactions),
                        "transaction_count": len(paginated_transactions),
                        "period": (
                            f"{start_date} to {end_date}" if start_date and end_date else "all"
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting transaction history: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to retrieve transaction history: {str(e)}"
            )

    @kernel_function(
        name="search_transactions", description="Search transactions with various criteria"
    )
    async def search_transactions(
        self,
        account_number: Optional[str] = None,
        transaction_type: Optional[str] = None,
        min_amount: Optional[float] = None,
        max_amount: Optional[float] = None,
        description_contains: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
    ) -> PluginResult:
        """Search transactions using multiple criteria."""
        try:
            results = []

            for tx in self._transactions.values():
                # Apply filters
                if account_number and tx["account_number"] != account_number:
                    continue
                if transaction_type and tx["type"] != transaction_type:
                    continue
                if min_amount and tx["amount"] < Decimal(str(min_amount)):
                    continue
                if max_amount and tx["amount"] > Decimal(str(max_amount)):
                    continue
                if (
                    description_contains
                    and description_contains.lower() not in tx["description"].lower()
                ):
                    continue
                if status and tx["status"] != status:
                    continue

                # Convert for JSON serialization
                tx_copy = tx.copy()
                tx_copy["amount"] = float(tx_copy["amount"])
                tx_copy["timestamp"] = tx_copy["timestamp"].isoformat()

                results.append(tx_copy)

            # Apply limit
            results = results[:limit]

            return PluginResult(
                success=True,
                data={
                    "search_criteria": {
                        "account_number": account_number,
                        "transaction_type": transaction_type,
                        "min_amount": min_amount,
                        "max_amount": max_amount,
                        "description_contains": description_contains,
                        "status": status,
                    },
                    "results": results,
                    "result_count": len(results),
                    "total_amount": sum(float(tx["amount"]) for tx in results) if results else 0,
                },
            )

        except Exception as e:
            logger.error(f"Error searching transactions: {str(e)}")
            return PluginResult(success=False, error=f"Search failed: {str(e)}")

    @kernel_function(
        name="schedule_payment", description="Schedule a future payment or recurring payment"
    )
    async def schedule_payment(
        self,
        account_number: str,
        amount: float,
        description: str,
        schedule_type: str,  # "once", "daily", "weekly", "monthly"
        schedule_date: str,
        end_date: Optional[str] = None,
        currency: str = "USD",
    ) -> PluginResult:
        """Schedule a payment for future execution."""
        try:
            # Validate schedule type
            valid_schedule_types = ["once", "daily", "weekly", "monthly"]
            if schedule_type not in valid_schedule_types:
                return PluginResult(
                    success=False,
                    error=f"Invalid schedule type. Must be one of: {valid_schedule_types}",
                )

            # Parse dates
            try:
                scheduled_datetime = datetime.fromisoformat(schedule_date.replace("Z", "+00:00"))
                end_datetime = None
                if end_date:
                    end_datetime = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
            except ValueError:
                return PluginResult(success=False, error="Invalid date format. Use ISO 8601 format")

            # Create scheduled payment
            payment_id = f"SCH{str(uuid.uuid4())[:8].upper()}"
            scheduled_payment = {
                "payment_id": payment_id,
                "account_number": account_number,
                "amount": Decimal(str(amount)),
                "description": description,
                "schedule_type": schedule_type,
                "scheduled_date": scheduled_datetime,
                "end_date": end_datetime,
                "currency": currency,
                "status": "scheduled",
                "created_at": datetime.now(),
                "next_execution": scheduled_datetime,
                "execution_count": 0,
            }

            # Store in transaction history
            self._transaction_history[payment_id] = scheduled_payment

            return PluginResult(
                success=True,
                data={
                    "payment_id": payment_id,
                    "status": "scheduled",
                    "message": f"Payment scheduled for {scheduled_datetime.isoformat()}",
                    "next_execution": scheduled_datetime.isoformat(),
                    "schedule_type": schedule_type,
                    "details": {
                        "amount": float(amount),
                        "description": description,
                        "account": account_number,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error scheduling payment: {str(e)}")
            return PluginResult(success=False, error=f"Failed to schedule payment: {str(e)}")

    @kernel_function(
        name="validate_transaction", description="Validate transaction details before processing"
    )
    async def validate_transaction(
        self,
        transaction_type: str,
        amount: float,
        from_account: str,
        to_account: Optional[str] = None,
        currency: str = "USD",
    ) -> PluginResult:
        """Validate transaction details and check for issues."""
        try:
            validation_checks = []

            # Check transaction type
            if transaction_type not in self.config.supported_transaction_types:
                validation_checks.append(
                    {
                        "check": "transaction_type",
                        "status": "failed",
                        "message": f"Unsupported transaction type: {transaction_type}",
                    }
                )
            else:
                validation_checks.append(
                    {
                        "check": "transaction_type",
                        "status": "passed",
                        "message": f"Transaction type '{transaction_type}' is supported",
                    }
                )

            # Check amount
            if amount <= 0:
                validation_checks.append(
                    {"check": "amount", "status": "failed", "message": "Amount must be positive"}
                )
            elif amount > self.config.max_transaction_amount:
                validation_checks.append(
                    {
                        "check": "amount",
                        "status": "failed",
                        "message": f"Amount exceeds maximum limit of {self.config.max_transaction_amount}",
                    }
                )
            else:
                validation_checks.append(
                    {
                        "check": "amount",
                        "status": "passed",
                        "message": "Amount is within acceptable limits",
                    }
                )

            # Check 2FA requirement
            requires_2fa = amount > self.config.require_2fa_over
            if requires_2fa:
                validation_checks.append(
                    {
                        "check": "authentication",
                        "status": "info",
                        "message": "Two-factor authentication will be required",
                    }
                )

            # Check daily limit
            daily_count = self._get_daily_transaction_count(from_account)
            if daily_count >= self.config.max_daily_transactions:
                validation_checks.append(
                    {
                        "check": "daily_limit",
                        "status": "warning",
                        "message": f"Daily transaction limit reached ({daily_count}/{self.config.max_daily_transactions})",
                    }
                )
            else:
                validation_checks.append(
                    {
                        "check": "daily_limit",
                        "status": "passed",
                        "message": f"Daily limit OK ({daily_count}/{self.config.max_daily_transactions})",
                    }
                )

            # Overall validation
            failed_checks = [check for check in validation_checks if check["status"] == "failed"]
            warning_checks = [check for check in validation_checks if check["status"] == "warning"]

            overall_status = "valid"
            if failed_checks:
                overall_status = "invalid"
            elif warning_checks:
                overall_status = "warning"

            return PluginResult(
                success=True,
                data={
                    "validation_status": overall_status,
                    "checks": validation_checks,
                    "summary": {
                        "failed_checks": len(failed_checks),
                        "warning_checks": len(warning_checks),
                        "passed_checks": len(
                            [c for c in validation_checks if c["status"] == "passed"]
                        ),
                        "requires_2fa": requires_2fa,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error validating transaction: {str(e)}")
            return PluginResult(success=False, error=f"Validation failed: {str(e)}")

    def _get_daily_transaction_count(self, account_number: str) -> int:
        """Get count of transactions today for an account (mock implementation)."""
        today = datetime.now().date()
        count = 0

        for tx in self._transactions.values():
            if tx["account_number"] == account_number and tx["timestamp"].date() == today:
                count += 1

        return count

    async def _simulate_transaction_processing(self, transaction_id: str):
        """Simulate transaction processing (for demo purposes)."""
        import asyncio

        await asyncio.sleep(0.5)  # Simulate processing delay

        if transaction_id in self._transactions:
            self._transactions[transaction_id]["status"] = "completed"
            self._transactions[transaction_id]["completed_at"] = datetime.now()

            logger.info(f"Transaction {transaction_id} processed successfully")

    @kernel_function(
        name="get_transaction_status", description="Get the status of a specific transaction"
    )
    async def get_transaction_status(self, transaction_id: str) -> PluginResult:
        """Get detailed status of a transaction."""
        try:
            if transaction_id not in self._transactions:
                return PluginResult(success=False, error=f"Transaction {transaction_id} not found")

            transaction = self._transactions[transaction_id]

            # Convert for JSON serialization
            tx_data = transaction.copy()
            tx_data["amount"] = float(tx_data["amount"])
            tx_data["timestamp"] = tx_data["timestamp"].isoformat()

            if "completed_at" in tx_data and isinstance(tx_data["completed_at"], datetime):
                tx_data["completed_at"] = tx_data["completed_at"].isoformat()

            return PluginResult(success=True, data=tx_data)

        except Exception as e:
            logger.error(f"Error getting transaction status: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to retrieve transaction status: {str(e)}"
            )

    @kernel_function(name="cancel_transaction", description="Cancel a pending transaction")
    async def cancel_transaction(self, transaction_id: str) -> PluginResult:
        """Cancel a transaction if it's still pending."""
        try:
            if transaction_id not in self._transactions:
                return PluginResult(success=False, error=f"Transaction {transaction_id} not found")

            transaction = self._transactions[transaction_id]

            # Check if transaction can be cancelled
            if transaction["status"] != "pending":
                return PluginResult(
                    success=False,
                    error=f"Cannot cancel transaction with status: {transaction['status']}",
                )

            # Update status
            transaction["status"] = "cancelled"
            transaction["cancelled_at"] = datetime.now()

            return PluginResult(
                success=True,
                data={
                    "transaction_id": transaction_id,
                    "status": "cancelled",
                    "cancelled_at": transaction["cancelled_at"].isoformat(),
                    "message": "Transaction cancelled successfully",
                },
            )

        except Exception as e:
            logger.error(f"Error cancelling transaction: {str(e)}")
            return PluginResult(success=False, error=f"Failed to cancel transaction: {str(e)}")
