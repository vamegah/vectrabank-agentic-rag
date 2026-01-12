# Loan agent
"""
Loan Agent - Handles loan applications, processing, and management.
"""
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
from decimal import Decimal
import math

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


class LoanType(Enum):
    """Loan types."""

    PERSONAL = "personal"
    MORTGAGE = "mortgage"
    AUTO = "auto"
    BUSINESS = "business"
    EDUCATION = "education"
    HOME_EQUITY = "home_equity"
    CREDIT_LINE = "credit_line"


class LoanStatus(Enum):
    """Loan application status."""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    OFFERED = "offered"
    ACCEPTED = "accepted"
    DISBURSED = "disbursed"
    ACTIVE = "active"
    DELINQUENT = "delinquent"
    DEFAULTED = "defaulted"
    PAID_OFF = "paid_off"
    CLOSED = "closed"


class LoanTermUnit(Enum):
    """Loan term units."""

    MONTHS = "months"
    YEARS = "years"


class CreditScoreTier(Enum):
    """Credit score tiers."""

    POOR = "poor"  # 300-579
    FAIR = "fair"  # 580-669
    GOOD = "good"  # 670-739
    VERY_GOOD = "very_good"  # 740-799
    EXCELLENT = "excellent"  # 800-850


class LoanApplication(BaseModel):
    """Loan application model."""

    application_id: str
    customer_id: str
    loan_type: LoanType
    requested_amount: Decimal
    purpose: str
    term: int
    term_unit: LoanTermUnit = LoanTermUnit.MONTHS
    collateral_value: Optional[Decimal] = None
    collateral_description: Optional[str] = None
    income: Decimal
    employment_status: str
    employment_duration: int  # in months
    credit_score: int
    debt_to_income_ratio: Decimal
    status: LoanStatus = LoanStatus.DRAFT
    interest_rate: Optional[Decimal] = None
    monthly_payment: Optional[Decimal] = None
    total_interest: Optional[Decimal] = None
    total_repayment: Optional[Decimal] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    rejected_reason: Optional[str] = None
    officer_notes: List[Dict[str, Any]] = []
    documents: Dict[str, str] = {}  # document_type -> document_id
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)


class LoanOffer(BaseModel):
    """Loan offer model."""

    offer_id: str
    application_id: str
    customer_id: str
    approved_amount: Decimal
    interest_rate: Decimal
    term: int
    term_unit: LoanTermUnit
    monthly_payment: Decimal
    total_interest: Decimal
    total_repayment: Decimal
    origination_fee: Decimal
    annual_percentage_rate: Decimal
    expiration_date: datetime
    conditions: List[str] = []
    created_at: datetime = datetime.now(timezone.utc)


class LoanDisbursement(BaseModel):
    """Loan disbursement model."""

    disbursement_id: str
    loan_id: str
    amount: Decimal
    disbursement_date: datetime
    method: str  # check, wire, ach, account_credit
    account_number: Optional[str] = None
    routing_number: Optional[str] = None
    check_number: Optional[str] = None
    reference: str
    created_at: datetime = datetime.utcnow()


class LoanPayment(BaseModel):
    """Loan payment model."""

    payment_id: str
    loan_id: str
    amount: Decimal
    payment_date: datetime
    principal_amount: Decimal
    interest_amount: Decimal
    remaining_balance: Decimal
    payment_method: str
    status: str = "completed"
    reference: Optional[str] = None
    created_at: datetime = datetime.utcnow()


