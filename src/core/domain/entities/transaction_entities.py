# Transaction entities
"""
Transaction-related entities for detailed transaction management.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any
from uuid import UUID, uuid4


class TransactionCategory(Enum):
    """Transaction categories for spending analysis"""

    INCOME = "income"
    HOUSING = "housing"
    TRANSPORTATION = "transportation"
    FOOD = "food"
    UTILITIES = "utilities"
    HEALTHCARE = "healthcare"
    ENTERTAINMENT = "entertainment"
    SHOPPING = "shopping"
    TRAVEL = "travel"
    EDUCATION = "education"
    INVESTMENT = "investment"
    TRANSFER = "transfer"
    OTHER = "other"


class FraudIndicator(Enum):
    """Indicators of potential fraud"""

    UNUSUAL_LOCATION = "unusual_location"
    LARGE_AMOUNT = "large_amount"
    FREQUENT_TRANSACTIONS = "frequent_transactions"
    NEW_MERCHANT = "new_merchant"
    SUSPICIOUS_TIME = "suspicious_time"
    DATA_BREACH_MATCH = "data_breach_match"


@dataclass
class TransactionBatch:
    """Batch of transactions for processing"""

    batch_id: UUID
    batch_date: datetime
    transaction_count: int
    total_amount: float
    status: str = "pending"  # pending, processing, completed, failed
    processing_started: Optional[datetime] = None
    processing_completed: Optional[datetime] = None
    error_count: int = 0
    success_count: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Merchant:
    """Merchant information for transactions"""

    merchant_id: UUID
    merchant_name: str
    merchant_category_code: str
    location: Optional[str] = None
    country: Optional[str] = None
    risk_score: float = 0.0
    is_high_risk: bool = False
    last_transaction_date: Optional[datetime] = None


@dataclass
class TransactionPattern:
    """Pattern of transactions for fraud detection"""

    pattern_id: UUID
    customer_id: UUID
    pattern_type: str  # "spending", "timing", "location"
    baseline_data: Dict[str, Any]  # Baseline behavior
    deviation_threshold: float
    last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    is_active: bool = True


@dataclass
class WireTransfer:
    """Wire transfer specific transaction"""

    wire_id: UUID
    transaction_id: UUID
    beneficiary_name: str
    beneficiary_account: str
    beneficiary_bank: str
    beneficiary_bank_code: str
    intermediary_bank: Optional[str] = None
    swift_code: Optional[str] = None
    purpose_of_payment: Optional[str] = None
    fees: float = 0.0
    exchange_rate: Optional[float] = None
    estimated_delivery_date: Optional[datetime] = None


@dataclass
class RecurringTransaction:
    """Recurring transaction template"""

    recurring_id: UUID
    customer_id: UUID
    account_id: UUID
    amount: float
    frequency: str  # "daily", "weekly", "monthly", "yearly"
    next_due_date: datetime
    end_date: Optional[datetime] = None
    description: str = ""
    is_active: bool = True
    category: Optional[TransactionCategory] = None
    merchant_name: Optional[str] = None
    total_occurrences: Optional[int] = None
    occurrences_completed: int = 0


@dataclass
class FraudAlert:
    """Fraud detection alert"""

    alert_id: UUID
    transaction_id: UUID
    customer_id: UUID
    alert_type: str
    severity: str  # "low", "medium", "high", "critical"
    indicators: List[FraudIndicator]
    score: float  # 0-100 fraud probability
    status: str = "open"  # open, investigating, resolved, false_positive
    assigned_to: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    resolved_at: Optional[datetime] = None
    resolution_details: Optional[str] = None
