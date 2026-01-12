# KYC agent
"""
KYC (Know Your Customer) Agent - Handles customer identification and verification.
"""
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
import re
from dataclasses import dataclass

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


class KYCStatus(Enum):
    """KYC verification status."""

    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    PENDING_VERIFICATION = "pending_verification"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class DocumentType(Enum):
    """Supported document types for KYC."""

    PASSPORT = "passport"
    DRIVERS_LICENSE = "drivers_license"
    NATIONAL_ID = "national_id"
    RESIDENCE_PERMIT = "residence_permit"
    UTILITY_BILL = "utility_bill"
    BANK_STATEMENT = "bank_statement"
    TAX_DOCUMENT = "tax_document"


class VerificationMethod(Enum):
    """KYC verification methods."""

    DOCUMENT_VERIFICATION = "document_verification"
    BIOMETRIC_VERIFICATION = "biometric_verification"
    VIDEO_VERIFICATION = "video_verification"
    KNOWLEDGE_BASED_AUTH = "knowledge_based_auth"
    SOCIAL_MEDIA_VERIFICATION = "social_media_verification"


@dataclass
class CustomerProfile:
    """Customer profile for KYC."""

    customer_id: str
    first_name: str
    last_name: str
    date_of_birth: datetime
    nationality: str
    residency_country: str
    address: Dict[str, str]
    contact_info: Dict[str, str]
    occupation: str
    source_of_funds: str
    risk_category: str = "medium"
    kyc_status: KYCStatus = KYCStatus.NOT_STARTED
    verification_methods: List[VerificationMethod] = None
    documents: Dict[DocumentType, Dict[str, Any]] = None
    verification_date: Optional[datetime] = None
    next_review_date: Optional[datetime] = None
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)

    def __post_init__(self):
        if self.verification_methods is None:
            self.verification_methods = []
        if self.documents is None:
            self.documents = {}


class SanctionCheckResult(BaseModel):
    """Sanction list check result."""

    is_sanctioned: bool = False
    match_score: float = 0.0
    matched_lists: List[str] = []
    matched_names: List[str] = []
    reason: Optional[str] = None
    checked_at: datetime = datetime.now(timezone.utc)


class PEPCheckResult(BaseModel):
    """Politically Exposed Person check result."""

    is_pep: bool = False
    pep_level: Optional[str] = None  # domestic, foreign, international
    positions: List[Dict[str, str]] = []
    immediate_family: bool = False
    close_associates: bool = False
    checked_at: datetime = datetime.now(timezone.utc)


