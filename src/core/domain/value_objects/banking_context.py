# Banking context value object
"""
Value objects representing banking context for multi-agent conversations.
These are immutable objects that describe banking-specific contexts.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any, FrozenSet
from uuid import UUID


class FraudSeverity(Enum):
    """Severity levels for fraud alerts"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ConversationType(Enum):
    """Types of banking conversations"""

    ACCOUNT_INQUIRY = "account_inquiry"
    TRANSACTION_SUPPORT = "transaction_support"
    LOAN_APPLICATION = "loan_application"
    FRAUD_REPORT = "fraud_report"
    COMPLAINT = "complaint"
    PRODUCT_INQUIRY = "product_inquiry"
    TECHNICAL_SUPPORT = "technical_support"
    FINANCIAL_ADVICE = "financial_advice"
    KYC_VERIFICATION = "kyc_verification"


class CustomerIntent(Enum):
    """Customer intents in banking conversations"""

    CHECK_BALANCE = "check_balance"
    TRANSFER_MONEY = "transfer_money"
    PAY_BILL = "pay_bill"
    REPORT_FRAUD = "report_fraud"
    APPLY_LOAN = "apply_loan"
    OPEN_ACCOUNT = "open_account"
    CLOSE_ACCOUNT = "close_account"
    UPDATE_INFO = "update_info"
    DISPUTE_CHARGE = "dispute_charge"
    GET_STATEMENT = "get_statement"
    REQUEST_CARD = "request_card"
    CHANGE_LIMITS = "change_limits"


@dataclass(frozen=True)  # Value objects should be immutable
class BankingContext:
    """Context for banking conversations containing immutable context data"""

    conversation_id: UUID
    customer_id: Optional[UUID]
    conversation_type: ConversationType
    detected_intents: FrozenSet[CustomerIntent]
    customer_tier: str
    language: str = "en"
    timezone: str = "UTC"
    regulatory_region: str = "US"

    # Context flags
    requires_authentication: bool = False
    is_sensitive_topic: bool = False
    requires_compliance_review: bool = False
    needs_human_escalation: bool = False

    # Timestamps
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @property
    def has_multiple_intents(self) -> bool:
        return len(self.detected_intents) > 1

    @property
    def is_high_value_customer(self) -> bool:
        return self.customer_tier in ["premium", "private"]

    def requires_special_handling(self) -> bool:
        """Determine if conversation needs special handling"""
        return any(
            [
                self.is_sensitive_topic,
                self.requires_compliance_review,
                self.needs_human_escalation,
                self.conversation_type == ConversationType.FRAUD_REPORT,
            ]
        )


@dataclass(frozen=True)
class SessionContext:
    """User session context including authentication and preferences"""

    session_id: UUID
    user_id: UUID
    device_id: Optional[str]
    ip_address: Optional[str]
    user_agent: Optional[str]

    # Authentication
    authentication_level: str  # "basic", "multi_factor", "biometric"
    authentication_time: datetime
    session_expiry: datetime

    # Preferences
    preferred_channels: FrozenSet[str]  # "web", "mobile", "voice", "chat"
    accessibility_needs: FrozenSet[str]

    @property
    def is_mobile(self) -> bool:
        return "mobile" in self.preferred_channels

    @property
    def is_authenticated(self) -> bool:
        return self.authentication_level != "none"

    def time_remaining(self) -> float:
        """Seconds remaining in session"""
        return (self.session_expiry - datetime.now(timezone.utc)).total_seconds()


@dataclass(frozen=True)
class RegulatoryContext:
    """Regulatory and compliance context"""

    jurisdiction: str
    regulations: FrozenSet[str]  # e.g., "gdpr", "ccpa", "sox", "pci_dss"
    compliance_level: str  # "low", "medium", "high"
    data_retention_period_days: int
    requires_consent: bool
    consent_given: bool = False

    # Privacy flags
    requires_data_masking: bool = False
    requires_encryption: bool = False
    allows_data_export: bool = False

    @property
    def is_gdpr_applicable(self) -> bool:
        return "gdpr" in self.regulations and self.jurisdiction in ["EU", "UK"]

    @property
    def is_hipaa_applicable(self) -> bool:
        return "hipaa" in self.regulations and self.jurisdiction == "US"


@dataclass(frozen=True)
class ProductContext:
    """Context about banking products being discussed"""

    product_type: str
    product_ids: FrozenSet[UUID]
    features: FrozenSet[str]
    eligibility_criteria: Dict[str, Any]
    fees: Dict[str, float]
    interest_rates: Dict[str, float]

    @property
    def has_multiple_products(self) -> bool:
        return len(self.product_ids) > 1

    def is_eligible(self, customer_attributes: Dict[str, Any]) -> bool:
        """Check if customer meets eligibility criteria"""
        for criterion, value in self.eligibility_criteria.items():
            if criterion in customer_attributes:
                if not self._meets_criterion(customer_attributes[criterion], value):
                    return False
        return True

    def _meets_criterion(self, actual_value: Any, required_value: Any) -> bool:
        """Check if actual value meets required criterion"""
        if isinstance(required_value, dict):
            # Handle range criteria like {"min": 18, "max": 65}
            if "min" in required_value and actual_value < required_value["min"]:
                return False
            if "max" in required_value and actual_value > required_value["max"]:
                return False
            return True
        return (
            actual_value >= required_value
            if isinstance(actual_value, (int, float))
            else actual_value == required_value
        )
