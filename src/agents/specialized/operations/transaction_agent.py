# Transaction agent
"""
Transaction Agent - Handles all types of banking transactions.
"""
import asyncio
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
from decimal import Decimal
import hashlib
import uuid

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


class TransactionStatus(Enum):
    """Transaction status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REVERSED = "reversed"
    HOLD = "hold"


class TransactionType(Enum):
    """Transaction types."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"
    PAYMENT = "payment"
    BILL_PAY = "bill_pay"
    WIRE_TRANSFER = "wire_transfer"
    ACH_TRANSFER = "ach_transfer"
    CHECK = "check"
    CARD_PAYMENT = "card_payment"
    FEE = "fee"


class PaymentChannel(Enum):
    """Payment channels."""

    ONLINE_BANKING = "online_banking"
    MOBILE_APP = "mobile_app"
    ATM = "atm"
    BRANCH = "branch"
    PHONE = "phone"
    CHECK = "check"
    CARD = "card"
    DIRECT_DEBIT = "direct_debit"
    STANDING_ORDER = "standing_order"


class Transaction(BaseModel):
    """Transaction model."""

    transaction_id: str
    account_id: str
    customer_id: str
    transaction_type: TransactionType
    amount: Decimal
    currency: str = "USD"
    description: str
    status: TransactionStatus = TransactionStatus.PENDING
    payment_channel: PaymentChannel = PaymentChannel.ONLINE_BANKING
    timestamp: datetime = datetime.now(timezone.utc)
    effective_date: Optional[datetime] = None
    beneficiary_account: Optional[str] = None
    beneficiary_name: Optional[str] = None
    beneficiary_bank: Optional[str] = None
    beneficiary_routing: Optional[str] = None
    reference: Optional[str] = None
    merchant_id: Optional[str] = None
    merchant_category: Optional[str] = None
    fees: Dict[str, Decimal] = {}
    metadata: Dict[str, Any] = {}
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)


class TransactionRule(BaseModel):
    """Transaction processing rule."""

    rule_id: str
    name: str
    condition: Dict[str, Any]
    action: str
    priority: int = 1
    enabled: bool = True