class KYCAgent(RAGAgent):
    """
    KYC Agent for customer identification and verification.

    Responsibilities:
    - Customer identity verification
    - Document validation and authentication
    - Sanction and PEP screening
    - Risk assessment and scoring
    - Ongoing customer due diligence
    - Regulatory compliance reporting
    """

    def __init__(
        self,
        agent_id: str = "kyc_agent_001",
        name: str = "KYC Verification System",
        description: str = "Handles customer identification, verification, and compliance checks",
        **kwargs,
    ):
        """
        Initialize KYC Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for regulatory documents and policies
        rag_config = RAGConfig(
            retrieval_top_k=4,
            similarity_threshold=0.85,
            max_context_length=3500,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.KYC,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            rag_config=rag_config,
            knowledge_base_name="kyc_regulations_policies",
            **kwargs,
        )

        # Customer profiles storage
        self.customer_profiles: Dict[str, CustomerProfile] = {}

        # Document validation rules
        self.document_rules = self._initialize_document_rules()

        # Risk assessment criteria
        self.risk_criteria = self._initialize_risk_criteria()

        # Verification requirements by risk level
        self.verification_requirements = {
            "low": [VerificationMethod.DOCUMENT_VERIFICATION],
            "medium": [
                VerificationMethod.DOCUMENT_VERIFICATION,
                VerificationMethod.KNOWLEDGE_BASED_AUTH,
            ],
            "high": [
                VerificationMethod.DOCUMENT_VERIFICATION,
                VerificationMethod.BIOMETRIC_VERIFICATION,
                VerificationMethod.VIDEO_VERIFICATION,
            ],
        }

        # Initialize with sample data
        self._initialize_sample_data()

    def _initialize_document_rules(self) -> Dict[str, Dict[str, Any]]:
        """Initialize document validation rules."""
        return {
            DocumentType.PASSPORT.value: {
                "required_fields": [
                    "document_number",
                    "expiry_date",
                    "nationality",
                    "date_of_birth",
                ],
                "expiry_days_before": 180,  # Must not expire within 180 days
                "minimum_age": 18,
                "validation_patterns": {"document_number": r"^[A-Z0-9]{6,12}$"},
            },
            DocumentType.DRIVERS_LICENSE.value: {
                "required_fields": ["license_number", "expiry_date", "state", "date_of_birth"],
                "expiry_days_before": 30,
                "minimum_age": 18,
                "validation_patterns": {"license_number": r"^[A-Z0-9]{5,15}$"},
            },
            DocumentType.NATIONAL_ID.value: {
                "required_fields": ["id_number", "expiry_date", "country", "date_of_birth"],
                "expiry_days_before": 180,
                "minimum_age": 18,
                "validation_patterns": {"id_number": r"^[A-Z0-9]{8,20}$"},
            },
            DocumentType.UTILITY_BILL.value: {
                "required_fields": ["issue_date", "address", "utility_type"],
                "maximum_age_days": 90,  # Must be less than 90 days old
                "address_match_required": True,
            },
        }

    def _initialize_risk_criteria(self) -> Dict[str, List[Dict[str, Any]]]:
        """Initialize risk assessment criteria."""
        return {
            "high_risk_factors": [
                {"field": "nationality", "values": ["high_risk_countries"], "score": 30},
                {
                    "field": "occupation",
                    "values": ["cash_intensive", "gambling", "cryptocurrency"],
                    "score": 25,
                },
                {
                    "field": "source_of_funds",
                    "values": ["inheritance", "gift", "crypto_trading"],
                    "score": 20,
                },
                {
                    "field": "transaction_pattern",
                    "values": ["high_value", "frequent_international"],
                    "score": 25,
                },
            ],
            "medium_risk_factors": [
                {"field": "age", "condition": "<25", "score": 10},
                {"field": "residency_duration", "condition": "<2", "score": 15},
                {"field": "occupation", "values": ["self_employed", "consultant"], "score": 10},
            ],
            "low_risk_factors": [
                {"field": "age", "condition": ">60", "score": -5},  # Negative score reduces risk
                {"field": "residency_duration", "condition": ">10", "score": -10},
                {
                    "field": "employment_type",
                    "values": ["government", "education", "healthcare"],
                    "score": -5,
                },
            ],
        }

    def _initialize_sample_data(self):
        """Initialize sample customer profiles."""
        sample_profile = CustomerProfile(
            customer_id="cust_001",
            first_name="John",
            last_name="Doe",
            date_of_birth=datetime(1985, 6, 15),
            nationality="US",
            residency_country="US",
            address={
                "street": "123 Main St",
                "city": "New York",
                "state": "NY",
                "postal_code": "10001",
                "country": "US",
            },
            contact_info={"email": "john.doe@email.com", "phone": "+1-555-0123"},
            occupation="Software Engineer",
            source_of_funds="Employment",
            risk_category="medium",
            kyc_status=KYCStatus.VERIFIED,
            verification_methods=[VerificationMethod.DOCUMENT_VERIFICATION],
            verification_date=datetime.now(timezone.utc) - timedelta(days=180),
            next_review_date=datetime.now(timezone.utc) + timedelta(days=180),
        )

        self.customer_profiles["cust_001"] = sample_profile

    async def initiate_kyc_process(
        self,
        customer_id: str,
        customer_data: Dict[str, Any],
        initial_documents: Dict[str, Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Initiate KYC process for a new customer.

        Args:
            customer_id: Customer identifier
            customer_data: Customer personal information
            initial_documents: Initial documents provided

        Returns:
            KYC initiation result
        """
        # Check if customer already exists
        if customer_id in self.customer_profiles:
            profile = self.customer_profiles[customer_id]
            return {
                "success": False,
                "error": f"Customer {customer_id} already exists with status: {profile.kyc_status.value}",
                "existing_status": profile.kyc_status.value,
            }

        # Validate customer data
        validation_result = self._validate_customer_data(customer_data)
        if not validation_result["valid"]:
            return {
                "success": False,
                "error": f"Customer data validation failed: {validation_result['errors']}",
            }

        # Create customer profile
        profile = self._create_customer_profile(customer_id, customer_data)

        # Validate and store documents
        document_results = await self._validate_documents(initial_documents, profile)

        # Calculate initial risk score
        risk_score, risk_category = await self._calculate_risk_score(profile, document_results)
        profile.risk_category = risk_category

        # Determine verification requirements
        verification_required = self.verification_requirements.get(risk_category, [])
        profile.verification_methods = verification_required

        # Update profile status
        if document_results["all_valid"]:
            profile.kyc_status = KYCStatus.PENDING_VERIFICATION
        else:
            profile.kyc_status = KYCStatus.IN_PROGRESS

        # Store profile
        self.customer_profiles[customer_id] = profile

        logger.info(f"KYC process initiated for customer {customer_id}")

        return {
            "success": True,
            "customer_id": customer_id,
            "kyc_status": profile.kyc_status.value,
            "risk_category": risk_category,
            "risk_score": risk_score,
            "documents_validated": document_results["valid_count"],
            "documents_invalid": document_results["invalid_count"],
            "verification_required": [v.value for v in verification_required],
            "next_steps": self._get_next_kyc_steps(profile.kyc_status, verification_required),
        }

    def _validate_customer_data(self, customer_data: Dict[str, Any]) -> Dict[str, Any]:
        """Validate customer personal information."""
        errors = []

        required_fields = [
            "first_name",
            "last_name",
            "date_of_birth",
            "nationality",
            "residency_country",
        ]
        for field in required_fields:
            if field not in customer_data or not customer_data[field]:
                errors.append(f"Missing required field: {field}")

        # Validate date of birth
        if "date_of_birth" in customer_data:
            try:
                dob = datetime.fromisoformat(customer_data["date_of_birth"].replace("Z", "+00:00"))
                age = (datetime.now(timezone.utc) - dob).days / 365.25
                if age < 18:
                    errors.append("Customer must be at least 18 years old")
            except ValueError:
                errors.append("Invalid date_of_birth format. Use ISO format")

        # Validate email if provided
        if "email" in customer_data and customer_data["email"]:
            email_pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
            if not re.match(email_pattern, customer_data["email"]):
                errors.append("Invalid email format")

        # Validate phone if provided
        if "phone" in customer_data and customer_data["phone"]:
            phone_pattern = r"^\+?[1-9]\d{1,14}$"
            if not re.match(phone_pattern, customer_data["phone"]):
                errors.append("Invalid phone number format")

        return {"valid": len(errors) == 0, "errors": errors}

    def _create_customer_profile(
        self, customer_id: str, customer_data: Dict[str, Any]
    ) -> CustomerProfile:
        """Create customer profile from data."""
        # Parse date of birth
        dob = datetime.fromisoformat(customer_data["date_of_birth"].replace("Z", "+00:00"))

        # Extract address
        address = customer_data.get("address", {})

        # Extract contact info
        contact_info = {
            "email": customer_data.get("email", ""),
            "phone": customer_data.get("phone", ""),
        }

        return CustomerProfile(
            customer_id=customer_id,
            first_name=customer_data["first_name"],
            last_name=customer_data["last_name"],
            date_of_birth=dob,
            nationality=customer_data["nationality"],
            residency_country=customer_data["residency_country"],
            address=address,
            contact_info=contact_info,
            occupation=customer_data.get("occupation", ""),
            source_of_funds=customer_data.get("source_of_funds", ""),
        )

    async def _validate_documents(
        self, documents: Dict[str, Dict[str, Any]], profile: CustomerProfile
    ) -> Dict[str, Any]:
        """
        Validate provided documents.

        Args:
            documents: Dictionary of document type to document data
            profile: Customer profile

        Returns:
            Document validation results
        """
        results = {"valid_count": 0, "invalid_count": 0, "all_valid": True, "details": []}

        for doc_type_str, doc_data in documents.items():
            try:
                doc_type = DocumentType(doc_type_str)
                validation_result = await self._validate_document(doc_type, doc_data, profile)

                if validation_result["valid"]:
                    results["valid_count"] += 1
                    # Store validated document
                    profile.documents[doc_type] = {
                        **doc_data,
                        "validated_at": datetime.now(timezone.utc),
                        "validation_result": validation_result,
                    }
                else:
                    results["invalid_count"] += 1
                    results["all_valid"] = False

                results["details"].append(
                    {
                        "document_type": doc_type.value,
                        "valid": validation_result["valid"],
                        "errors": validation_result.get("errors", []),
                    }
                )

            except ValueError:
                results["invalid_count"] += 1
                results["all_valid"] = False
                results["details"].append(
                    {
                        "document_type": doc_type_str,
                        "valid": False,
                        "errors": [f"Invalid document type: {doc_type_str}"],
                    }
                )

        return results

    async def _validate_document(
        self, doc_type: DocumentType, doc_data: Dict[str, Any], profile: CustomerProfile
    ) -> Dict[str, Any]:
        """Validate a single document."""
        if doc_type.value not in self.document_rules:
            return {"valid": False, "errors": [f"No validation rules for {doc_type.value}"]}

        rules = self.document_rules[doc_type.value]
        errors = []

        # Check required fields
        for field in rules["required_fields"]:
            if field not in doc_data or not doc_data[field]:
                errors.append(f"Missing required field: {field}")

        # Check document number pattern
        if "validation_patterns" in rules:
            for field, pattern in rules["validation_patterns"].items():
                if field in doc_data and doc_data[field]:
                    if not re.match(pattern, str(doc_data[field])):
                        errors.append(f"Invalid format for {field}: {doc_data[field]}")

        # Check expiry date
        if "expiry_date" in doc_data and doc_data["expiry_date"]:
            try:
                expiry_date = datetime.fromisoformat(doc_data["expiry_date"].replace("Z", "+00:00"))
                days_until_expiry = (expiry_date - datetime.now(timezone.utc)).days

                if days_until_expiry < 0:
                    errors.append("Document has expired")
                elif (
                    "expiry_days_before" in rules
                    and days_until_expiry < rules["expiry_days_before"]
                ):
                    errors.append(
                        f"Document expires in {days_until_expiry} days (minimum {rules['expiry_days_before']} days required)"
                    )

            except ValueError:
                errors.append("Invalid expiry_date format")

        # Check date of birth match for ID documents
        if doc_type in [
            DocumentType.PASSPORT,
            DocumentType.DRIVERS_LICENSE,
            DocumentType.NATIONAL_ID,
        ]:
            if "date_of_birth" in doc_data and doc_data["date_of_birth"]:
                try:
                    doc_dob = datetime.fromisoformat(
                        doc_data["date_of_birth"].replace("Z", "+00:00")
                    )
                    if abs((doc_dob - profile.date_of_birth).days) > 1:
                        errors.append("Date of birth does not match customer profile")
                except ValueError:
                    errors.append("Invalid date_of_birth in document")

        # Check address match for utility bills
        if doc_type == DocumentType.UTILITY_BILL and "address_match_required" in rules:
            if "address" in doc_data:
                # Simple address matching (would be more sophisticated in production)
                doc_address = doc_data["address"].lower()
                profile_address = (
                    f"{profile.address.get('street', '')} {profile.address.get('city', '')}".lower()
                )

                if profile_address not in doc_address and doc_address not in profile_address:
                    errors.append("Address on utility bill does not match customer address")

        return {"valid": len(errors) == 0, "errors": errors}

    async def _calculate_risk_score(
        self, profile: CustomerProfile, document_results: Dict[str, Any]
    ) -> Tuple[int, str]:
        """Calculate risk score and category for customer."""
        risk_score = 50  # Start with medium risk

        # Apply risk factors
        for factor_type, factors in self.risk_criteria.items():
            for factor in factors:
                field = factor["field"]
                score = factor["score"]

                # Check if factor applies
                applies = False

                if "values" in factor:
                    # Check against list of values
                    field_value = getattr(profile, field, "").lower()
                    applies = any(value in field_value for value in factor["values"])

                elif "condition" in factor:
                    # Check condition
                    field_value = getattr(profile, field, 0)
                    condition = factor["condition"]

                    if condition.startswith("<"):
                        threshold = float(condition[1:])
                        applies = field_value < threshold
                    elif condition.startswith(">"):
                        threshold = float(condition[1:])
                        applies = field_value > threshold

                if applies:
                    risk_score += score

        # Adjust based on document validation
        if not document_results["all_valid"]:
            risk_score += 20

        # Determine risk category
        if risk_score >= 75:
            risk_category = "high"
        elif risk_score >= 40:
            risk_category = "medium"
        else:
            risk_category = "low"

        return min(max(risk_score, 0), 100), risk_category

    def _get_next_kyc_steps(
        self, status: KYCStatus, verification_methods: List[VerificationMethod]
    ) -> List[str]:
        """Get next steps in KYC process."""
        steps = []

        if status == KYCStatus.IN_PROGRESS:
            steps.append("Submit required documents")
            steps.append("Complete personal information")

        elif status == KYCStatus.PENDING_VERIFICATION:
            for method in verification_methods:
                if method == VerificationMethod.DOCUMENT_VERIFICATION:
                    steps.append("Document verification in progress")
                elif method == VerificationMethod.BIOMETRIC_VERIFICATION:
                    steps.append("Complete biometric verification")
                elif method == VerificationMethod.VIDEO_VERIFICATION:
                    steps.append("Schedule video verification")
                elif method == VerificationMethod.KNOWLEDGE_BASED_AUTH:
                    steps.append("Complete knowledge-based authentication")

        elif status == KYCStatus.VERIFIED:
            steps.append("KYC process completed")
            steps.append("Periodic review scheduled")

        return steps

    async def perform_sanction_check(self, customer_data: Dict[str, Any]) -> SanctionCheckResult:
        """
        Perform sanction list check against customer data.

        Args:
            customer_data: Customer information

        Returns:
            Sanction check result
        """
        # In production, this would integrate with external sanction list APIs
        # For demonstration, using simple pattern matching

        full_name = (
            f"{customer_data.get('first_name', '')} {customer_data.get('last_name', '')}".upper()
        )
        nationality = customer_data.get("nationality", "").upper()

        # Sample sanction list (in production, this would be from database/API)
        sanction_list = [
            {"name": "JOHN SMITH", "nationality": "US", "list": "OFAC"},
            {"name": "ALI KHAN", "nationality": "PK", "list": "UN"},
            {"name": "IVAN PETROV", "nationality": "RU", "list": "EU"},
        ]

        matches = []
        for entry in sanction_list:
            # Simple name matching (would use fuzzy matching in production)
            if entry["name"] in full_name or full_name in entry["name"]:
                match_score = 80.0  # Simplified score
                matches.append({"name": entry["name"], "list": entry["list"], "score": match_score})

        if matches:
            return SanctionCheckResult(
                is_sanctioned=True,
                match_score=max(m["score"] for m in matches),
                matched_lists=list(set(m["list"] for m in matches)),
                matched_names=[m["name"] for m in matches],
                reason="Name matches entry in sanction list",
            )

        return SanctionCheckResult(is_sanctioned=False, match_score=0.0)

    async def perform_pep_check(self, customer_data: Dict[str, Any]) -> PEPCheckResult:
        """
        Check if customer is a Politically Exposed Person.

        Args:
            customer_data: Customer information

        Returns:
            PEP check result
        """
        # In production, this would integrate with PEP database APIs
        # For demonstration, using simple checks

        full_name = (
            f"{customer_data.get('first_name', '')} {customer_data.get('last_name', '')}".upper()
        )
        occupation = customer_data.get("occupation", "").lower()

        # PEP indicators (simplified)
        pep_indicators = {
            "political_positions": ["senator", "minister", "ambassador", "mayor", "governor"],
            "government_roles": ["director", "commissioner", "secretary", "advisor"],
            "military_ranks": ["general", "admiral", "colonel"],
        }

        is_pep = False
        positions = []

        # Check occupation for PEP indicators
        for category, roles in pep_indicators.items():
            for role in roles:
                if role in occupation:
                    is_pep = True
                    positions.append({"role": role, "category": category, "confidence": 0.7})

        # Check name against known PEP list (simplified)
        known_peps = ["JOHN KENNEDY", "NANCY PELOSI", "BORIS JOHNSON"]
        for pep_name in known_peps:
            if pep_name in full_name or full_name in pep_name:
                is_pep = True
                positions.append(
                    {"role": "Political Figure", "category": "known_pep", "confidence": 0.9}
                )
                break

        if is_pep:
            return PEPCheckResult(
                is_pep=True,
                pep_level="domestic",  # Simplified
                positions=positions,
                immediate_family=False,  # Would check family members in production
                close_associates=False,
            )

        return PEPCheckResult(is_pep=False)

    async def verify_customer(
        self,
        customer_id: str,
        verification_method: VerificationMethod,
        verification_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Perform customer verification using specified method.

        Args:
            customer_id: Customer identifier
            verification_method: Verification method to use
            verification_data: Data for verification

        Returns:
            Verification result
        """
        if customer_id not in self.customer_profiles:
            return {"success": False, "error": "Customer not found"}

        profile = self.customer_profiles[customer_id]

        # Check if verification method is required
        if verification_method not in profile.verification_methods:
            return {
                "success": False,
                "error": f"Verification method {verification_method.value} not required for this customer",
            }

        # Perform verification based on method
        if verification_method == VerificationMethod.DOCUMENT_VERIFICATION:
            result = await self._verify_documents(profile, verification_data)
        elif verification_method == VerificationMethod.KNOWLEDGE_BASED_AUTH:
            result = await self._perform_kba(profile, verification_data)
        else:
            result = {
                "success": False,
                "error": f"Verification method {verification_method.value} not implemented",
            }

        if result["success"]:
            # Update verification status
            profile.verification_methods.remove(verification_method)
            profile.updated_at = datetime.now(timezone.utc)

            # If all verifications complete, mark as verified
            if not profile.verification_methods:
                profile.kyc_status = KYCStatus.VERIFIED
                profile.verification_date = datetime.now(timezone.utc)
                profile.next_review_date = datetime.now(timezone.utc) + timedelta(days=365)  # Annual review

        return result

    async def _verify_documents(
        self, profile: CustomerProfile, verification_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Verify documents against external sources."""
        # In production, this would integrate with document verification services
        # For demonstration, check if documents are present and not expired

        if not profile.documents:
            return {"success": False, "error": "No documents to verify"}

        # Check if any document is expired
        for doc_type, doc_info in profile.documents.items():
            if "expiry_date" in doc_info:
                try:
                    expiry_date = datetime.fromisoformat(
                        doc_info["expiry_date"].replace("Z", "+00:00")
                    )
                    if expiry_date < datetime.now(timezone.utc):
                        return {"success": False, "error": f"Document {doc_type.value} has expired"}
                except:
                    pass

        # Check document authenticity (simplified)
        # In production, would check security features, digital signatures, etc.
        authenticity_check = True  # Simplified

        if authenticity_check:
            return {
                "success": True,
                "verified_documents": len(profile.documents),
                "method": "document_verification",
            }
        else:
            return {"success": False, "error": "Document authenticity could not be verified"}

    async def _perform_kba(
        self, profile: CustomerProfile, verification_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Perform Knowledge-Based Authentication."""
        # In production, this would integrate with KBA service providers
        # For demonstration, using simple questions

        questions = verification_data.get("questions", [])
        answers = verification_data.get("answers", [])

        if len(questions) != len(answers):
            return {"success": False, "error": "Number of questions and answers must match"}

        # Generate expected answers based on profile (simplified)
        expected_answers = []
        for question in questions:
            if "address" in question.lower():
                expected_answers.append(profile.address.get("street", ""))
            elif "birth" in question.lower():
                expected_answers.append(profile.date_of_birth.strftime("%Y-%m-%d"))
            elif "mother" in question.lower():
                expected_answers.append("Unknown")  # Would come from profile in production
            else:
                expected_answers.append("")

        # Check answers
        correct_count = sum(
            1 for exp, ans in zip(expected_answers, answers) if exp and exp.lower() == ans.lower()
        )

        if correct_count >= len(questions) * 0.7:  # 70% correct
            return {
                "success": True,
                "correct_answers": correct_count,
                "total_questions": len(questions),
                "method": "knowledge_based_auth",
            }
        else:
            return {
                "success": False,
                "error": f"Insufficient correct answers: {correct_count}/{len(questions)}",
            }

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process KYC-related requests.

        Args:
            message: AgentMessage with KYC request

        Returns:
            AgentResponse with KYC results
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

            if action == "initiate_kyc":
                customer_id = content.get("customer_id")
                customer_data = content.get("customer_data")
                documents = content.get("documents", {})

                if not all([customer_id, customer_data]):
                    return AgentResponse(
                        success=False,
                        error="customer_id and customer_data are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.initiate_kyc_process(customer_id, customer_data, documents)

            elif action == "verify_customer":
                customer_id = content.get("customer_id")
                method_str = content.get("verification_method")
                verification_data = content.get("verification_data", {})

                if not all([customer_id, method_str]):
                    return AgentResponse(
                        success=False,
                        error="customer_id and verification_method are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    method = VerificationMethod(method_str)
                    result = await self.verify_customer(customer_id, method, verification_data)
                except ValueError:
                    result = {
                        "success": False,
                        "error": f"Invalid verification method: {method_str}",
                    }

            elif action == "sanction_check":
                customer_data = content.get("customer_data")

                if not customer_data:
                    return AgentResponse(
                        success=False,
                        error="customer_data is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.perform_sanction_check(customer_data)
                result = {"success": True, "result": result.dict()}

            elif action == "pep_check":
                customer_data = content.get("customer_data")

                if not customer_data:
                    return AgentResponse(
                        success=False,
                        error="customer_data is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                result = await self.perform_pep_check(customer_data)
                result = {"success": True, "result": result.dict()}

            elif action == "get_customer_status":
                customer_id = content.get("customer_id")

                if not customer_id:
                    return AgentResponse(
                        success=False,
                        error="customer_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.utcnow() - start_time).total_seconds(),
                    )

                if customer_id not in self.customer_profiles:
                    result = {"success": False, "error": "Customer not found"}
                else:
                    profile = self.customer_profiles[customer_id]
                    result = {
                        "success": True,
                        "customer_id": customer_id,
                        "kyc_status": profile.kyc_status.value,
                        "risk_category": profile.risk_category,
                        "verification_methods_remaining": [
                            v.value for v in profile.verification_methods
                        ],
                        "verification_date": (
                            profile.verification_date.isoformat()
                            if profile.verification_date
                            else None
                        ),
                        "next_review_date": (
                            profile.next_review_date.isoformat()
                            if profile.next_review_date
                            else None
                        ),
                    }

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: initiate_kyc, verify_customer, sanction_check, pep_check, get_customer_status",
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
                    next_actions=["retry", "escalate_to_compliance_officer"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_kyc_stats(self) -> Dict[str, Any]:
        """Get KYC agent statistics."""
        total_customers = len(self.customer_profiles)

        # Count by KYC status
        status_counts = defaultdict(int)
        for profile in self.customer_profiles.values():
            status_counts[profile.kyc_status.value] += 1

        # Count by risk category
        risk_counts = defaultdict(int)
        for profile in self.customer_profiles.values():
            risk_counts[profile.risk_category] += 1

        # Average documents per customer
        total_documents = sum(len(profile.documents) for profile in self.customer_profiles.values())
        avg_documents = total_documents / total_customers if total_customers > 0 else 0

        # Customers pending verification
        pending_verification = sum(
            1
            for profile in self.customer_profiles.values()
            if profile.kyc_status == KYCStatus.PENDING_VERIFICATION
        )

        # Customers requiring re-review (past due)
        now = datetime.now(timezone.utc)
        past_due_reviews = sum(
            1
            for profile in self.customer_profiles.values()
            if profile.next_review_date and profile.next_review_date < now
        )

        return {
            "total_customers": total_customers,
            "status_distribution": dict(status_counts),
            "risk_distribution": dict(risk_counts),
            "average_documents_per_customer": round(avg_documents, 2),
            "pending_verification": pending_verification,
            "past_due_reviews": past_due_reviews,
            "document_types_supported": list(self.document_rules.keys()),
            "verification_methods_supported": [m.value for m in VerificationMethod],
        }