class LoanAgent(RAGAgent):
    """
    Loan Agent for handling loan applications, processing, and management.

    Responsibilities:
    - Loan application processing
    - Credit risk assessment
    - Loan approval workflow
    - Loan offer generation
    - Disbursement processing
    - Payment tracking and management
    - Delinquency management
    """

    def __init__(
        self,
        agent_id: str = "loan_agent_001",
        name: str = "Loan Processing System",
        description: str = "Handles loan applications, underwriting, and loan management",
        **kwargs,
    ):
        """
        Initialize Loan Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for loan policies and regulations
        rag_config = RAGConfig(
            retrieval_top_k=4,
            similarity_threshold=0.8,
            max_context_length=3500,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.LOAN,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            rag_config=rag_config,
            knowledge_base_name="loan_policies_regulations",
            **kwargs,
        )

        # Loan management
        self.loan_applications: Dict[str, LoanApplication] = {}
        self.loan_offers: Dict[str, LoanOffer] = {}
        self.active_loans: Dict[str, Dict[str, Any]] = {}
        self.loan_payments: Dict[str, List[LoanPayment]] = defaultdict(list)

        # Loan policies
        self.loan_policies = self._initialize_loan_policies()

        # Credit scoring model
        self.credit_scoring = self._initialize_credit_scoring()

        # Interest rate matrix
        self.interest_rate_matrix = self._initialize_interest_rate_matrix()

        # Initialize with sample data
        self._initialize_sample_data()

    def _initialize_loan_policies(self) -> Dict[str, Any]:
        """Initialize loan policies."""
        return {
            "personal_loan": {
                "min_amount": 1000,
                "max_amount": 50000,
                "min_term": 12,
                "max_term": 60,
                "min_credit_score": 580,
                "max_debt_to_income": 0.43,
                "document_requirements": ["proof_of_income", "identification", "bank_statements"],
            },
            "mortgage": {
                "min_amount": 50000,
                "max_amount": 2000000,
                "min_term": 180,
                "max_term": 360,
                "min_credit_score": 620,
                "max_debt_to_income": 0.36,
                "document_requirements": [
                    "proof_of_income",
                    "tax_returns",
                    "bank_statements",
                    "property_appraisal",
                    "title_insurance",
                ],
            },
            "auto_loan": {
                "min_amount": 5000,
                "max_amount": 100000,
                "min_term": 12,
                "max_term": 84,
                "min_credit_score": 550,
                "max_debt_to_income": 0.45,
                "document_requirements": [
                    "proof_of_income",
                    "identification",
                    "vehicle_information",
                ],
            },
            "business_loan": {
                "min_amount": 10000,
                "max_amount": 500000,
                "min_term": 12,
                "max_term": 120,
                "min_credit_score": 650,
                "max_debt_to_income": 0.50,
                "document_requirements": [
                    "business_plan",
                    "financial_statements",
                    "tax_returns",
                    "business_licenses",
                ],
            },
        }

    def _initialize_credit_scoring(self) -> Dict[str, Any]:
        """Initialize credit scoring model."""
        return {
            "score_weights": {
                "payment_history": 0.35,
                "amounts_owed": 0.30,
                "credit_history_length": 0.15,
                "credit_mix": 0.10,
                "new_credit": 0.10,
            },
            "score_ranges": {
                "poor": (300, 579),
                "fair": (580, 669),
                "good": (670, 739),
                "very_good": (740, 799),
                "excellent": (800, 850),
            },
            "risk_factors": [
                {"factor": "late_payments", "weight": -20},
                {"factor": "high_credit_utilization", "weight": -15},
                {"factor": "short_credit_history", "weight": -10},
                {"factor": "multiple_inquiries", "weight": -5},
                {"factor": "no_collateral", "weight": -10},
                {"factor": "stable_employment", "weight": 15},
                {"factor": "low_debt_to_income", "weight": 20},
                {"factor": "existing_customer", "weight": 10},
            ],
        }

    def _initialize_interest_rate_matrix(self) -> Dict[str, Dict[str, Decimal]]:
        """Initialize interest rate matrix by loan type and credit tier."""
        return {
            "personal": {
                "excellent": Decimal("0.0799"),  # 7.99%
                "very_good": Decimal("0.0999"),  # 9.99%
                "good": Decimal("0.1299"),  # 12.99%
                "fair": Decimal("0.1799"),  # 17.99%
                "poor": Decimal("0.2499"),  # 24.99%
            },
            "mortgage": {
                "excellent": Decimal("0.0599"),  # 5.99%
                "very_good": Decimal("0.0649"),  # 6.49%
                "good": Decimal("0.0699"),  # 6.99%
                "fair": Decimal("0.0799"),  # 7.99%
                "poor": Decimal("0.0899"),  # 8.99%
            },
            "auto": {
                "excellent": Decimal("0.0399"),  # 3.99%
                "very_good": Decimal("0.0499"),  # 4.99%
                "good": Decimal("0.0599"),  # 5.99%
                "fair": Decimal("0.0999"),  # 9.99%
                "poor": Decimal("0.1499"),  # 14.99%
            },
            "business": {
                "excellent": Decimal("0.0699"),  # 6.99%
                "very_good": Decimal("0.0799"),  # 7.99%
                "good": Decimal("0.0999"),  # 9.99%
                "fair": Decimal("0.1299"),  # 12.99%
                "poor": Decimal("0.1799"),  # 17.99%
            },
        }

    def _initialize_sample_data(self):
        """Initialize sample loan data."""
        # Sample loan application
        sample_application = LoanApplication(
            application_id="APP001",
            customer_id="cust_001",
            loan_type=LoanType.PERSONAL,
            requested_amount=Decimal("15000.00"),
            purpose="Home renovation",
            term=36,
            term_unit=LoanTermUnit.MONTHS,
            income=Decimal("75000.00"),
            employment_status="employed",
            employment_duration=60,
            credit_score=720,
            debt_to_income_ratio=Decimal("0.35"),
            status=LoanStatus.APPROVED,
            interest_rate=Decimal("0.0999"),
            monthly_payment=Decimal("478.50"),
            submitted_at=datetime.now(timezone.utc) - timedelta(days=10),
            reviewed_at=datetime.now(timezone.utc) - timedelta(days=8),
            approved_at=datetime.now(timezone.utc) - timedelta(days=7),
        )

        self.loan_applications["APP001"] = sample_application

        # Sample loan offer
        sample_offer = LoanOffer(
            offer_id="OFFER001",
            application_id="APP001",
            customer_id="cust_001",
            approved_amount=Decimal("15000.00"),
            interest_rate=Decimal("0.0999"),
            term=36,
            term_unit=LoanTermUnit.MONTHS,
            monthly_payment=Decimal("478.50"),
            total_interest=Decimal("2226.00"),
            total_repayment=Decimal("17226.00"),
            origination_fee=Decimal("300.00"),
            annual_percentage_rate=Decimal("0.1045"),
            expiration_date=datetime.now(timezone.utc) + timedelta(days=30),
            conditions=["Provide proof of income", "Sign loan agreement"],
        )

        self.loan_offers["OFFER001"] = sample_offer

    async def create_loan_application(
        self,
        customer_id: str,
        loan_type: LoanType,
        requested_amount: Decimal,
        purpose: str,
        term: int,
        term_unit: LoanTermUnit,
        income: Decimal,
        employment_status: str,
        employment_duration: int,
        credit_score: int,
        debt_to_income_ratio: Decimal,
        collateral_value: Optional[Decimal] = None,
        collateral_description: Optional[str] = None,
        documents: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new loan application.

        Args:
            customer_id: Customer identifier
            loan_type: Type of loan
            requested_amount: Requested loan amount
            purpose: Purpose of loan
            term: Loan term
            term_unit: Term unit (months/years)
            income: Annual income
            employment_status: Employment status
            employment_duration: Employment duration in months
            credit_score: Credit score
            debt_to_income_ratio: Debt to income ratio
            collateral_value: Value of collateral
            collateral_description: Description of collateral
            documents: Loan documents

        Returns:
            Loan application creation result
        """
        # Generate application ID
        application_id = (
            f"APP{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.loan_applications) + 1:04d}"
        )

        # Validate application against policies
        validation_result = self._validate_loan_application(
            loan_type, requested_amount, term, credit_score, debt_to_income_ratio
        )

        if not validation_result["valid"]:
            return {
                "success": False,
                "error": f"Loan application validation failed: {validation_result['errors']}",
                "application_id": application_id,
                "status": LoanStatus.REJECTED.value,
            }

        # Calculate initial risk score
        risk_score = await self._calculate_risk_score(
            credit_score, debt_to_income_ratio, employment_duration, collateral_value
        )

        # Create loan application
        application = LoanApplication(
            application_id=application_id,
            customer_id=customer_id,
            loan_type=loan_type,
            requested_amount=requested_amount,
            purpose=purpose,
            term=term,
            term_unit=term_unit,
            collateral_value=collateral_value,
            collateral_description=collateral_description,
            income=income,
            employment_status=employment_status,
            employment_duration=employment_duration,
            credit_score=credit_score,
            debt_to_income_ratio=debt_to_income_ratio,
            status=LoanStatus.DRAFT,
            documents=documents or {},
        )

        self.loan_applications[application_id] = application

        logger.info(f"Created loan application {application_id} for customer {customer_id}")

        return {
            "success": True,
            "application_id": application_id,
            "status": application.status.value,
            "risk_score": risk_score,
            "validation_result": validation_result,
            "next_steps": ["Submit application", "Provide required documents"],
        }

    def _validate_loan_application(
        self,
        loan_type: LoanType,
        requested_amount: Decimal,
        term: int,
        credit_score: int,
        debt_to_income_ratio: Decimal,
    ) -> Dict[str, Any]:
        """Validate loan application against policies."""
        errors = []
        warnings = []

        loan_type_str = loan_type.value

        if loan_type_str not in self.loan_policies:
            errors.append(f"Unsupported loan type: {loan_type_str}")
            return {"valid": False, "errors": errors, "warnings": warnings}

        policy = self.loan_policies[loan_type_str]

        # Check amount
        if requested_amount < policy["min_amount"]:
            errors.append(
                f"Requested amount ${requested_amount} below minimum ${policy['min_amount']}"
            )
        elif requested_amount > policy["max_amount"]:
            errors.append(
                f"Requested amount ${requested_amount} above maximum ${policy['max_amount']}"
            )

        # Check term
        if term < policy["min_term"]:
            errors.append(
                f"Loan term {term} {loan_type.term_unit.value} below minimum {policy['min_term']}"
            )
        elif term > policy["max_term"]:
            errors.append(
                f"Loan term {term} {loan_type.term_unit.value} above maximum {policy['max_term']}"
            )

        # Check credit score
        if credit_score < policy["min_credit_score"]:
            errors.append(f"Credit score {credit_score} below minimum {policy['min_credit_score']}")

        # Check debt to income ratio
        if debt_to_income_ratio > policy["max_debt_to_income"]:
            errors.append(
                f"Debt to income ratio {debt_to_income_ratio} above maximum {policy['max_debt_to_income']}"
            )

        # Warnings
        if credit_score < policy["min_credit_score"] + 50:
            warnings.append("Credit score is borderline for this loan type")

        if debt_to_income_ratio > policy["max_debt_to_income"] * 0.9:
            warnings.append("Debt to income ratio is approaching the maximum limit")

        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings,
            "policy_compliance": {
                "amount_within_limits": len([e for e in errors if "amount" in e]) == 0,
                "term_within_limits": len([e for e in errors if "term" in e]) == 0,
                "credit_score_adequate": len([e for e in errors if "credit score" in e]) == 0,
                "dti_acceptable": len([e for e in errors if "Debt to income" in e]) == 0,
            },
        }

    async def _calculate_risk_score(
        self,
        credit_score: int,
        debt_to_income_ratio: Decimal,
        employment_duration: int,
        collateral_value: Optional[Decimal],
    ) -> float:
        """Calculate risk score for loan application."""
        base_score = 50.0  # Start with neutral score

        # Adjust for credit score
        if credit_score >= 800:
            base_score += 30
        elif credit_score >= 740:
            base_score += 20
        elif credit_score >= 670:
            base_score += 10
        elif credit_score >= 580:
            base_score += 0
        else:
            base_score -= 20

        # Adjust for debt to income ratio
        if debt_to_income_ratio <= 0.20:
            base_score += 20
        elif debt_to_income_ratio <= 0.35:
            base_score += 10
        elif debt_to_income_ratio <= 0.43:
            base_score += 0
        elif debt_to_income_ratio <= 0.50:
            base_score -= 10
        else:
            base_score -= 20

        # Adjust for employment stability
        if employment_duration >= 60:  # 5 years
            base_score += 15
        elif employment_duration >= 24:  # 2 years
            base_score += 10
        elif employment_duration >= 12:  # 1 year
            base_score += 5
        else:
            base_score -= 10

        # Adjust for collateral
        if collateral_value and collateral_value > 0:
            base_score += 10

        return min(max(base_score, 0), 100)

    async def submit_loan_application(self, application_id: str) -> Dict[str, Any]:
        """
        Submit a loan application for review.

        Args:
            application_id: Application identifier

        Returns:
            Submission result
        """
        if application_id not in self.loan_applications:
            return {"success": False, "error": "Application not found"}

        application = self.loan_applications[application_id]

        if application.status != LoanStatus.DRAFT:
            return {
                "success": False,
                "error": f"Application already in status: {application.status.value}",
            }

        # Check if all required documents are provided
        loan_type = application.loan_type.value
        if loan_type in self.loan_policies:
            required_docs = self.loan_policies[loan_type]["document_requirements"]
            missing_docs = [doc for doc in required_docs if doc not in application.documents]

            if missing_docs:
                return {
                    "success": False,
                    "error": f"Missing required documents: {', '.join(missing_docs)}",
                    "missing_documents": missing_docs,
                }

        # Update status
        application.status = LoanStatus.SUBMITTED
        application.submitted_at = datetime.now(timezone.utc)
        application.updated_at = datetime.now(timezone.utc)

        logger.info(f"Submitted loan application {application_id}")

        return {
            "success": True,
            "application_id": application_id,
            "status": application.status.value,
            "submitted_at": application.submitted_at.isoformat(),
            "estimated_review_time": "3-5 business days",
        }

    async def review_loan_application(
        self, application_id: str, reviewer_id: str, notes: str = ""
    ) -> Dict[str, Any]:
        """
        Review a submitted loan application.

        Args:
            application_id: Application identifier
            reviewer_id: Reviewer identifier
            notes: Review notes

        Returns:
            Review result
        """
        if application_id not in self.loan_applications:
            return {"success": False, "error": "Application not found"}

        application = self.loan_applications[application_id]

        if application.status != LoanStatus.SUBMITTED:
            return {
                "success": False,
                "error": f"Application not in submitted status: {application.status.value}",
            }

        # Update status
        application.status = LoanStatus.UNDER_REVIEW
        application.reviewed_at = datetime.now(timezone.utc)
        application.updated_at = datetime.now(timezone.utc)

        # Add review notes
        application.officer_notes.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "reviewer": reviewer_id,
                "action": "review_started",
                "notes": notes,
            }
        )

        # Perform underwriting analysis
        underwriting_result = await self._perform_underwriting(application)

        # Determine approval decision
        decision = await self._make_approval_decision(application, underwriting_result)

        # Update application based on decision
        if decision["decision"] == "approve":
            # Generate loan offer
            offer_result = await self._generate_loan_offer(application, underwriting_result)

            if offer_result["success"]:
                application.status = LoanStatus.APPROVED
                application.approved_at = datetime.now(timezone.utc)
                application.interest_rate = offer_result["interest_rate"]
                application.monthly_payment = offer_result["monthly_payment"]
                application.total_interest = offer_result["total_interest"]
                application.total_repayment = offer_result["total_repayment"]

                # Add approval note
                application.officer_notes.append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "reviewer": reviewer_id,
                        "action": "approved",
                        "notes": f"Application approved. {decision['reason']}",
                        "offer_id": offer_result["offer_id"],
                    }
                )

                logger.info(f"Loan application {application_id} approved")

                return {
                    "success": True,
                    "application_id": application_id,
                    "status": application.status.value,
                    "decision": "approved",
                    "offer_id": offer_result["offer_id"],
                    "approved_amount": float(offer_result["approved_amount"]),
                    "interest_rate": float(offer_result["interest_rate"]),
                    "monthly_payment": float(offer_result["monthly_payment"]),
                    "review_notes": notes,
                    "underwriting_result": underwriting_result,
                }
            else:
                # Approval failed during offer generation
                application.status = LoanStatus.REJECTED
                application.rejected_reason = "Offer generation failed"

                application.officer_notes.append(
                    {
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "reviewer": reviewer_id,
                        "action": "rejected",
                        "notes": f"Application rejected: Offer generation failed. {offer_result.get('error')}",
                    }
                )

                return {
                    "success": False,
                    "error": f"Offer generation failed: {offer_result.get('error')}",
                    "application_id": application_id,
                    "status": application.status.value,
                }

        else:
            # Reject application
            application.status = LoanStatus.REJECTED
            application.rejected_reason = decision["reason"]

            application.officer_notes.append(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "reviewer": reviewer_id,
                    "action": "rejected",
                    "notes": f"Application rejected: {decision['reason']}",
                }
            )

            logger.info(f"Loan application {application_id} rejected: {decision['reason']}")

            return {
                "success": False,
                "error": f"Application rejected: {decision['reason']}",
                "application_id": application_id,
                "status": application.status.value,
                "rejection_reason": decision["reason"],
                "underwriting_result": underwriting_result,
            }

    async def _perform_underwriting(self, application: LoanApplication) -> Dict[str, Any]:
        """Perform underwriting analysis."""
        # Calculate risk score
        risk_score = await self._calculate_risk_score(
            application.credit_score,
            application.debt_to_income_ratio,
            application.employment_duration,
            application.collateral_value,
        )

        # Determine credit tier
        credit_tier = self._get_credit_tier(application.credit_score)

        # Calculate loan to value ratio if collateral exists
        ltv_ratio = None
        if application.collateral_value and application.collateral_value > 0:
            ltv_ratio = float(application.requested_amount / application.collateral_value)

        # Calculate payment to income ratio
        monthly_income = application.income / 12
        # Estimate monthly payment for analysis
        estimated_rate = self._get_interest_rate(application.loan_type, credit_tier)
        estimated_payment = self._calculate_monthly_payment(
            application.requested_amount, estimated_rate, application.term
        )
        payment_to_income = float(estimated_payment / monthly_income)

        return {
            "risk_score": risk_score,
            "credit_tier": credit_tier.value,
            "loan_to_value_ratio": ltv_ratio,
            "payment_to_income_ratio": payment_to_income,
            "debt_to_income_ratio": float(application.debt_to_income_ratio),
            "employment_stability_score": min(
                application.employment_duration / 12, 10
            ),  # 0-10 scale
            "estimated_interest_rate": float(estimated_rate),
            "estimated_monthly_payment": float(estimated_payment),
            "underwriting_timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _get_credit_tier(self, credit_score: int) -> CreditScoreTier:
        """Get credit tier based on credit score."""
        if credit_score >= 800:
            return CreditScoreTier.EXCELLENT
        elif credit_score >= 740:
            return CreditScoreTier.VERY_GOOD
        elif credit_score >= 670:
            return CreditScoreTier.GOOD
        elif credit_score >= 580:
            return CreditScoreTier.FAIR
        else:
            return CreditScoreTier.POOR

    def _get_interest_rate(self, loan_type: LoanType, credit_tier: CreditScoreTier) -> Decimal:
        """Get interest rate based on loan type and credit tier."""
        loan_type_str = loan_type.value
        credit_tier_str = credit_tier.value

        if (
            loan_type_str in self.interest_rate_matrix
            and credit_tier_str in self.interest_rate_matrix[loan_type_str]
        ):
            return self.interest_rate_matrix[loan_type_str][credit_tier_str]

        # Default rate if not found
        return Decimal("0.0999")  # 9.99%

    def _calculate_monthly_payment(
        self, principal: Decimal, annual_rate: Decimal, term_months: int
    ) -> Decimal:
        """Calculate monthly loan payment."""
        if term_months <= 0:
            return principal

        monthly_rate = annual_rate / 12
        if monthly_rate == 0:
            return principal / term_months

        # P * r * (1 + r)^n / ((1 + r)^n - 1)
        one_plus_r = 1 + monthly_rate
        numerator = principal * monthly_rate * (one_plus_r**term_months)
        denominator = (one_plus_r**term_months) - 1

        return numerator / denominator

    async def _make_approval_decision(
        self, application: LoanApplication, underwriting_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Make approval decision for loan application."""
        risk_score = underwriting_result["risk_score"]
        credit_tier = underwriting_result["credit_tier"]
        dti_ratio = underwriting_result["debt_to_income_ratio"]
        pti_ratio = underwriting_result["payment_to_income_ratio"]

        # Decision criteria
        criteria = []

        # Risk score criteria
        if risk_score >= 70:
            criteria.append(("low_risk", 1.0))
        elif risk_score >= 50:
            criteria.append(("medium_risk", 0.7))
        else:
            criteria.append(("high_risk", 0.3))

        # Credit tier criteria
        if credit_tier in ["excellent", "very_good"]:
            criteria.append(("excellent_credit", 1.0))
        elif credit_tier == "good":
            criteria.append(("good_credit", 0.8))
        elif credit_tier == "fair":
            criteria.append(("fair_credit", 0.6))
        else:
            criteria.append(("poor_credit", 0.4))

        # Debt to income criteria
        if dti_ratio <= 0.35:
            criteria.append(("low_dti", 1.0))
        elif dti_ratio <= 0.43:
            criteria.append(("acceptable_dti", 0.7))
        else:
            criteria.append(("high_dti", 0.4))

        # Payment to income criteria
        if pti_ratio <= 0.28:
            criteria.append(("low_pti", 1.0))
        elif pti_ratio <= 0.36:
            criteria.append(("acceptable_pti", 0.7))
        else:
            criteria.append(("high_pti", 0.4))

        # Calculate approval score
        total_weight = sum(weight for _, weight in criteria)
        if total_weight == 0:
            approval_score = 0
        else:
            approval_score = sum(weight for _, weight in criteria) / len(criteria)

        # Make decision
        if approval_score >= 0.7:
            decision = "approve"
            reason = "Application meets all approval criteria"
        elif approval_score >= 0.5:
            decision = "approve_with_conditions"
            reason = "Application approved with conditions"
        else:
            decision = "reject"
            reason = "Application does not meet minimum approval criteria"

        return {
            "decision": decision,
            "reason": reason,
            "approval_score": approval_score,
            "criteria_evaluated": criteria,
            "risk_score": risk_score,
        }

    async def _generate_loan_offer(
        self, application: LoanApplication, underwriting_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate loan offer for approved application."""
        # Get interest rate
        credit_tier = CreditScoreTier(underwriting_result["credit_tier"])
        interest_rate = self._get_interest_rate(application.loan_type, credit_tier)

        # Calculate loan amount (may be reduced based on risk)
        approved_amount = application.requested_amount

        # Apply risk-based amount reduction
        if underwriting_result["risk_score"] < 60:
            # Reduce amount by 20% for higher risk
            approved_amount = approved_amount * Decimal("0.8")

        # Calculate term in months
        if application.term_unit == LoanTermUnit.YEARS:
            term_months = application.term * 12
        else:
            term_months = application.term

        # Calculate monthly payment
        monthly_payment = self._calculate_monthly_payment(
            approved_amount, interest_rate, term_months
        )

        # Calculate total interest
        total_interest = (monthly_payment * term_months) - approved_amount

        # Calculate total repayment
        total_repayment = monthly_payment * term_months

        # Calculate APR (including fees)
        origination_fee = approved_amount * Decimal("0.02")  # 2% origination fee
        apr = self._calculate_apr(approved_amount, monthly_payment, term_months, origination_fee)

        # Generate offer ID
        offer_id = f"OFFER{application.application_id.replace('APP', '')}"

        # Create offer
        offer = LoanOffer(
            offer_id=offer_id,
            application_id=application.application_id,
            customer_id=application.customer_id,
            approved_amount=approved_amount,
            interest_rate=interest_rate,
            term=application.term,
            term_unit=application.term_unit,
            monthly_payment=monthly_payment,
            total_interest=total_interest,
            total_repayment=total_repayment,
            origination_fee=origination_fee,
            annual_percentage_rate=apr,
            expiration_date=datetime.utcnow() + timedelta(days=30),
            conditions=[
                "Accept offer within 30 days",
                "Provide final documentation",
                "Sign loan agreement",
            ],
        )

        self.loan_offers[offer_id] = offer

        return {
            "success": True,
            "offer_id": offer_id,
            "approved_amount": float(approved_amount),
            "interest_rate": float(interest_rate),
            "monthly_payment": float(monthly_payment),
            "total_interest": float(total_interest),
            "total_repayment": float(total_repayment),
            "origination_fee": float(origination_fee),
            "apr": float(apr),
        }

    def _calculate_apr(
        self, loan_amount: Decimal, monthly_payment: Decimal, term_months: int, fees: Decimal
    ) -> Decimal:
        """Calculate Annual Percentage Rate."""
        # Simplified APR calculation
        # In production, this would use more accurate formula
        total_payments = monthly_payment * term_months
        total_cost = total_payments + fees - loan_amount
        apr = (total_cost / loan_amount) * (12 / term_months)  # Approximate

        return apr

    async def accept_loan_offer(self, offer_id: str) -> Dict[str, Any]:
        """
        Accept a loan offer.

        Args:
            offer_id: Offer identifier

        Returns:
            Acceptance result
        """
        if offer_id not in self.loan_offers:
            return {"success": False, "error": "Offer not found"}

        offer = self.loan_offers[offer_id]

        # Check if offer is expired
        if datetime.utcnow() > offer.expiration_date:
            return {
                "success": False,
                "error": "Loan offer has expired",
                "expiration_date": offer.expiration_date.isoformat(),
            }

        # Check if application exists
        if offer.application_id not in self.loan_applications:
            return {"success": False, "error": "Application not found"}

        application = self.loan_applications[offer.application_id]

        # Update application status
        application.status = LoanStatus.ACCEPTED
        application.updated_at = datetime.utcnow()

        # Create loan account
        loan_id = f"LOAN{offer_id.replace('OFFER', '')}"

        loan_details = {
            "loan_id": loan_id,
            "customer_id": offer.customer_id,
            "application_id": offer.application_id,
            "offer_id": offer_id,
            "loan_type": application.loan_type.value,
            "principal_amount": float(offer.approved_amount),
            "interest_rate": float(offer.interest_rate),
            "term_months": (
                offer.term if offer.term_unit == LoanTermUnit.MONTHS else offer.term * 12
            ),
            "monthly_payment": float(offer.monthly_payment),
            "origination_fee": float(offer.origination_fee),
            "apr": float(offer.annual_percentage_rate),
            "disbursement_date": None,
            "maturity_date": None,
            "current_balance": float(offer.approved_amount),
            "total_paid": 0.0,
            "last_payment_date": None,
            "next_payment_date": None,
            "status": "accepted",
            "created_at": datetime.utcnow().isoformat(),
        }

        self.active_loans[loan_id] = loan_details

        logger.info(f"Loan offer {offer_id} accepted, loan {loan_id} created")

        return {
            "success": True,
            "offer_id": offer_id,
            "loan_id": loan_id,
            "status": "accepted",
            "next_steps": ["Sign loan documents", "Schedule disbursement"],
            "loan_details": loan_details,
        }

    async def disburse_loan(
        self,
        loan_id: str,
        disbursement_method: str,
        account_number: Optional[str] = None,
        routing_number: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Disburse loan funds.

        Args:
            loan_id: Loan identifier
            disbursement_method: Disbursement method
            account_number: Account number for transfer
            routing_number: Routing number for transfer

        Returns:
            Disbursement result
        """
        if loan_id not in self.active_loans:
            return {"success": False, "error": "Loan not found"}

        loan = self.active_loans[loan_id]

        if loan["status"] != "accepted":
            return {"success": False, "error": f"Loan not in accepted status: {loan['status']}"}

        # Generate disbursement ID
        disbursement_id = f"DISP{datetime.now(timezone.utc).strftime('%Y%m%d')}_{loan_id}"

        # Calculate net disbursement amount (principal - fees)
        net_amount = Decimal(str(loan["principal_amount"])) - Decimal(str(loan["origination_fee"]))

        # Create disbursement record
        disbursement = LoanDisbursement(
            disbursement_id=disbursement_id,
            loan_id=loan_id,
            amount=net_amount,
            disbursement_date=datetime.now(timezone.utc),
            method=disbursement_method,
            account_number=account_number,
            routing_number=routing_number,
            reference=f"LOAN-DISB-{loan_id}",
        )

        # Update loan status
        loan["status"] = "active"
        loan["disbursement_date"] = datetime.now(timezone.utc).isoformat()

        # Calculate maturity date
        term_months = loan["term_months"]
        maturity_date = datetime.now(timezone.utc) + timedelta(days=term_months * 30)  # Approximate
        loan["maturity_date"] = maturity_date.isoformat()

        # Calculate next payment date (first payment in 30 days)
        next_payment_date = datetime.now(timezone.utc) + timedelta(days=30)
        loan["next_payment_date"] = next_payment_date.isoformat()

        logger.info(f"Loan {loan_id} disbursed, net amount: {net_amount}")

        return {
            "success": True,
            "loan_id": loan_id,
            "disbursement_id": disbursement_id,
            "net_amount": float(net_amount),
            "disbursement_date": disbursement.disbursement_date.isoformat(),
            "method": disbursement_method,
            "reference": disbursement.reference,
            "next_payment_date": loan["next_payment_date"],
            "maturity_date": loan["maturity_date"],
        }

    async def process_loan_payment(
        self,
        loan_id: str,
        amount: Decimal,
        payment_method: str,
        payment_date: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Process loan payment.

        Args:
            loan_id: Loan identifier
            amount: Payment amount
            payment_method: Payment method
            payment_date: Payment date

        Returns:
            Payment processing result
        """
        if loan_id not in self.active_loans:
            return {"success": False, "error": "Loan not found"}

        loan = self.active_loans[loan_id]

        if loan["status"] != "active":
            return {"success": False, "error": f"Loan not in active status: {loan['status']}"}

        # Check if payment is at least minimum
        minimum_payment = Decimal(str(loan["monthly_payment"]))
        if amount < minimum_payment:
            return {
                "success": False,
                "error": f"Payment amount ${amount} less than minimum payment ${minimum_payment}",
            }

        # Calculate interest and principal portions
        current_balance = Decimal(str(loan["current_balance"]))
        monthly_interest_rate = Decimal(str(loan["interest_rate"])) / 12

        interest_amount = current_balance * monthly_interest_rate
        principal_amount = amount - interest_amount

        # Update loan balance
        new_balance = current_balance - principal_amount

        # Generate payment ID
        payment_id = f"PAY{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"

        # Record payment
        payment_date = payment_date or datetime.now(timezone.utc)
        payment = LoanPayment(
            payment_id=payment_id,
            loan_id=loan_id,
            amount=amount,
            payment_date=payment_date,
            principal_amount=principal_amount,
            interest_amount=interest_amount,
            remaining_balance=new_balance,
            payment_method=payment_method,
            reference=f"PAYMENT-{payment_id}",
        )

        self.loan_payments[loan_id].append(payment)

        # Update loan status
        loan["current_balance"] = float(new_balance)
        loan["total_paid"] = loan["total_paid"] + float(amount)
        loan["last_payment_date"] = payment_date.isoformat()

        # Calculate next payment date (30 days from payment date)
        next_payment_date = payment_date + timedelta(days=30)
        loan["next_payment_date"] = next_payment_date.isoformat()

        # Check if loan is paid off
        if new_balance <= 0:
            loan["status"] = "paid_off"
            loan["next_payment_date"] = None

        logger.info(f"Loan payment processed for {loan_id}: ${amount}")

        return {
            "success": True,
            "payment_id": payment_id,
            "loan_id": loan_id,
            "amount_paid": float(amount),
            "principal": float(principal_amount),
            "interest": float(interest_amount),
            "new_balance": float(new_balance),
            "next_payment_date": loan["next_payment_date"],
            "payment_date": payment_date.isoformat(),
            "reference": payment.reference,
        }

    async def get_loan_status(self, loan_id: str) -> Dict[str, Any]:
        """
        Get loan status and details.

        Args:
            loan_id: Loan identifier

        Returns:
            Loan status
        """
        if loan_id not in self.active_loans:
            return {"success": False, "error": "Loan not found"}

        loan = self.active_loans[loan_id]

        # Get payment history
        payment_history = [
            {
                "payment_id": p.payment_id,
                "payment_date": p.payment_date.isoformat(),
                "amount": float(p.amount),
                "principal": float(p.principal_amount),
                "interest": float(p.interest_amount),
                "remaining_balance": float(p.remaining_balance),
            }
            for p in self.loan_payments.get(loan_id, [])
        ]

        # Calculate payment statistics
        total_payments = len(payment_history)
        total_paid = sum(p["amount"] for p in payment_history)

        return {
            "success": True,
            "loan_id": loan_id,
            "status": loan["status"],
            "current_balance": loan["current_balance"],
            "original_principal": loan["principal_amount"],
            "interest_rate": loan["interest_rate"],
            "monthly_payment": loan["monthly_payment"],
            "next_payment_date": loan["next_payment_date"],
            "maturity_date": loan["maturity_date"],
            "total_paid": loan["total_paid"],
            "payment_history": payment_history,
            "total_payments": total_payments,
            "total_amount_paid": total_paid,
            "remaining_term_months": self._calculate_remaining_term(loan),
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    def _calculate_remaining_term(self, loan: Dict[str, Any]) -> int:
        """Calculate remaining term in months."""
        if loan["status"] == "paid_off":
            return 0

        if not loan.get("maturity_date"):
            return loan["term_months"]

        try:
            maturity_date = datetime.fromisoformat(loan["maturity_date"].replace("Z", "+00:00"))
            remaining_days = (maturity_date - datetime.utcnow()).days
            return max(0, remaining_days // 30)  # Approximate months
        except:
            return loan["term_months"]

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process loan-related requests.

        Args:
            message: AgentMessage with loan request

        Returns:
            AgentResponse with loan results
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

            if action == "create_application":
                required_fields = [
                    "customer_id",
                    "loan_type",
                    "requested_amount",
                    "purpose",
                    "term",
                    "income",
                    "employment_status",
                    "employment_duration",
                    "credit_score",
                    "debt_to_income_ratio",
                ]
                missing_fields = [f for f in required_fields if f not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                # Parse loan type
                try:
                    loan_type = LoanType(content["loan_type"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid loan type: {content['loan_type']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                # Parse term unit
                term_unit = LoanTermUnit.MONTHS
                if "term_unit" in content:
                    try:
                        term_unit = LoanTermUnit(content["term_unit"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid term unit: {content['term_unit']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.utcnow() - start_time).total_seconds(),
                        )

                # Parse amounts
                try:
                    requested_amount = Decimal(str(content["requested_amount"]))
                    income = Decimal(str(content["income"]))
                    debt_to_income_ratio = Decimal(str(content["debt_to_income_ratio"]))
                except:
                    return AgentResponse(
                        success=False,
                        error="Invalid numeric format for amount, income, or DTI ratio",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                # Parse optional amounts
                collateral_value = None
                if "collateral_value" in content and content["collateral_value"]:
                    try:
                        collateral_value = Decimal(str(content["collateral_value"]))
                    except:
                        return AgentResponse(
                            success=False,
                            error="Invalid collateral value format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.utcnow() - start_time).total_seconds(),
                        )

                result = await self.create_loan_application(
                    customer_id=content["customer_id"],
                    loan_type=loan_type,
                    requested_amount=requested_amount,
                    purpose=content["purpose"],
                    term=content["term"],
                    term_unit=term_unit,
                    income=income,
                    employment_status=content["employment_status"],
                    employment_duration=content["employment_duration"],
                    credit_score=content["credit_score"],
                    debt_to_income_ratio=debt_to_income_ratio,
                    collateral_value=collateral_value,
                    collateral_description=content.get("collateral_description"),
                    documents=content.get("documents"),
                )

            elif action == "submit_application":
                application_id = content.get("application_id")

                if not application_id:
                    return AgentResponse(
                        success=False,
                        error="application_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.submit_loan_application(application_id)

            elif action == "review_application":
                application_id = content.get("application_id")
                reviewer_id = content.get("reviewer_id")
                notes = content.get("notes", "")

                if not all([application_id, reviewer_id]):
                    return AgentResponse(
                        success=False,
                        error="application_id and reviewer_id are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.review_loan_application(application_id, reviewer_id, notes)

            elif action == "accept_offer":
                offer_id = content.get("offer_id")

                if not offer_id:
                    return AgentResponse(
                        success=False,
                        error="offer_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.accept_loan_offer(offer_id)

            elif action == "disburse_loan":
                loan_id = content.get("loan_id")
                disbursement_method = content.get("disbursement_method", "ach_transfer")
                account_number = content.get("account_number")
                routing_number = content.get("routing_number")

                if not loan_id:
                    return AgentResponse(
                        success=False,
                        error="loan_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.disburse_loan(
                    loan_id, disbursement_method, account_number, routing_number
                )

            elif action == "make_payment":
                loan_id = content.get("loan_id")
                amount_str = content.get("amount")
                payment_method = content.get("payment_method", "bank_transfer")
                payment_date_str = content.get("payment_date")

                if not all([loan_id, amount_str]):
                    return AgentResponse(
                        success=False,
                        error="loan_id and amount are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                try:
                    amount = Decimal(str(amount_str))
                except:
                    return AgentResponse(
                        success=False,
                        error="Invalid amount format",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                payment_date = None
                if payment_date_str:
                    try:
                        payment_date = datetime.fromisoformat(
                            payment_date_str.replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid payment_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.utcnow() - start_time).total_seconds(),
                        )

                result = await self.process_loan_payment(
                    loan_id, amount, payment_method, payment_date
                )

            elif action == "get_loan_status":
                loan_id = content.get("loan_id")

                if not loan_id:
                    return AgentResponse(
                        success=False,
                        error="loan_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.get_loan_status(loan_id)

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: create_application, submit_application, review_application, accept_offer, disburse_loan, make_payment, get_loan_status",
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
                    next_actions=["retry", "contact_loan_officer"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_loan_stats(self) -> Dict[str, Any]:
        """Get loan agent statistics."""
        total_applications = len(self.loan_applications)
        total_offers = len(self.loan_offers)
        total_loans = len(self.active_loans)

        # Application status distribution
        app_status_counts = defaultdict(int)
        for app in self.loan_applications.values():
            app_status_counts[app.status.value] += 1

        # Loan type distribution
        loan_type_counts = defaultdict(int)
        for app in self.loan_applications.values():
            loan_type_counts[app.loan_type.value] += 1

        # Active loan status
        active_loan_status = defaultdict(int)
        for loan in self.active_loans.values():
            active_loan_status[loan["status"]] += 1

        # Calculate total loan portfolio
        total_portfolio = sum(loan["current_balance"] for loan in self.active_loans.values())
        total_originated = sum(loan["principal_amount"] for loan in self.active_loans.values())

        # Calculate approval rate
        approved_applications = sum(
            1 for app in self.loan_applications.values() if app.status == LoanStatus.APPROVED
        )
        submitted_applications = sum(
            1 for app in self.loan_applications.values() if app.status != LoanStatus.DRAFT
        )

        approval_rate = (
            approved_applications / submitted_applications if submitted_applications > 0 else 0
        )

        # Calculate average loan amount
        avg_loan_amount = total_originated / total_loans if total_loans > 0 else 0

        return {
            "total_applications": total_applications,
            "total_offers": total_offers,
            "total_loans": total_loans,
            "application_status_distribution": dict(app_status_counts),
            "loan_type_distribution": dict(loan_type_counts),
            "active_loan_status": dict(active_loan_status),
            "total_portfolio_value": float(total_portfolio),
            "total_originated_value": float(total_originated),
            "approval_rate": round(approval_rate * 100, 2),
            "average_loan_amount": float(avg_loan_amount),
            "average_interest_rate": (
                round(
                    sum(loan["interest_rate"] for loan in self.active_loans.values()) / total_loans,
                    4,
                )
                if total_loans > 0
                else 0
            ),
        }
