# Customer entities
"""
Customer-related entities for detailed customer management.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional, Dict, Any
from uuid import UUID, uuid4


class ContactPreference(Enum):
    """Customer contact preferences"""

    EMAIL = "email"
    SMS = "sms"
    PHONE = "phone"
    PUSH = "push"
    MAIL = "mail"


class RiskLevel(Enum):
    """Customer risk levels for AML/KYC"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    VERY_HIGH = "very_high"


@dataclass
class CustomerProfile:
    """Extended customer profile with preferences and settings"""

    profile_id: UUID
    customer_id: UUID
    risk_level: RiskLevel = RiskLevel.LOW
    preferred_contact_method: ContactPreference = ContactPreference.EMAIL
    language_preference: str = "en"
    timezone: str = "UTC"
    notification_settings: Dict[str, bool] = field(
        default_factory=lambda: {
            "transaction_alerts": True,
            "marketing_emails": False,
            "security_alerts": True,
            "balance_alerts": False,
        }
    )
    service_preferences: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class CustomerAddress:
    """Customer address entity"""

    address_id: UUID
    customer_id: UUID
    address_type: str  # "home", "work", "billing"
    street_address: str
    city: str
    state: str
    postal_code: str
    country: str
    is_primary: bool = False
    is_validated: bool = False
    validation_date: Optional[datetime] = None


@dataclass
class CustomerDocument:
    """KYC/AML document entity"""

    document_id: UUID
    customer_id: UUID
    document_type: str  # "passport", "driver_license", "utility_bill"
    document_number: str
    issuing_country: str
    issue_date: Optional[datetime] = None
    expiry_date: Optional[datetime] = None
    verification_status: str = "pending"  # pending, verified, rejected, expired
    verified_by: Optional[str] = None
    verified_date: Optional[datetime] = None
    document_url: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CustomerSegment:
    """Customer segmentation for targeted services"""

    segment_id: UUID
    segment_name: str
    description: str
    criteria: Dict[str, Any]  # Segmentation rules
    customer_count: int = 0
    average_balance: Optional[float] = None
    profitability_score: Optional[float] = None
    retention_risk: Optional[float] = None


@dataclass
class InteractionHistory:
    """Record of customer interactions"""

    interaction_id: UUID
    customer_id: UUID
    interaction_type: str  # "call", "chat", "email", "in_person"
    channel: str  # "mobile_app", "web", "branch", "phone"
    agent_id: Optional[str] = None
    topic: Optional[str] = None
    summary: Optional[str] = None
    sentiment_score: Optional[float] = None  # -1 to 1
    duration_seconds: Optional[int] = None
    resolved: bool = False
    resolution: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

@dataclass
class ComplaintSeverity(Enum):
    """Severity levels for customer complaints"""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    