class TransactionAgent(SkillAgent):
    """
    Transaction Agent for handling all banking transactions.

    Responsibilities:
    - Transaction processing and settlement
    - Payment processing (ACH, wire, checks)
    - Transaction validation and authorization
    - Fee calculation
    - Transaction reversal and dispute handling
    - Payment scheduling and recurring transactions
    """

    def __init__(
        self,
        agent_id: str = "transaction_agent_001",
        name: str = "Transaction Processor",
        description: str = "Handles all banking transactions including transfers, payments, and settlements",
        skill_config: Optional[SkillConfig] = None,
        **kwargs,
    ):
        """
        Initialize Transaction Agent.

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
                max_plan_steps=10,
            )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.TRANSACTION,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            skill_config=skill_config,
            **kwargs,
        )

        # Transaction storage
        self.transactions: Dict[str, Transaction] = {}
        self.transaction_rules: Dict[str, TransactionRule] = {}

        # Limits and thresholds
        self.transaction_limits = self._initialize_limits()

        # Processing queues
        self.pending_transactions: List[str] = []
        # transaction_id -> error
        self.failed_transactions: Dict[str, str] = {}

        # Fee structure
        self.fee_structure = self._initialize_fee_structure()

        # Initialize with sample data and rules
        self._initialize_transaction_rules()
        self._initialize_sample_data()

    def _initialize_limits(self) -> Dict[str, Any]:
        """Initialize transaction limits."""
        return {
            "daily_transfer_limit": 10000.00,
            "daily_withdrawal_limit": 2000.00,
            "per_transaction_limit": 5000.00,
            "international_transfer_limit": 10000.00,
            "ach_daily_limit": 25000.00,
            "wire_daily_limit": 50000.00,
        }

    def _initialize_fee_structure(self) -> Dict[str, Dict[str, Any]]:
        """Initialize transaction fee structure."""
        return {
            "wire_transfer": {
                "domestic": {"fixed": 25.00, "percentage": 0.0},
                "international": {"fixed": 45.00, "percentage": 0.001},  # 0.1%
                "urgent": {"fixed": 75.00, "percentage": 0.0},
            },
            "ach_transfer": {
                "standard": {"fixed": 0.00, "percentage": 0.0},
                "same_day": {"fixed": 25.00, "percentage": 0.0},
            },
            "bill_pay": {
                "electronic": {"fixed": 0.00, "percentage": 0.0},
                "check": {"fixed": 1.50, "percentage": 0.0},
            },
            "card_payment": {
                "domestic": {"fixed": 0.00, "percentage": 0.0},
                "international": {"fixed": 3.00, "percentage": 0.03},  # 3%
            },
            "overdraft": {"fee": 35.00, "max_per_day": 3},
        }

    def _initialize_transaction_rules(self):
        """Initialize transaction processing rules."""
        rules = [
            TransactionRule(
                rule_id="RULE001",
                name="High Value Transfer Check",
                condition={
                    "transaction_type": "transfer",
                    "amount": {">": 10000},
                    "payment_channel": "online_banking",
                },
                action="REQUIRE_MANUAL_APPROVAL",
                priority=1,
            ),
            TransactionRule(
                rule_id="RULE002",
                name="International Transfer Fee",
                condition={
                    "transaction_type": "wire_transfer",
                    "beneficiary_bank": {"not_in": ["US", "CA", "UK", "AU"]},
                },
                action="APPLY_INTERNATIONAL_FEE",
                priority=2,
            ),
            TransactionRule(
                rule_id="RULE003",
                name="Weekend Processing Delay",
                condition={
                    "timestamp": {"day_of_week": ["Saturday", "Sunday"]},
                    "transaction_type": "ach_transfer",
                },
                action="DELAY_UNTIL_MONDAY",
                priority=3,
            ),
            TransactionRule(
                rule_id="RULE004",
                name="Suspicious Pattern Detection",
                condition={
                    "transaction_count": {">=": 5},
                    "time_window_minutes": {"<": 10},
                    "total_amount": {">": 1000},
                },
                action="FLAG_FOR_REVIEW",
                priority=1,
            ),
            TransactionRule(
                rule_id="RULE005",
                name="Recurring Payment Setup",
                condition={"description": {"contains": "recurring"}, "transaction_type": "payment"},
                action="CREATE_RECURRING_SCHEDULE",
                priority=2,
            ),
        ]

        for rule in rules:
            self.transaction_rules[rule.rule_id] = rule

    def _initialize_sample_data(self):
        """Initialize sample transaction data."""
        sample_transactions = [
            Transaction(
                transaction_id="TXN001",
                account_id="acc_001",
                customer_id="cust_001",
                transaction_type=TransactionType.TRANSFER,
                amount=Decimal("500.00"),
                description="Transfer to savings account",
                status=TransactionStatus.COMPLETED,
                payment_channel=PaymentChannel.ONLINE_BANKING,
                beneficiary_account="acc_002",
                timestamp=datetime.now(timezone.utc) - timedelta(days=1),
            ),
            Transaction(
                transaction_id="TXN002",
                account_id="acc_001",
                customer_id="cust_001",
                transaction_type=TransactionType.BILL_PAY,
                amount=Decimal("150.75"),
                description="Electricity bill payment",
                status=TransactionStatus.COMPLETED,
                payment_channel=PaymentChannel.MOBILE_APP,
                beneficiary_name="Power Utility Co",
                timestamp=datetime.now(timezone.utc) - timedelta(hours=3),
            ),
        ]

        for txn in sample_transactions:
            self.transactions[txn.transaction_id] = txn

    async def create_transaction(
        self,
        account_id: str,
        customer_id: str,
        transaction_type: TransactionType,
        amount: Decimal,
        description: str,
        payment_channel: PaymentChannel = PaymentChannel.ONLINE_BANKING,
        beneficiary_account: Optional[str] = None,
        beneficiary_name: Optional[str] = None,
        beneficiary_bank: Optional[str] = None,
        beneficiary_routing: Optional[str] = None,
        reference: Optional[str] = None,
        merchant_id: Optional[str] = None,
        merchant_category: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new transaction.

        Args:
            account_id: Source account ID
            customer_id: Customer ID
            transaction_type: Type of transaction
            amount: Transaction amount
            description: Transaction description
            payment_channel: Payment channel
            beneficiary_account: Beneficiary account number
            beneficiary_name: Beneficiary name
            beneficiary_bank: Beneficiary bank
            beneficiary_routing: Beneficiary routing number
            reference: Reference number
            merchant_id: Merchant ID
            merchant_category: Merchant category
            metadata: Additional metadata

        Returns:
            Transaction creation result
        """
        # Generate transaction ID
        transaction_id = f"TXN{datetime.now(timezone.utc).strftime('%Y%m%d')}_{hashlib.md5(f'{account_id}{customer_id}{amount}'.encode()).hexdigest()[:8]}"

        # Validate transaction
        validation_result = await self._validate_transaction(
            account_id, customer_id, transaction_type, amount, payment_channel
        )

        if not validation_result["valid"]:
            return {
                "success": False,
                "error": f"Transaction validation failed: {validation_result['errors']}",
                "transaction_id": transaction_id,
                "status": TransactionStatus.FAILED.value,
            }

        # Calculate fees
        fees = await self._calculate_fees(
            transaction_type, amount, beneficiary_bank, payment_channel
        )

        # Check transaction rules
        rule_actions = await self._evaluate_transaction_rules(
            transaction_type, amount, payment_channel, beneficiary_bank
        )

        # Determine status based on rules
        status = TransactionStatus.PENDING
        if "REQUIRE_MANUAL_APPROVAL" in rule_actions:
            status = TransactionStatus.HOLD
        elif "FLAG_FOR_REVIEW" in rule_actions:
            status = TransactionStatus.HOLD

        # Create transaction
        transaction = Transaction(
            transaction_id=transaction_id,
            account_id=account_id,
            customer_id=customer_id,
            transaction_type=transaction_type,
            amount=amount,
            description=description,
            status=status,
            payment_channel=payment_channel,
            beneficiary_account=beneficiary_account,
            beneficiary_name=beneficiary_name,
            beneficiary_bank=beneficiary_bank,
            beneficiary_routing=beneficiary_routing,
            reference=reference,
            merchant_id=merchant_id,
            merchant_category=merchant_category,
            fees=fees,
            metadata=metadata or {},
            effective_date=self._calculate_effective_date(transaction_type, payment_channel),
        )

        # Store transaction
        self.transactions[transaction_id] = transaction

        # Add to processing queue if not on hold
        if status != TransactionStatus.HOLD:
            self.pending_transactions.append(transaction_id)

        logger.info(f"Created transaction {transaction_id} for account {account_id}")

        return {
            "success": True,
            "transaction_id": transaction_id,
            "status": status.value,
            "fees": {k: float(v) for k, v in fees.items()},
            "total_amount": float(amount + sum(fees.values())),
            "estimated_completion": (
                transaction.effective_date.isoformat() if transaction.effective_date else None
            ),
            "rule_actions": rule_actions,
            "reference": reference,
        }

    async def _validate_transaction(
        self,
        account_id: str,
        customer_id: str,
        transaction_type: TransactionType,
        amount: Decimal,
        payment_channel: PaymentChannel,
    ) -> Dict[str, Any]:
        """Validate transaction before processing."""
        errors = []

        # Check amount
        if amount <= 0:
            errors.append("Amount must be greater than zero")

        # Check transaction limits
        limit_check = await self._check_transaction_limits(
            account_id, transaction_type, amount, payment_channel
        )
        if not limit_check["within_limits"]:
            errors.append(f"Exceeds transaction limits: {limit_check['reason']}")

        # Check for suspicious patterns
        pattern_check = await self._check_suspicious_patterns(account_id, transaction_type, amount)
        if pattern_check["suspicious"]:
            errors.append(f"Suspicious pattern detected: {pattern_check['reason']}")

        # Validate based on transaction type
        if transaction_type == TransactionType.WIRE_TRANSFER:
            if not all([account_id, amount > 0]):
                errors.append("Wire transfers require valid account and amount")

        elif transaction_type == TransactionType.TRANSFER:
            if amount > self.transaction_limits["per_transaction_limit"]:
                errors.append(
                    f"Transfer amount exceeds per transaction limit of {self.transaction_limits['per_transaction_limit']}"
                )

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "limit_check": limit_check,
            "pattern_check": pattern_check,
        }

    async def _check_transaction_limits(
        self,
        account_id: str,
        transaction_type: TransactionType,
        amount: Decimal,
        payment_channel: PaymentChannel,
    ) -> Dict[str, Any]:
        """Check transaction against limits."""
        # Calculate today's transactions for this account
        today = datetime.now(timezone.utc).date()
        today_transactions = [
            t
            for t in self.transactions.values()
            if t.account_id == account_id and t.timestamp.date() == today
        ]

        # Calculate totals by type
        transfer_total = sum(
            t.amount for t in today_transactions if t.transaction_type == TransactionType.TRANSFER
        )
        withdrawal_total = sum(
            t.amount for t in today_transactions if t.transaction_type == TransactionType.WITHDRAWAL
        )
        ach_total = sum(
            t.amount
            for t in today_transactions
            if t.transaction_type == TransactionType.ACH_TRANSFER
        )
        wire_total = sum(
            t.amount
            for t in today_transactions
            if t.transaction_type == TransactionType.WIRE_TRANSFER
        )

        # Check individual limits
        if transaction_type == TransactionType.TRANSFER:
            if transfer_total + amount > self.transaction_limits["daily_transfer_limit"]:
                return {
                    "within_limits": False,
                    "reason": f"Daily transfer limit exceeded: {transfer_total} + {amount} > {self.transaction_limits['daily_transfer_limit']}",
                }

        elif transaction_type == TransactionType.WITHDRAWAL:
            if withdrawal_total + amount > self.transaction_limits["daily_withdrawal_limit"]:
                return {
                    "within_limits": False,
                    "reason": f"Daily withdrawal limit exceeded: {withdrawal_total} + {amount} > {self.transaction_limits['daily_withdrawal_limit']}",
                }

        elif transaction_type == TransactionType.ACH_TRANSFER:
            if ach_total + amount > self.transaction_limits["ach_daily_limit"]:
                return {
                    "within_limits": False,
                    "reason": f"Daily ACH limit exceeded: {ach_total} + {amount} > {self.transaction_limits['ach_daily_limit']}",
                }

        elif transaction_type == TransactionType.WIRE_TRANSFER:
            if wire_total + amount > self.transaction_limits["wire_daily_limit"]:
                return {
                    "within_limits": False,
                    "reason": f"Daily wire transfer limit exceeded: {wire_total} + {amount} > {self.transaction_limits['wire_daily_limit']}",
                }

        # Check per transaction limit
        if amount > self.transaction_limits["per_transaction_limit"]:
            return {
                "within_limits": False,
                "reason": f"Per transaction limit exceeded: {amount} > {self.transaction_limits['per_transaction_limit']}",
            }

        return {
            "within_limits": True,
            "reason": "All limits satisfied",
            "totals": {
                "transfer_today": float(transfer_total),
                "withdrawal_today": float(withdrawal_total),
                "ach_today": float(ach_total),
                "wire_today": float(wire_total),
            },
        }

    async def _check_suspicious_patterns(
        self, account_id: str, transaction_type: TransactionType, amount: Decimal
    ) -> Dict[str, Any]:
        """Check for suspicious transaction patterns."""
        # Look at recent transactions
        recent_threshold = datetime.now(timezone.utc) - timedelta(hours=1)
        recent_transactions = [
            t
            for t in self.transactions.values()
            if t.account_id == account_id and t.timestamp > recent_threshold
        ]

        # Check for rapid transactions
        if len(recent_transactions) >= 5:
            total_amount = sum(t.amount for t in recent_transactions)
            if total_amount + amount > 10000:
                return {
                    "suspicious": True,
                    "reason": "Multiple high-value transactions in short period",
                    "transaction_count": len(recent_transactions),
                    "total_amount": float(total_amount),
                }

        # Check for round amount transfers (potential structuring)
        if amount % 1000 == 0 and amount >= 3000:
            return {
                "suspicious": True,
                "reason": "Round amount transfer potentially for structuring",
                "amount": float(amount),
            }

        return {"suspicious": False, "reason": "No suspicious patterns detected"}

    async def _calculate_fees(
        self,
        transaction_type: TransactionType,
        amount: Decimal,
        beneficiary_bank: Optional[str],
        payment_channel: PaymentChannel,
    ) -> Dict[str, Decimal]:
        """Calculate transaction fees."""
        fees = {}

        if transaction_type == TransactionType.WIRE_TRANSFER:
            if beneficiary_bank and beneficiary_bank not in ["US", "CA", "UK", "AU"]:
                # International wire
                fee_structure = self.fee_structure["wire_transfer"]["international"]
                fees["wire_fee"] = Decimal(str(fee_structure["fixed"])) + (
                    amount * Decimal(str(fee_structure["percentage"]))
                )
            else:
                # Domestic wire
                fee_structure = self.fee_structure["wire_transfer"]["domestic"]
                fees["wire_fee"] = Decimal(str(fee_structure["fixed"]))

        elif transaction_type == TransactionType.ACH_TRANSFER:
            if payment_channel == PaymentChannel.ONLINE_BANKING:
                # Standard ACH
                fee_structure = self.fee_structure["ach_transfer"]["standard"]
                fees["ach_fee"] = Decimal(str(fee_structure["fixed"]))

        elif transaction_type == TransactionType.BILL_PAY:
            if payment_channel == PaymentChannel.CHECK:
                fee_structure = self.fee_structure["bill_pay"]["check"]
                fees["bill_pay_fee"] = Decimal(str(fee_structure["fixed"]))

        elif transaction_type == TransactionType.CARD_PAYMENT:
            if beneficiary_bank and beneficiary_bank not in ["US"]:
                fee_structure = self.fee_structure["card_payment"]["international"]
                fees["foreign_transaction_fee"] = (
                    amount * Decimal(str(fee_structure["percentage"]))
                ) + Decimal(str(fee_structure["fixed"]))

        return fees

    def _calculate_effective_date(
        self, transaction_type: TransactionType, payment_channel: PaymentChannel
    ) -> datetime:
        """Calculate effective date for transaction."""
        now = datetime.now(timezone.utc)

        if transaction_type == TransactionType.ACH_TRANSFER:
            # ACH transfers typically take 1-2 business days
            effective_date = now + timedelta(days=1)
            # If Friday, move to Monday
            if effective_date.weekday() >= 5:  # Saturday or Sunday
                effective_date += timedelta(days=(7 - effective_date.weekday()))
            return effective_date

        elif transaction_type == TransactionType.WIRE_TRANSFER:
            # Wire transfers are usually same day if before cutoff
            cutoff_time = now.replace(hour=14, minute=0, second=0, microsecond=0)  # 2 PM
            if now < cutoff_time:
                return now
            else:
                return now + timedelta(days=1)

        else:
            # Most other transactions are immediate
            return now

    async def _evaluate_transaction_rules(
        self,
        transaction_type: TransactionType,
        amount: Decimal,
        payment_channel: PaymentChannel,
        beneficiary_bank: Optional[str],
    ) -> List[str]:
        """Evaluate transaction against processing rules."""
        actions = []

        for rule in self.transaction_rules.values():
            if not rule.enabled:
                continue

            if self._matches_rule(
                rule, transaction_type, amount, payment_channel, beneficiary_bank
            ):
                actions.append(rule.action)

        return actions

    def _matches_rule(
        self,
        rule: TransactionRule,
        transaction_type: TransactionType,
        amount: Decimal,
        payment_channel: PaymentChannel,
        beneficiary_bank: Optional[str],
    ) -> bool:
        """Check if transaction matches rule conditions."""
        condition = rule.condition

        # Check transaction type
        if "transaction_type" in condition:
            expected_type = condition["transaction_type"]
            if transaction_type.value != expected_type:
                return False

        # Check amount
        if "amount" in condition:
            amount_condition = condition["amount"]
            for operator, value in amount_condition.items():
                if operator == ">":
                    if not (amount > Decimal(str(value))):
                        return False
                elif operator == ">=":
                    if not (amount >= Decimal(str(value))):
                        return False
                elif operator == "<":
                    if not (amount < Decimal(str(value))):
                        return False
                elif operator == "<=":
                    if not (amount <= Decimal(str(value))):
                        return False

        # Check payment channel
        if "payment_channel" in condition:
            expected_channel = condition["payment_channel"]
            if payment_channel.value != expected_channel:
                return False

        # Check beneficiary bank
        if "beneficiary_bank" in condition:
            bank_condition = condition["beneficiary_bank"]
            if "not_in" in bank_condition:
                prohibited_banks = bank_condition["not_in"]
                if beneficiary_bank in prohibited_banks:
                    return False

        return True

    async def process_transaction(self, transaction_id: str) -> Dict[str, Any]:
        """
        Process a pending transaction.

        Args:
            transaction_id: Transaction identifier

        Returns:
            Processing result
        """
        if transaction_id not in self.transactions:
            return {"success": False, "error": "Transaction not found"}

        transaction = self.transactions[transaction_id]

        # Check if already processed
        if transaction.status != TransactionStatus.PENDING:
            return {
                "success": False,
                "error": f"Transaction already in status: {transaction.status.value}",
            }

        try:
            # Update status to processing
            transaction.status = TransactionStatus.PROCESSING
            transaction.updated_at = datetime.now(timezone.utc)

            # Simulate processing delay
            import asyncio

            await asyncio.sleep(0.1)  # Simulate processing time

            # Process based on transaction type
            if transaction.transaction_type == TransactionType.TRANSFER:
                result = await self._process_transfer(transaction)
            elif transaction.transaction_type == TransactionType.WIRE_TRANSFER:
                result = await self._process_wire_transfer(transaction)
            elif transaction.transaction_type == TransactionType.ACH_TRANSFER:
                result = await self._process_ach_transfer(transaction)
            elif transaction.transaction_type == TransactionType.BILL_PAY:
                result = await self._process_bill_payment(transaction)
            else:
                result = await self._process_general_transaction(transaction)

            if result["success"]:
                transaction.status = TransactionStatus.COMPLETED
                transaction.updated_at = datetime.utcnow()

                # Remove from pending queue
                if transaction_id in self.pending_transactions:
                    self.pending_transactions.remove(transaction_id)

                logger.info(f"Transaction {transaction_id} processed successfully")

                return {
                    "success": True,
                    "transaction_id": transaction_id,
                    "status": transaction.status.value,
                    "completion_time": transaction.updated_at.isoformat(),
                    "reference_number": result.get("reference"),
                    "confirmation_code": result.get("confirmation"),
                }
            else:
                transaction.status = TransactionStatus.FAILED
                transaction.updated_at = datetime.utcnow()

                # Add to failed transactions
                self.failed_transactions[transaction_id] = result.get("error", "Unknown error")

                logger.error(f"Transaction {transaction_id} failed: {result.get('error')}")

                return {
                    "success": False,
                    "error": result.get("error"),
                    "transaction_id": transaction_id,
                    "status": transaction.status.value,
                }

        except Exception as e:
            transaction.status = TransactionStatus.FAILED
            transaction.updated_at = datetime.utcnow()
            self.failed_transactions[transaction_id] = str(e)

            logger.error(f"Error processing transaction {transaction_id}: {e}")

            return {
                "success": False,
                "error": str(e),
                "transaction_id": transaction_id,
                "status": transaction.status.value,
            }

    async def _process_transfer(self, transaction: Transaction) -> Dict[str, Any]:
        """Process a transfer transaction."""
        # In production, this would interface with core banking system
        # For demonstration, simulate successful processing

        await asyncio.sleep(0.05)  # Simulate processing time

        return {
            "success": True,
            "reference": f"TRF{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "confirmation": hashlib.md5(
                f"{transaction.transaction_id}{datetime.now(timezone.utc).isoformat()}".encode()
            )
            .hexdigest()[:12]
            .upper(),
        }

    async def _process_wire_transfer(self, transaction: Transaction) -> Dict[str, Any]:
        """Process a wire transfer."""
        # Simulate wire transfer processing
        await asyncio.sleep(0.1)

        # Generate FedWire reference
        fedwire_ref = f"FW{datetime.now(timezone.utc).strftime('%Y%m%d')}{hashlib.md5(transaction.transaction_id.encode()).hexdigest()[:10].upper()}"

        return {
            "success": True,
            "reference": fedwire_ref,
            "confirmation": f"WIRE-{fedwire_ref}",
            "estimated_settlement": (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat(),
        }

    async def _process_ach_transfer(self, transaction: Transaction) -> Dict[str, Any]:
        """Process an ACH transfer."""
        # Simulate ACH processing
        await asyncio.sleep(0.05)

        # Generate ACH trace number
        trace_number = f"{datetime.now(timezone.utc).strftime('%y%j')}A{hashlib.md5(transaction.transaction_id.encode()).hexdigest()[:7].upper()}"

        return {
            "success": True,
            "reference": trace_number,
            "confirmation": f"ACH-{trace_number}",
            "effective_date": (
                transaction.effective_date.isoformat() if transaction.effective_date else None
            ),
        }

    async def _process_bill_payment(self, transaction: Transaction) -> Dict[str, Any]:
        """Process a bill payment."""
        await asyncio.sleep(0.05)

        return {
            "success": True,
            "reference": f"BP{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "confirmation": f"BILL-{hashlib.md5(transaction.transaction_id.encode()).hexdigest()[:8].upper()}",
            "payment_method": (
                "electronic" if transaction.payment_channel != PaymentChannel.CHECK else "check"
            ),
        }

    async def _process_general_transaction(self, transaction: Transaction) -> Dict[str, Any]:
        """Process general transaction types."""
        await asyncio.sleep(0.02)

        return {
            "success": True,
            "reference": f"TXN{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            "confirmation": hashlib.md5(transaction.transaction_id.encode())
            .hexdigest()[:10]
            .upper(),
        }

    async def get_transaction_status(self, transaction_id: str) -> Dict[str, Any]:
        """
        Get transaction status and details.

        Args:
            transaction_id: Transaction identifier

        Returns:
            Transaction status
        """
        if transaction_id not in self.transactions:
            return {"success": False, "error": "Transaction not found"}

        transaction = self.transactions[transaction_id]

        return {
            "success": True,
            "transaction_id": transaction_id,
            "status": transaction.status.value,
            "amount": float(transaction.amount),
            "currency": transaction.currency,
            "description": transaction.description,
            "transaction_type": transaction.transaction_type.value,
            "created_at": transaction.created_at.isoformat(),
            "updated_at": transaction.updated_at.isoformat(),
            "effective_date": (
                transaction.effective_date.isoformat() if transaction.effective_date else None
            ),
            "fees": {k: float(v) for k, v in transaction.fees.items()},
            "total_amount": float(transaction.amount + sum(transaction.fees.values())),
            "is_pending": transaction_id in self.pending_transactions,
            "has_failed": transaction_id in self.failed_transactions,
        }

    async def get_transaction_history(
        self,
        account_id: str,
        start_date: datetime,
        end_date: datetime,
        transaction_type: Optional[TransactionType] = None,
        limit: int = 100,
    ) -> Dict[str, Any]:
        """
        Get transaction history for an account.

        Args:
            account_id: Account identifier
            start_date: Start date
            end_date: End date
            transaction_type: Filter by transaction type
            limit: Maximum number of transactions

        Returns:
            Transaction history
        """
        # Filter transactions
        filtered = []
        for transaction in self.transactions.values():
            if transaction.account_id != account_id:
                continue

            if not (start_date <= transaction.timestamp <= end_date):
                continue

            if transaction_type and transaction.transaction_type != transaction_type:
                continue

            filtered.append(transaction)

        # Sort by timestamp (most recent first)
        filtered.sort(key=lambda x: x.timestamp, reverse=True)

        # Apply limit
        transactions = filtered[:limit]

        # Calculate statistics
        total_amount = sum(t.amount for t in transactions)
        total_fees = sum(sum(t.fees.values()) for t in transactions)

        # Count by type
        type_counts = {}
        for transaction in transactions:
            t_type = transaction.transaction_type.value
            type_counts[t_type] = type_counts.get(t_type, 0) + 1

        # Count by status
        status_counts = {}
        for transaction in transactions:
            status = transaction.status.value
            status_counts[status] = status_counts.get(status, 0) + 1

        return {
            "success": True,
            "account_id": account_id,
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "transactions": [
                {
                    "transaction_id": t.transaction_id,
                    "timestamp": t.timestamp.isoformat(),
                    "transaction_type": t.transaction_type.value,
                    "amount": float(t.amount),
                    "description": t.description,
                    "status": t.status.value,
                    "fees": {k: float(v) for k, v in t.fees.items()},
                }
                for t in transactions
            ],
            "total_transactions": len(transactions),
            "total_amount": float(total_amount),
            "total_fees": float(total_fees),
            "type_distribution": type_counts,
            "status_distribution": status_counts,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def reverse_transaction(self, transaction_id: str, reason: str) -> Dict[str, Any]:
        """
        Reverse a completed transaction.

        Args:
            transaction_id: Transaction to reverse
            reason: Reason for reversal

        Returns:
            Reversal result
        """
        if transaction_id not in self.transactions:
            return {"success": False, "error": "Transaction not found"}

        transaction = self.transactions[transaction_id]

        # Check if reversal is possible
        if transaction.status != TransactionStatus.COMPLETED:
            return {
                "success": False,
                "error": f"Cannot reverse transaction in status: {transaction.status.value}",
            }

        # Check time limit (within 30 days)
        days_since = (datetime.now(timezone.utc) - transaction.timestamp).days
        if days_since > 30:
            return {
                "success": False,
                "error": f"Transaction too old for reversal: {days_since} days",
            }

        try:
            # Create reversal transaction
            reversal_id = f"REV{transaction_id}"

            reversal = Transaction(
                transaction_id=reversal_id,
                account_id=transaction.account_id,
                customer_id=transaction.customer_id,
                transaction_type=transaction.transaction_type,
                amount=transaction.amount,
                description=f"Reversal: {transaction.description}",
                status=TransactionStatus.PENDING,
                payment_channel=transaction.payment_channel,
                beneficiary_account=transaction.beneficiary_account,
                beneficiary_name=transaction.beneficiary_name,
                metadata={
                    "original_transaction": transaction_id,
                    "reversal_reason": reason,
                    "reversed_at": datetime.now(timezone.utc).isoformat(),
                },
            )

            # Store reversal
            self.transactions[reversal_id] = reversal

            # Mark original as reversed
            transaction.status = TransactionStatus.REVERSED
            transaction.updated_at = datetime.utcnow()
            transaction.metadata["reversal"] = {
                "reversal_id": reversal_id,
                "reason": reason,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }

            # Process reversal
            reversal_result = await self.process_transaction(reversal_id)

            if reversal_result["success"]:
                logger.info(f"Transaction {transaction_id} reversed successfully")

                return {
                    "success": True,
                    "original_transaction": transaction_id,
                    "reversal_transaction": reversal_id,
                    "reversal_status": reversal.status.value,
                    "reason": reason,
                    "reversal_confirmation": reversal_result.get("confirmation"),
                }
            else:
                # Rollback
                transaction.status = TransactionStatus.COMPLETED
                del transaction.metadata["reversal"]
                del self.transactions[reversal_id]

                return {
                    "success": False,
                    "error": f"Reversal processing failed: {reversal_result.get('error')}",
                    "original_transaction": transaction_id,
                }

        except Exception as e:
            logger.error(f"Error reversing transaction {transaction_id}: {e}")
            return {"success": False, "error": str(e), "original_transaction": transaction_id}

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process transaction-related requests.

        Args:
            message: AgentMessage with transaction request

        Returns:
            AgentResponse with transaction results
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

            if action == "create_transaction":
                required_fields = [
                    "account_id",
                    "customer_id",
                    "transaction_type",
                    "amount",
                    "description",
                ]
                missing_fields = [f for f in required_fields if f not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse transaction type
                try:
                    transaction_type = TransactionType(content["transaction_type"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid transaction type: {content['transaction_type']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse payment channel
                payment_channel = PaymentChannel.ONLINE_BANKING
                if "payment_channel" in content:
                    try:
                        payment_channel = PaymentChannel(content["payment_channel"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid payment channel: {content['payment_channel']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                # Parse amount
                try:
                    amount = Decimal(str(content["amount"]))
                except:
                    return AgentResponse(
                        success=False,
                        error="Invalid amount format",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.create_transaction(
                    account_id=content["account_id"],
                    customer_id=content["customer_id"],
                    transaction_type=transaction_type,
                    amount=amount,
                    description=content["description"],
                    payment_channel=payment_channel,
                    beneficiary_account=content.get("beneficiary_account"),
                    beneficiary_name=content.get("beneficiary_name"),
                    beneficiary_bank=content.get("beneficiary_bank"),
                    beneficiary_routing=content.get("beneficiary_routing"),
                    reference=content.get("reference"),
                    merchant_id=content.get("merchant_id"),
                    merchant_category=content.get("merchant_category"),
                    metadata=content.get("metadata"),
                )

            elif action == "process_transaction":
                transaction_id = content.get("transaction_id")

                if not transaction_id:
                    return AgentResponse(
                        success=False,
                        error="transaction_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.process_transaction(transaction_id)

            elif action == "get_transaction_status":
                transaction_id = content.get("transaction_id")

                if not transaction_id:
                    return AgentResponse(
                        success=False,
                        error="transaction_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.get_transaction_status(transaction_id)

            elif action == "get_transaction_history":
                account_id = content.get("account_id")
                start_date_str = content.get("start_date")
                end_date_str = content.get("end_date")
                transaction_type_str = content.get("transaction_type")
                limit = content.get("limit", 100)

                if not all([account_id, start_date_str, end_date_str]):
                    return AgentResponse(
                        success=False,
                        error="account_id, start_date, and end_date are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    start_date = datetime.fromisoformat(start_date_str.replace("Z", "+00:00"))
                    end_date = datetime.fromisoformat(end_date_str.replace("Z", "+00:00"))
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error="Invalid date format. Use ISO format",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                transaction_type = None
                if transaction_type_str:
                    try:
                        transaction_type = TransactionType(transaction_type_str)
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid transaction type: {transaction_type_str}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.get_transaction_history(
                    account_id, start_date, end_date, transaction_type, limit
                )

            elif action == "reverse_transaction":
                transaction_id = content.get("transaction_id")
                reason = content.get("reason", "Customer request")

                if not transaction_id:
                    return AgentResponse(
                        success=False,
                        error="transaction_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.reverse_transaction(transaction_id, reason)

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: create_transaction, process_transaction, get_transaction_status, get_transaction_history, reverse_transaction",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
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
                    next_actions=["retry", "contact_customer_service"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_transaction_stats(self) -> Dict[str, Any]:
        """Get transaction agent statistics."""
        total_transactions = len(self.transactions)

        # Count by status
        status_counts = defaultdict(int)
        for transaction in self.transactions.values():
            status_counts[transaction.status.value] += 1

        # Count by type
        type_counts = defaultdict(int)
        for transaction in self.transactions.values():
            type_counts[transaction.transaction_type.value] += 1

        # Calculate totals
        total_amount = sum(t.amount for t in self.transactions.values())
        total_fees = sum(sum(t.fees.values()) for t in self.transactions.values())

        # Pending queue
        pending_count = len(self.pending_transactions)

        # Failed transactions
        failed_count = len(self.failed_transactions)

        # Transaction rules
        active_rules = sum(1 for r in self.transaction_rules.values() if r.enabled)

        return {
            "total_transactions": total_transactions,
            "status_distribution": dict(status_counts),
            "type_distribution": dict(type_counts),
            "total_amount": float(total_amount),
            "total_fees": float(total_fees),
            "pending_transactions": pending_count,
            "failed_transactions": failed_count,
            "active_rules": active_rules,
            "transaction_limits": self.transaction_limits,
            "average_transaction_amount": (
                float(total_amount / total_transactions) if total_transactions > 0 else 0
            ),
        }
