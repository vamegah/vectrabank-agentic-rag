# Fraud detection agent
"""
Fraud Detection Agent - Monitors and detects fraudulent activities in banking operations.
"""
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import json
from collections import defaultdict

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent, RAGConfig
import logging

logger = logging.getLogger(__name__)


class FraudRiskLevel(Enum):
    """Fraud risk levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class FraudType(Enum):
    """Types of fraud."""

    IDENTITY_THEFT = "identity_theft"
    ACCOUNT_TAKEOVER = "account_takeover"
    TRANSACTION_FRAUD = "transaction_fraud"
    APPLICATION_FRAUD = "application_fraud"
    MONEY_LAUNDERING = "money_laundering"
    PHISHING = "phishing"
    INSIDER_THREAT = "insider_threat"


class FraudPattern(BaseModel):
    """Pattern definition for fraud detection."""

    pattern_id: str
    name: str
    description: str
    conditions: List[Dict[str, Any]]
    risk_score: int  # 1-100
    fraud_type: FraudType
    detection_window_hours: int = 24
    threshold: float = 0.8  # Threshold for pattern matching


class FraudAlert(BaseModel):
    """Fraud alert model."""

    alert_id: str
    customer_id: str
    account_id: Optional[str] = None
    transaction_id: Optional[str] = None
    fraud_type: FraudType
    risk_level: FraudRiskLevel
    risk_score: int  # 1-100
    description: str
    detected_at: datetime = datetime.now(timezone.utc)
    status: str = "new"  # new, investigating, resolved, false_positive
    evidence: Dict[str, Any] = {}
    assigned_to: Optional[str] = None
    resolution: Optional[str] = None
    resolved_at: Optional[datetime] = None


class CustomerBehaviorProfile(BaseModel):
    """Customer behavior profile for anomaly detection."""

    customer_id: str
    typical_transaction_amounts: Dict[str, Tuple[float, float]] = {}  # (min, max) by category
    typical_transaction_times: List[str] = []  # Typical hours of activity
    typical_geographies: List[str] = []  # Typical locations
    transaction_frequency: Dict[str, int] = {}  # Transactions per day/week/month
    devices_used: List[str] = []  # Common devices
    login_patterns: Dict[str, Any] = {}  # Login times, frequencies
    last_updated: datetime = datetime.now(timezone.utc)


class FraudDetectionAgent(RAGAgent):
    """
    Fraud Detection Agent for monitoring and detecting fraudulent activities.

    Responsibilities:
    - Real-time transaction monitoring
    - Anomaly detection based on customer behavior
    - Pattern-based fraud detection
    - Risk scoring and alert generation
    - Investigation support
    - Regulatory reporting
    """

    def __init__(
        self,
        agent_id: str = "fraud_detection_001",
        name: str = "Fraud Detection System",
        description: str = "Monitors transactions and activities for fraudulent patterns",
        **kwargs,
    ):
        """
        Initialize Fraud Detection Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for fraud patterns and regulations
        rag_config = RAGConfig(
            retrieval_top_k=5,
            similarity_threshold=0.8,
            max_context_length=3000,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.FRAUD_DETECTION,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            rag_config=rag_config,
            knowledge_base_name="fraud_patterns_regulations",
            **kwargs,
        )

        # Fraud detection configuration
        self.fraud_patterns: Dict[str, FraudPattern] = {}
        self.fraud_alerts: Dict[str, FraudAlert] = {}
        self.behavior_profiles: Dict[str, CustomerBehaviorProfile] = {}

        # Risk thresholds
        self.risk_thresholds = {
            FraudRiskLevel.LOW: 30,
            FraudRiskLevel.MEDIUM: 50,
            FraudRiskLevel.HIGH: 75,
            FraudRiskLevel.CRITICAL: 90,
        }

        # Alert suppression (to prevent alert fatigue)
        self.alert_suppression: Dict[str, datetime] = {}  # customer_id -> last_alert_time

        # Initialize fraud patterns
        self._initialize_fraud_patterns()
        self._initialize_sample_data()

    def _initialize_fraud_patterns(self):
        """Initialize common fraud detection patterns."""
        patterns = [
            FraudPattern(
                pattern_id="FP001",
                name="High Value Unusual Transaction",
                description="Transaction significantly higher than customer's typical amounts",
                conditions=[
                    {"field": "amount", "operator": ">", "value": "typical_max * 3"},
                    {
                        "field": "merchant_category",
                        "operator": "not_in",
                        "value": "typical_categories",
                    },
                ],
                risk_score=75,
                fraud_type=FraudType.TRANSACTION_FRAUD,
                detection_window_hours=24,
                threshold=0.8,
            ),
            FraudPattern(
                pattern_id="FP002",
                name="Geographic Anomaly",
                description="Transaction from location not seen in customer's history",
                conditions=[
                    {"field": "location", "operator": "not_in", "value": "typical_geographies"},
                    {
                        "field": "time_since_last_transaction",
                        "operator": "<",
                        "value": "3600",
                    },  # 1 hour
                ],
                risk_score=65,
                fraud_type=FraudType.ACCOUNT_TAKEOVER,
                detection_window_hours=1,
                threshold=0.7,
            ),
            FraudPattern(
                pattern_id="FP003",
                name="Multiple Failed Logins",
                description="Multiple failed login attempts followed by successful login",
                conditions=[
                    {"field": "failed_login_attempts", "operator": ">=", "value": "3"},
                    {"field": "login_device", "operator": "not_in", "value": "typical_devices"},
                ],
                risk_score=80,
                fraud_type=FraudType.ACCOUNT_TAKEOVER,
                detection_window_hours=1,
                threshold=0.9,
            ),
            FraudPattern(
                pattern_id="FP004",
                name="Rapid Sequential Transactions",
                description="Multiple transactions in quick succession",
                conditions=[
                    {"field": "transaction_count", "operator": ">=", "value": "5"},
                    {"field": "time_window_minutes", "operator": "<", "value": "10"},
                ],
                risk_score=70,
                fraud_type=FraudType.TRANSACTION_FRAUD,
                detection_window_hours=1,
                threshold=0.85,
            ),
            FraudPattern(
                pattern_id="FP005",
                name="Structuring/Smurfing",
                description="Multiple transactions just below reporting threshold",
                conditions=[
                    {"field": "amount", "operator": "<", "value": "10000"},
                    {"field": "transaction_count", "operator": ">=", "value": "3"},
                    {"field": "total_amount", "operator": ">=", "value": "9000"},
                ],
                risk_score=85,
                fraud_type=FraudType.MONEY_LAUNDERING,
                detection_window_hours=24,
                threshold=0.8,
            ),
        ]

        for pattern in patterns:
            self.fraud_patterns[pattern.pattern_id] = pattern

    def _initialize_sample_data(self):
        """Initialize sample behavior profiles."""
        sample_profile = CustomerBehaviorProfile(
            customer_id="cust_001",
            typical_transaction_amounts={
                "groceries": (20.0, 200.0),
                "dining": (15.0, 150.0),
                "shopping": (50.0, 500.0),
                "utilities": (100.0, 300.0),
            },
            typical_transaction_times=["09:00-12:00", "17:00-20:00"],
            typical_geographies=["New York, NY", "Boston, MA"],
            transaction_frequency={"daily": 2, "weekly": 10},
            devices_used=["iPhone 14", "MacBook Pro", "Android Tablet"],
            login_patterns={
                "typical_times": ["08:00", "12:30", "19:00"],
                "devices": ["iPhone 14", "MacBook Pro"],
                "locations": ["New York, NY", "Boston, MA"],
            },
        )

        self.behavior_profiles["cust_001"] = sample_profile

    async def analyze_transaction(
        self, transaction: Dict[str, Any], customer_id: str, account_id: str
    ) -> Dict[str, Any]:
        """
        Analyze a transaction for potential fraud.

        Args:
            transaction: Transaction details
            customer_id: Customer identifier
            account_id: Account identifier

        Returns:
            Fraud analysis results
        """
        start_time = datetime.now(timezone.utc)

        # Get or create behavior profile
        profile = self.behavior_profiles.get(customer_id)
        if not profile:
            profile = await self._create_initial_profile(customer_id)

        # Check for alert suppression
        if self._is_alert_suppressed(customer_id):
            return {
                "risk_level": FraudRiskLevel.LOW.value,
                "risk_score": 0,
                "analysis_time": (datetime.now(timezone.utc) - start_time).total_seconds(),
                "suppressed": True,
            }

        # Apply fraud detection patterns
        pattern_matches = []
        total_risk_score = 0

        for pattern_id, pattern in self.fraud_patterns.items():
            match_result = self._evaluate_pattern(pattern, transaction, profile)

            if match_result["matches"]:
                pattern_matches.append(
                    {
                        "pattern_id": pattern_id,
                        "pattern_name": pattern.name,
                        "risk_score": pattern.risk_score,
                        "confidence": match_result["confidence"],
                        "fraud_type": pattern.fraud_type.value,
                    }
                )

                # Weight the risk score by confidence
                weighted_score = pattern.risk_score * match_result["confidence"]
                total_risk_score = max(total_risk_score, weighted_score)

        # Calculate overall risk
        risk_level = self._calculate_risk_level(total_risk_score)

        # Update behavior profile
        await self._update_behavior_profile(profile, transaction)

        # Create alert if risk is above threshold
        alert_created = False
        alert_id = None

        if risk_level in [FraudRiskLevel.HIGH, FraudRiskLevel.CRITICAL]:
            alert_created, alert_id = await self._create_fraud_alert(
                customer_id,
                account_id,
                transaction.get("transaction_id"),
                pattern_matches,
                total_risk_score,
                risk_level,
                transaction,
            )

        analysis_time = (datetime.now(timezone.utc) - start_time).total_seconds()

        return {
            "risk_level": risk_level.value,
            "risk_score": round(total_risk_score, 2),
            "pattern_matches": pattern_matches,
            "alert_created": alert_created,
            "alert_id": alert_id,
            "recommended_action": self._get_recommended_action(risk_level, pattern_matches),
            "analysis_time": analysis_time,
            "customer_profile_updated": True,
        }

    def _evaluate_pattern(
        self, pattern: FraudPattern, transaction: Dict[str, Any], profile: CustomerBehaviorProfile
    ) -> Dict[str, Any]:
        """
        Evaluate if transaction matches a fraud pattern.

        Args:
            pattern: Fraud pattern to evaluate
            transaction: Transaction details
            profile: Customer behavior profile

        Returns:
            Match result with confidence
        """
        conditions_met = 0
        total_conditions = len(pattern.conditions)

        for condition in pattern.conditions:
            field = condition["field"]
            operator = condition["operator"]
            value_template = condition["value"]

            # Resolve value template (e.g., "typical_max * 3")
            resolved_value = self._resolve_value_template(value_template, transaction, profile)

            # Get field value from transaction or profile
            field_value = self._get_field_value(field, transaction, profile)

            # Evaluate condition
            if self._evaluate_condition(field_value, operator, resolved_value):
                conditions_met += 1

        confidence = conditions_met / total_conditions if total_conditions > 0 else 0

        return {
            "matches": confidence >= pattern.threshold,
            "confidence": confidence,
            "conditions_met": conditions_met,
            "total_conditions": total_conditions,
        }

    def _resolve_value_template(
        self, template: str, transaction: Dict[str, Any], profile: CustomerBehaviorProfile
    ) -> Any:
        """Resolve value templates like 'typical_max * 3'."""
        if template.startswith("typical_"):
            # Handle typical value references
            if "typical_max" in template:
                category = transaction.get("category", "general")
                typical_range = profile.typical_transaction_amounts.get(category, (0, 1000))
                typical_max = typical_range[1]
                # Handle multiplication
                if "*" in template:
                    multiplier = float(template.split("*")[1].strip())
                    return typical_max * multiplier
                return typical_max

        # Try to parse as number
        try:
            return float(template)
        except:
            return template

    def _get_field_value(
        self, field: str, transaction: Dict[str, Any], profile: CustomerBehaviorProfile
    ) -> Any:
        """Get field value from transaction or profile."""
        # Check transaction first
        if field in transaction:
            return transaction[field]

        # Check profile attributes
        if hasattr(profile, field):
            return getattr(profile, field)

        # Check nested profile attributes
        if "." in field:
            parts = field.split(".")
            obj = profile
            for part in parts:
                if hasattr(obj, part):
                    obj = getattr(obj, part)
                elif isinstance(obj, dict) and part in obj:
                    obj = obj[part]
                else:
                    return None
            return obj

        return None

    def _evaluate_condition(self, field_value: Any, operator: str, value: Any) -> bool:
        """Evaluate a single condition."""
        try:
            if operator == ">":
                return float(field_value) > float(value)
            elif operator == ">=":
                return float(field_value) >= float(value)
            elif operator == "<":
                return float(field_value) < float(value)
            elif operator == "<=":
                return float(field_value) <= float(value)
            elif operator == "==":
                return field_value == value
            elif operator == "!=":
                return field_value != value
            elif operator == "in":
                return field_value in value
            elif operator == "not_in":
                return field_value not in value
            elif operator == "contains":
                return value in field_value
            elif operator == "not_contains":
                return value not in field_value
            else:
                logger.warning(f"Unknown operator: {operator}")
                return False
        except (TypeError, ValueError):
            logger.warning(f"Error evaluating condition: {field_value} {operator} {value}")
            return False

    def _calculate_risk_level(self, risk_score: float) -> FraudRiskLevel:
        """Calculate risk level based on score."""
        if risk_score >= self.risk_thresholds[FraudRiskLevel.CRITICAL]:
            return FraudRiskLevel.CRITICAL
        elif risk_score >= self.risk_thresholds[FraudRiskLevel.HIGH]:
            return FraudRiskLevel.HIGH
        elif risk_score >= self.risk_thresholds[FraudRiskLevel.MEDIUM]:
            return FraudRiskLevel.MEDIUM
        else:
            return FraudRiskLevel.LOW

    async def _create_initial_profile(self, customer_id: str) -> CustomerBehaviorProfile:
        """Create initial behavior profile for a customer."""
        profile = CustomerBehaviorProfile(
            customer_id=customer_id,
            typical_transaction_amounts={"general": (0, 1000)},
            typical_transaction_times=["09:00-18:00"],
            transaction_frequency={"daily": 1},
            devices_used=[],
            login_patterns={},
        )

        self.behavior_profiles[customer_id] = profile
        return profile

    async def _update_behavior_profile(
        self, profile: CustomerBehaviorProfile, transaction: Dict[str, Any]
    ):
        """Update behavior profile with new transaction."""
        # Update transaction amounts
        category = transaction.get("category", "general")
        amount = float(transaction.get("amount", 0))

        if category in profile.typical_transaction_amounts:
            min_amount, max_amount = profile.typical_transaction_amounts[category]
            profile.typical_transaction_amounts[category] = (
                min(min_amount, amount),
                max(max_amount, amount),
            )
        else:
            profile.typical_transaction_amounts[category] = (amount, amount)

        # Update transaction times
        transaction_time = transaction.get("timestamp")
        if transaction_time:
            try:
                hour = datetime.fromisoformat(transaction_time.replace("Z", "+00:00")).hour
                time_range = f"{hour:02d}:00-{(hour+1):02d}:00"
                if time_range not in profile.typical_transaction_times:
                    profile.typical_transaction_times.append(time_range)
            except:
                pass

        # Update geographies
        location = transaction.get("location")
        if location and location not in profile.typical_geographies:
            profile.typical_geographies.append(location)

        profile.last_updated = datetime.now(timezone.utc)

    async def _create_fraud_alert(
        self,
        customer_id: str,
        account_id: Optional[str],
        transaction_id: Optional[str],
        pattern_matches: List[Dict[str, Any]],
        risk_score: float,
        risk_level: FraudRiskLevel,
        transaction: Dict[str, Any],
    ) -> Tuple[bool, Optional[str]]:
        """Create a fraud alert."""
        # Check if we should suppress this alert
        if self._is_alert_suppressed(customer_id):
            return False, None

        alert_id = f"FRAUD_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{hashlib.md5(customer_id.encode()).hexdigest()[:8]}"

        # Determine fraud type from pattern matches
        fraud_type = FraudType.TRANSACTION_FRAUD
        if pattern_matches:
            # Use the highest risk pattern's fraud type
            highest_risk = max(pattern_matches, key=lambda x: x["risk_score"])
            fraud_type = FraudType(highest_risk["fraud_type"])

        # Create alert description
        description = f"Potential {fraud_type.value.replace('_', ' ')} detected"
        if pattern_matches:
            pattern_names = [p["pattern_name"] for p in pattern_matches[:2]]
            description += f" matching patterns: {', '.join(pattern_names)}"

        alert = FraudAlert(
            alert_id=alert_id,
            customer_id=customer_id,
            account_id=account_id,
            transaction_id=transaction_id,
            fraud_type=fraud_type,
            risk_level=risk_level,
            risk_score=int(risk_score),
            description=description,
            evidence={
                "transaction": transaction,
                "pattern_matches": pattern_matches,
                "analysis_timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        self.fraud_alerts[alert_id] = alert

        # Suppress alerts for this customer for a period
        self.alert_suppression[customer_id] = datetime.now(timezone.utc)

        logger.warning(f"Fraud alert created: {alert_id} for customer {customer_id}")

        return True, alert_id

    def _is_alert_suppressed(self, customer_id: str) -> bool:
        """Check if alerts are suppressed for this customer."""
        last_alert = self.alert_suppression.get(customer_id)
        if not last_alert:
            return False

        # Suppress for 1 hour after last alert
        suppression_period = timedelta(hours=1)
        return datetime.now(timezone.utc) - last_alert < suppression_period

    def _get_recommended_action(
        self, risk_level: FraudRiskLevel, pattern_matches: List[Dict[str, Any]]
    ) -> str:
        """Get recommended action based on risk level."""
        if risk_level == FraudRiskLevel.CRITICAL:
            return "BLOCK_TRANSACTION_AND_NOTIFY_SECURITY"
        elif risk_level == FraudRiskLevel.HIGH:
            return "REQUIRE_ADDITIONAL_VERIFICATION"
        elif risk_level == FraudRiskLevel.MEDIUM:
            return "FLAG_FOR_REVIEW"
        else:
            return "MONITOR_CONTINUOUSLY"

    async def investigate_alert(
        self,
        alert_id: str,
        investigator: str,
        notes: str,
        resolution: str,
        status: str = "resolved",
    ) -> Dict[str, Any]:
        """
        Investigate and resolve a fraud alert.

        Args:
            alert_id: Alert identifier
            investigator: Investigator name/ID
            notes: Investigation notes
            resolution: Resolution description
            status: Final status

        Returns:
            Investigation result
        """
        if alert_id not in self.fraud_alerts:
            return {"success": False, "error": "Alert not found"}

        alert = self.fraud_alerts[alert_id]

        alert.status = status
        alert.assigned_to = investigator
        alert.resolution = resolution
        alert.resolved_at = datetime.now(timezone.utc)

        # Add investigation notes to evidence
        if "investigation_notes" not in alert.evidence:
            alert.evidence["investigation_notes"] = []

        alert.evidence["investigation_notes"].append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "investigator": investigator,
                "notes": notes,
                "resolution": resolution,
            }
        )

        logger.info(f"Alert {alert_id} investigated by {investigator}")

        return {
            "success": True,
            "alert_id": alert_id,
            "status": alert.status,
            "investigator": investigator,
            "resolved_at": alert.resolved_at.isoformat(),
            "resolution": resolution,
        }

    async def get_fraud_statistics(
        self, start_date: datetime, end_date: datetime
    ) -> Dict[str, Any]:
        """
        Get fraud detection statistics for a period.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            Fraud statistics
        """
        # Filter alerts by date
        period_alerts = [
            alert
            for alert in self.fraud_alerts.values()
            if start_date <= alert.detected_at <= end_date
        ]

        # Calculate statistics
        total_alerts = len(period_alerts)

        # Count by fraud type
        fraud_type_counts = defaultdict(int)
        for alert in period_alerts:
            fraud_type_counts[alert.fraud_type.value] += 1

        # Count by risk level
        risk_level_counts = defaultdict(int)
        for alert in period_alerts:
            risk_level_counts[alert.risk_level.value] += 1

        # Count by status
        status_counts = defaultdict(int)
        for alert in period_alerts:
            status_counts[alert.status] += 1

        # Calculate false positive rate
        false_positives = sum(1 for alert in period_alerts if alert.status == "false_positive")
        false_positive_rate = false_positives / total_alerts if total_alerts > 0 else 0

        # Calculate average detection time (for resolved alerts)
        resolved_alerts = [a for a in period_alerts if a.resolved_at]
        avg_detection_time = None
        if resolved_alerts:
            total_time = sum(
                (a.resolved_at - a.detected_at).total_seconds() for a in resolved_alerts
            )
            avg_detection_time = total_time / len(resolved_alerts)

        return {
            "period": {"start": start_date.isoformat(), "end": end_date.isoformat()},
            "total_alerts": total_alerts,
            "fraud_type_distribution": dict(fraud_type_counts),
            "risk_level_distribution": dict(risk_level_counts),
            "status_distribution": dict(status_counts),
            "false_positive_rate": round(false_positive_rate, 4),
            "average_detection_time_seconds": (
                round(avg_detection_time, 2) if avg_detection_time else None
            ),
            "alerts_per_day": round(total_alerts / max((end_date - start_date).days, 1), 2),
        }

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process fraud detection requests.

        Args:
            message: AgentMessage with fraud detection request

        Returns:
            AgentResponse with fraud analysis
        """
        start_time = datetime.utcnow()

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

            if action == "analyze_transaction":
                transaction = content.get("transaction")
                customer_id = content.get("customer_id")
                account_id = content.get("account_id")

                if not all([transaction, customer_id, account_id]):
                    return AgentResponse(
                        success=False,
                        error="transaction, customer_id, and account_id are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.analyze_transaction(transaction, customer_id, account_id)

            elif action == "investigate_alert":
                alert_id = content.get("alert_id")
                investigator = content.get("investigator")
                notes = content.get("notes", "")
                resolution = content.get("resolution", "")
                status = content.get("status", "resolved")

                if not all([alert_id, investigator]):
                    return AgentResponse(
                        success=False,
                        error="alert_id and investigator are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.investigate_alert(
                    alert_id, investigator, notes, resolution, status
                )

            elif action == "get_statistics":
                start_date_str = content.get("start_date")
                end_date_str = content.get("end_date")

                if not all([start_date_str, end_date_str]):
                    return AgentResponse(
                        success=False,
                        error="start_date and end_date are required",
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

                result = await self.get_fraud_statistics(start_date, end_date)

            elif action == "add_pattern":
                pattern_data = content.get("pattern")
                if not pattern_data:
                    return AgentResponse(
                        success=False,
                        error="pattern data is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                try:
                    pattern = FraudPattern(**pattern_data)
                    self.fraud_patterns[pattern.pattern_id] = pattern
                    result = {"success": True, "pattern_id": pattern.pattern_id}
                except Exception as e:
                    result = {"success": False, "error": str(e)}

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: analyze_transaction, investigate_alert, get_statistics, add_pattern",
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
                    next_actions=["retry", "escalate_to_supervisor"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_agent_stats(self) -> Dict[str, Any]:
        """Get fraud detection agent statistics."""
        total_alerts = len(self.fraud_alerts)

        # Active alerts (not resolved)
        active_alerts = sum(1 for alert in self.fraud_alerts.values() if alert.status == "new")

        # High risk alerts
        high_risk_alerts = sum(
            1
            for alert in self.fraud_alerts.values()
            if alert.risk_level in [FraudRiskLevel.HIGH, FraudRiskLevel.CRITICAL]
        )

        # Behavior profiles
        total_profiles = len(self.behavior_profiles)

        # Fraud patterns
        total_patterns = len(self.fraud_patterns)

        # Calculate detection rate (if we had ground truth)
        # For now, use resolved alerts as proxy
        resolved_alerts = sum(
            1 for alert in self.fraud_alerts.values() if alert.status == "resolved"
        )
        detection_rate = resolved_alerts / total_alerts if total_alerts > 0 else 0

        return {
            "total_alerts": total_alerts,
            "active_alerts": active_alerts,
            "high_risk_alerts": high_risk_alerts,
            "behavior_profiles": total_profiles,
            "fraud_patterns": total_patterns,
            "detection_rate": round(detection_rate * 100, 2),
            "alert_suppression_active": len(self.alert_suppression),
            "average_risk_score": (
                round(sum(a.risk_score for a in self.fraud_alerts.values()) / total_alerts, 2)
                if total_alerts > 0
                else 0
            ),
        }
