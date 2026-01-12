# Banking entities
"""
Banking domain entities following Domain-Driven Design principles.
These are the core business objects that represent banking concepts.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any
from uuid import UUID, uuid4


class AccountType(Enum):
    """Types of banking accounts"""

    CHECKING = "checking"
    SAVINGS = "savings"
    BUSINESS = "business"
    LOAN = "loan"
    CREDIT_CARD = "credit_card"
    INVESTMENT = "investment"
    MORTGAGE = "mortgage"


class TransactionType(Enum):
    """Types of banking transactions"""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"
    PAYMENT = "payment"
    FEE = "fee"
    INTEREST = "interest"


class TransactionStatus(Enum):
    """Status of transactions"""

    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    FRAUD_REVIEW = "fraud_review"


class CustomerTier(Enum):
    """Customer tiers for personalized service"""

    STANDARD = "standard"
    PREMIUM = "premium"
    PRIVATE = "private"
    BUSINESS = "business"


@dataclass
class Customer:
    """Customer entity representing a banking customer"""

    customer_id: UUID
    first_name: str
    last_name: str
    email: str
    phone_number: Optional[str]
    date_of_birth: datetime
    customer_tier: CustomerTier = CustomerTier.STANDARD
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True
    risk_score: float = 0.0  # 0-100 risk assessment
    kyc_status: str = "pending"  # KYC compliance status

    def get_full_name(self) -> str:
        return f"{self.first_name} {self.last_name}"

    def update_risk_score(self, new_score: float) -> None:
        """Update customer risk score with validation"""
        if 0 <= new_score <= 100:
            self.risk_score = new_score
            self.updated_at = datetime.now(timezone.utc)
        else:
            raise ValueError("Risk score must be between 0 and 100")


@dataclass
class Account:
    """Bank account entity"""

    account_id: UUID
    customer_id: UUID
    account_number: str
    account_type: AccountType
    balance: float = 0.0
    currency: str = "USD"
    opened_date: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    closed_date: Optional[datetime] = None
    is_active: bool = True
    overdraft_limit: float = 0.0
    interest_rate: float = 0.0
    minimum_balance: float = 0.0
    tags: List[str] = field(default_factory=list)

    def can_withdraw(self, amount: float) -> bool:
        """Check if withdrawal is allowed considering balance and limits"""
        available_balance = self.balance + self.overdraft_limit
        return amount <= available_balance and self.is_active

    def withdraw(self, amount: float) -> bool:
        """Withdraw amount from account if possible"""
        if self.can_withdraw(amount):
            self.balance -= amount
            return True
        return False

    def deposit(self, amount: float) -> None:
        """Deposit amount to account"""
        self.balance += amount

    def get_available_balance(self) -> float:
        """Get available balance including overdraft"""
        return self.balance + self.overdraft_limit


@dataclass
class Transaction:
    """Banking transaction entity"""

    transaction_id: UUID
    account_id: UUID
    customer_id: UUID
    amount: float
    transaction_type: TransactionType
    currency: str = "USD"
    status: TransactionStatus = TransactionStatus.PENDING
    description: Optional[str] = None
    merchant_name: Optional[str] = None
    merchant_category: Optional[str] = None
    reference_number: Optional[str] = None
    initiated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    fraud_score: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def complete(self, fraud_score: Optional[float] = None) -> None:
        """Mark transaction as completed"""
        self.status = TransactionStatus.COMPLETED
        self.completed_at = datetime.now(timezone.utc)
        if fraud_score is not None:
            self.fraud_score = fraud_score

    def flag_for_fraud_review(self) -> None:
        """Flag transaction for fraud review"""
        self.status = TransactionStatus.FRAUD_REVIEW

    def cancel(self, reason: str = "") -> None:
        """Cancel the transaction"""
        self.status = TransactionStatus.CANCELLED
        self.metadata["cancellation_reason"] = reason
        self.completed_at = datetime.now(timezone.utc)


@dataclass
class Loan:
    """Loan entity"""

    loan_id: UUID
    customer_id: UUID
    account_id: UUID
    loan_amount: float
    interest_rate: float
    term_months: int
    start_date: datetime
    remaining_balance: float
    monthly_payment: float
    loan_type: str  # e.g., "personal", "mortgage", "auto"
    status: str = "active"  # active, paid-off, defaulted, etc.
    next_payment_date: Optional[datetime] = None
    total_paid: float = 0.0
    missed_payments: int = 0


@dataclass
class Product:
    """Banking product entity (accounts, loans, credit cards, etc.)"""

    product_id: UUID
    name: str
    product_type: str
    description: str
    eligibility_criteria: Dict[str, Any]
    features: List[str]
    fees: Dict[str, float]
    interest_rates: Dict[str, float]
    minimum_balance: Optional[float] = None
    maximum_balance: Optional[float] = None
    is_active: bool = True
    target_customer_tier: List[CustomerTier] = field(default_factory=list)
