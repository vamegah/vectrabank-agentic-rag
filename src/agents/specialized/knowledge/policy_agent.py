# Policy agent
"""
Policy Agent - Manages banking policies, regulations, and compliance documents.
"""
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
import json

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent, RAGConfig, RetrievalResult
import logging

logger = logging.getLogger(__name__)


class PolicyStatus(Enum):
    """Policy status."""

    DRAFT = "draft"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    ACTIVE = "active"
    EXPIRED = "expired"
    ARCHIVED = "archived"
    SUPERSEDED = "superseded"


class PolicyCategory(Enum):
    """Policy categories."""

    AML_CTF = "aml_ctf"  # Anti-Money Laundering / Counter-Terrorism Financing
    KYC = "kyc"  # Know Your Customer
    DATA_PRIVACY = "data_privacy"
    INFORMATION_SECURITY = "information_security"
    OPERATIONAL_RISK = "operational_risk"
    CREDIT_RISK = "credit_risk"
    MARKET_RISK = "market_risk"
    CONDUCT = "conduct"
    COMPENSATION = "compensation"
    VENDOR_MANAGEMENT = "vendor_management"


class RegulationType(Enum):
    """Regulation types."""

    FEDERAL = "federal"
    STATE = "state"
    INTERNATIONAL = "international"
    INDUSTRY = "industry"
    INTERNAL = "internal"


class PolicyCompliance(BaseModel):
    """Policy compliance tracking."""

    policy_id: str
    compliance_status: str = "compliant"  # compliant, partially_compliant, non_compliant
    last_assessment: Optional[datetime] = None
    next_assessment: Optional[datetime] = None
    assessment_score: Optional[float] = None
    issues: List[Dict[str, Any]] = []
    remediation_plan: Optional[str] = None
    updated_at: datetime = datetime.now(timezone.utc)


class PolicyChangeLog(BaseModel):
    """Policy change log entry."""

    change_id: str
    policy_id: str
    version_from: str
    version_to: str
    change_type: str  # created, updated, approved, expired
    change_description: str
    changed_by: str
    changed_at: datetime = datetime.now(timezone.utc)
    approval_required: bool = False
    approved_by: Optional[str] = None
    approved_at: Optional[datetime] = None


class PolicyAgent(RAGAgent):
    """
    Policy Agent for managing banking policies and regulatory compliance.

    Responsibilities:
    - Policy lifecycle management
    - Regulatory compliance tracking
    - Policy version control
    - Compliance assessment
    - Policy dissemination and training
    - Regulatory change management
    """

    def __init__(
        self,
        agent_id: str = "policy_agent_001",
        name: str = "Policy Management System",
        description: str = "Manages banking policies, regulations, and compliance tracking",
        **kwargs,
    ):
        """
        Initialize Policy Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for policy documents
        rag_config = RAGConfig(
            retrieval_top_k=6,
            similarity_threshold=0.85,
            max_context_length=4500,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.POLICY,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            rag_config=rag_config,
            knowledge_base_name="banking_policies_regulations",
            **kwargs,
        )

        # Policy management
        self.policies: Dict[str, Dict[str, Any]] = {}
        self.policy_compliance: Dict[str, PolicyCompliance] = {}
        self.policy_changes: List[PolicyChangeLog] = []

        # Regulatory mapping
        self.regulatory_mapping = self._initialize_regulatory_mapping()

        # Policy templates
        self.policy_templates = self._initialize_policy_templates()

        # Review cycles
        self.review_cycles = {
            "aml_ctf": 365,  # days
            "kyc": 365,
            "data_privacy": 180,
            "information_security": 90,
            "operational_risk": 180,
            "credit_risk": 365,
        }

        # Initialize with sample policies
        self._initialize_sample_policies()

    def _initialize_regulatory_mapping(self) -> Dict[str, List[str]]:
        """Initialize regulatory requirements mapping."""
        return {
            "BSA/AML": ["aml_ctf", "kyc"],
            "GDPR": ["data_privacy"],
            "CCPA": ["data_privacy"],
            "SOX": ["operational_risk", "information_security"],
            "Dodd-Frank": ["conduct", "compensation"],
            "Basel III": ["credit_risk", "market_risk", "operational_risk"],
            "PCI DSS": ["information_security"],
            "GLBA": ["data_privacy", "information_security"],
        }

    def _initialize_policy_templates(self) -> Dict[str, Dict[str, Any]]:
        """Initialize policy templates."""
        return {
            "aml_ctf": {
                "title_template": "Anti-Money Laundering and Counter-Terrorism Financing Policy",
                "sections": [
                    "Purpose and Scope",
                    "Definitions",
                    "Customer Due Diligence",
                    "Transaction Monitoring",
                    "Suspicious Activity Reporting",
                    "Record Keeping",
                    "Training Requirements",
                    "Roles and Responsibilities",
                    "Review and Updates",
                ],
                "regulations": ["BSA/AML", "USA PATRIOT Act", "OFAC"],
            },
            "data_privacy": {
                "title_template": "Data Privacy and Protection Policy",
                "sections": [
                    "Purpose",
                    "Scope",
                    "Data Classification",
                    "Data Collection and Use",
                    "Data Sharing and Disclosure",
                    "Data Retention",
                    "Data Security",
                    "Individual Rights",
                    "Breach Response",
                    "Compliance Monitoring",
                ],
                "regulations": ["GDPR", "CCPA", "GLBA"],
            },
            "information_security": {
                "title_template": "Information Security Policy",
                "sections": [
                    "Security Objectives",
                    "Access Control",
                    "Network Security",
                    "Endpoint Security",
                    "Data Encryption",
                    "Incident Response",
                    "Vulnerability Management",
                    "Security Awareness Training",
                    "Third-Party Security",
                    "Compliance and Auditing",
                ],
                "regulations": ["PCI DSS", "SOX", "GLBA"],
            },
        }

    def _initialize_sample_policies(self):
        """Initialize with sample policies."""
        sample_policies = [
            {
                "policy_id": "POL001",
                "title": "Anti-Money Laundering Policy",
                "category": PolicyCategory.AML_CTF,
                "status": PolicyStatus.ACTIVE,
                "version": "3.2",
                "effective_date": datetime(2024, 1, 1),
                "review_date": datetime(2024, 12, 31),
                "owner": "Compliance Department",
                "applicable_to": ["all_employees", "contractors", "agents"],
                "regulations": ["BSA/AML", "USA PATRIOT Act"],
                "content": """
                Anti-Money Laundering Policy
                Version 3.2
                Effective: January 1, 2024
                
                1. Purpose
                To prevent VectraBank from being used for money laundering or terrorist financing.
                
                2. Customer Due Diligence
                2.1 All customers must be identified and verified.
                2.2 Enhanced Due Diligence for high-risk customers.
                2.3 Ongoing monitoring of customer relationships.
                
                3. Transaction Monitoring
                3.1 Automated monitoring of all transactions.
                3.2 Manual review of suspicious transactions.
                3.3 Reporting of suspicious activities within 30 days.
                
                4. Record Keeping
                4.1 Maintain records for 7 years.
                4.2 Make records available to regulators upon request.
                
                5. Training
                5.1 Annual training for all employees.
                5.2 Specialized training for compliance staff.
                
                6. Compliance Testing
                6.1 Independent testing annually.
                6.2 Management reporting of test results.
                """,
            },
            {
                "policy_id": "POL002",
                "title": "Data Privacy Policy",
                "category": PolicyCategory.DATA_PRIVACY,
                "status": PolicyStatus.ACTIVE,
                "version": "2.1",
                "effective_date": datetime(2024, 2, 1),
                "review_date": datetime(2024, 8, 1),
                "owner": "Privacy Office",
                "applicable_to": ["all_employees", "contractors", "vendors"],
                "regulations": ["GDPR", "CCPA", "GLBA"],
                "content": """
                Data Privacy Policy
                Version 2.1
                Effective: February 1, 2024
                
                1. Data Collection Principles
                1.1 Lawful, fair, and transparent data collection.
                1.2 Purpose limitation - collect only for specified purposes.
                1.3 Data minimization - collect only necessary data.
                
                2. Individual Rights
                2.1 Right to access personal data.
                2.2 Right to rectification of inaccurate data.
                2.3 Right to erasure (subject to legal requirements).
                2.4 Right to data portability.
                
                3. Data Security
                3.1 Encryption of sensitive data.
                3.2 Access controls based on need-to-know.
                3.3 Regular security assessments.
                
                4. Data Breach Response
                4.1 Breach detection within 72 hours.
                4.2 Notification to authorities within required timeframe.
                4.3 Communication to affected individuals.
                
                5. International Data Transfers
                5.1 Adequacy decisions or appropriate safeguards.
                5.2 Standard Contractual Clauses where required.
                """,
            },
        ]

        for policy_data in sample_policies:
            self._create_policy_internal(policy_data)

            # Initialize compliance tracking
            compliance = PolicyCompliance(
                policy_id=policy_data["policy_id"],
                compliance_status="compliant",
                last_assessment=datetime.now(timezone.utc) - timedelta(days=30),
                next_assessment=datetime.now(timezone.utc) + timedelta(days=180),
                assessment_score=0.95,
            )
            self.policy_compliance[policy_data["policy_id"]] = compliance

    def _create_policy_internal(self, policy_data: Dict[str, Any]):
        """Create policy internally."""
        policy_id = policy_data["policy_id"]
        self.policies[policy_id] = policy_data

        # Log creation
        change_log = PolicyChangeLog(
            change_id=f"CHG{policy_id}",
            policy_id=policy_id,
            version_from="0.0",
            version_to=policy_data["version"],
            change_type="created",
            change_description="Initial policy creation",
            changed_by="system",
        )
        self.policy_changes.append(change_log)

    async def create_policy(
        self,
        title: str,
        category: PolicyCategory,
        content: str,
        owner: str,
        applicable_to: List[str],
        regulations: List[str],
        version: str = "1.0",
        effective_date: Optional[datetime] = None,
        review_cycle_days: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Create a new policy.

        Args:
            title: Policy title
            category: Policy category
            content: Policy content
            owner: Policy owner/department
            applicable_to: Who the policy applies to
            regulations: Applicable regulations
            version: Policy version
            effective_date: Effective date
            review_cycle_days: Review cycle in days

        Returns:
            Policy creation result
        """
        # Generate policy ID
        policy_id = f"POL{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.policies) + 1:04d}"

        # Set default review cycle if not provided
        if review_cycle_days is None:
            review_cycle_days = self.review_cycles.get(category.value, 365)

        # Calculate dates
        effective_date = effective_date or datetime.now(timezone.utc)
        review_date = effective_date + timedelta(days=review_cycle_days)

        # Create policy
        policy_data = {
            "policy_id": policy_id,
            "title": title,
            "category": category.value,
            "status": PolicyStatus.DRAFT.value,
            "version": version,
            "effective_date": effective_date,
            "review_date": review_date,
            "owner": owner,
            "applicable_to": applicable_to,
            "regulations": regulations,
            "content": content,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        self.policies[policy_id] = policy_data

        # Initialize compliance tracking
        compliance = PolicyCompliance(
            policy_id=policy_id,
            compliance_status="not_assessed",
            next_assessment=datetime.now(timezone.utc) + timedelta(days=30),
        )
        self.policy_compliance[policy_id] = compliance

        # Log creation
        change_log = PolicyChangeLog(
            change_id=f"CHG{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
            policy_id=policy_id,
            version_from="0.0",
            version_to=version,
            change_type="created",
            change_description="Initial policy creation",
            changed_by=owner,
        )
        self.policy_changes.append(change_log)

        logger.info(f"Created policy: {policy_id} - {title}")

        return {
            "success": True,
            "policy_id": policy_id,
            "title": title,
            "status": PolicyStatus.DRAFT.value,
            "next_steps": ["Submit for review", "Assign reviewers", "Schedule training"],
        }

    async def update_policy(
        self,
        policy_id: str,
        content: Optional[str] = None,
        version: Optional[str] = None,
        effective_date: Optional[datetime] = None,
        review_date: Optional[datetime] = None,
        changed_by: str = "system",
        change_description: str = "Policy update",
    ) -> Dict[str, Any]:
        """
        Update an existing policy.

        Args:
            policy_id: Policy identifier
            content: New content
            version: New version
            effective_date: New effective date
            review_date: New review date
            changed_by: Who made the change
            change_description: Description of changes

        Returns:
            Update result
        """
        if policy_id not in self.policies:
            return {"success": False, "error": "Policy not found"}

        policy = self.policies[policy_id]
        old_version = policy["version"]

        # Update fields
        if content:
            policy["content"] = content

        if version:
            policy["version"] = version

        if effective_date:
            policy["effective_date"] = effective_date

        if review_date:
            policy["review_date"] = review_date

        policy["updated_at"] = datetime.now(timezone.utc).isoformat()

        # Log change
        change_log = PolicyChangeLog(
            change_id=f"CHG{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            policy_id=policy_id,
            version_from=old_version,
            version_to=policy["version"],
            change_type="updated",
            change_description=change_description,
            changed_by=changed_by,
        )
        self.policy_changes.append(change_log)

        logger.info(f"Updated policy: {policy_id} to version {policy['version']}")

        return {
            "success": True,
            "policy_id": policy_id,
            "version": policy["version"],
            "old_version": old_version,
            "change_description": change_description,
            "updated_at": policy["updated_at"],
        }

    async def approve_policy(
        self, policy_id: str, approver: str, approval_notes: str = ""
    ) -> Dict[str, Any]:
        """
        Approve a policy.

        Args:
            policy_id: Policy identifier
            approver: Approver name/ID
            approval_notes: Approval notes

        Returns:
            Approval result
        """
        if policy_id not in self.policies:
            return {"success": False, "error": "Policy not found"}

        policy = self.policies[policy_id]

        if policy["status"] == PolicyStatus.ACTIVE.value:
            return {"success": False, "error": "Policy already active"}

        # Update status
        policy["status"] = PolicyStatus.ACTIVE.value
        policy["updated_at"] = datetime.now(timezone.utc).isoformat()

        # Log approval
        change_log = PolicyChangeLog(
            change_id=f"APP{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            policy_id=policy_id,
            version_from=policy["version"],
            version_to=policy["version"],
            change_type="approved",
            change_description=f"Policy approved: {approval_notes}",
            changed_by=approver,
            approval_required=False,
            approved_by=approver,
            approved_at=datetime.now(timezone.utc),
        )
        self.policy_changes.append(change_log)

        logger.info(f"Approved policy: {policy_id} by {approver}")

        return {
            "success": True,
            "policy_id": policy_id,
            "status": policy["status"],
            "approved_by": approver,
            "approved_at": datetime.now(timezone.utc).isoformat(),
            "approval_notes": approval_notes,
        }

    async def assess_policy_compliance(
        self,
        policy_id: str,
        assessor: str,
        assessment_date: Optional[datetime] = None,
        compliance_status: str = "compliant",
        assessment_score: Optional[float] = None,
        issues: Optional[List[Dict[str, Any]]] = None,
        remediation_plan: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Assess policy compliance.

        Args:
            policy_id: Policy identifier
            assessor: Assessor name/ID
            assessment_date: Assessment date
            compliance_status: Compliance status
            assessment_score: Assessment score (0-1)
            issues: Compliance issues found
            remediation_plan: Remediation plan

        Returns:
            Assessment result
        """
        if policy_id not in self.policies:
            return {"success": False, "error": "Policy not found"}

        if policy_id not in self.policy_compliance:
            self.policy_compliance[policy_id] = PolicyCompliance(policy_id=policy_id)

        compliance = self.policy_compliance[policy_id]
        assessment_date = assessment_date or datetime.now(timezone.utc)

        # Update compliance tracking
        compliance.compliance_status = compliance_status
        compliance.last_assessment = assessment_date
        compliance.next_assessment = assessment_date + timedelta(days=180)  # Default 6 months

        if assessment_score is not None:
            compliance.assessment_score = assessment_score

        if issues is not None:
            compliance.issues = issues

        if remediation_plan is not None:
            compliance.remediation_plan = remediation_plan

        compliance.updated_at = datetime.now(timezone.utc)

        logger.info(f"Assessed policy compliance: {policy_id} - {compliance_status}")

        return {
            "success": True,
            "policy_id": policy_id,
            "compliance_status": compliance_status,
            "assessment_score": assessment_score,
            "issues_count": len(issues) if issues else 0,
            "last_assessment": compliance.last_assessment.isoformat(),
            "next_assessment": compliance.next_assessment.isoformat(),
            "assessor": assessor,
        }

    async def get_policies_by_regulation(self, regulation: str) -> List[Dict[str, Any]]:
        """
        Get policies related to a specific regulation.

        Args:
            regulation: Regulation name

        Returns:
            List of related policies
        """
        related_policies = []

        for policy_id, policy in self.policies.items():
            if regulation in policy.get("regulations", []):
                # Get compliance status
                compliance = self.policy_compliance.get(policy_id)

                policy_info = {
                    "policy_id": policy_id,
                    "title": policy["title"],
                    "category": policy["category"],
                    "status": policy["status"],
                    "version": policy["version"],
                    "effective_date": policy["effective_date"],
                    "compliance_status": (
                        compliance.compliance_status if compliance else "not_assessed"
                    ),
                    "last_assessment": (
                        compliance.last_assessment.isoformat()
                        if compliance and compliance.last_assessment
                        else None
                    ),
                }
                related_policies.append(policy_info)

        return related_policies

    async def check_policy_reviews(self) -> Dict[str, Any]:
        """
        Check for upcoming policy reviews.

        Returns:
            Review status for all policies
        """
        now = datetime.now(timezone.utc)
        thirty_days = now + timedelta(days=30)
        sixty_days = now + timedelta(days=60)

        overdue = []
        due_soon = []
        on_track = []

        for policy_id, policy in self.policies.items():
            if "review_date" not in policy:
                continue

            try:
                review_date = policy["review_date"]
                if isinstance(review_date, str):
                    review_date = datetime.fromisoformat(review_date.replace("Z", "+00:00"))

                days_until_review = (review_date - now).days

                if review_date < now:
                    overdue.append(
                        {
                            "policy_id": policy_id,
                            "title": policy["title"],
                            "review_date": review_date.isoformat(),
                            "days_overdue": abs(days_until_review),
                        }
                    )
                elif days_until_review <= 30:
                    due_soon.append(
                        {
                            "policy_id": policy_id,
                            "title": policy["title"],
                            "review_date": review_date.isoformat(),
                            "days_until": days_until_review,
                        }
                    )
                else:
                    on_track.append(
                        {
                            "policy_id": policy_id,
                            "title": policy["title"],
                            "review_date": review_date.isoformat(),
                            "days_until": days_until_review,
                        }
                    )
            except Exception as e:
                logger.error(f"Error checking review date for policy {policy_id}: {e}")

        return {
            "overdue_policies": overdue,
            "due_soon_policies": due_soon,
            "on_track_policies": on_track,
            "total_policies": len(self.policies),
            "overdue_count": len(overdue),
            "due_soon_count": len(due_soon),
            "checked_at": now.isoformat(),
        }

    async def _perform_retrieval(
        self, query: str, context: Optional[AgentContext]
    ) -> List[RetrievalResult]:
        """
        Perform policy retrieval for RAG.

        Args:
            query: Search query
            context: Agent context

        Returns:
            List of retrieval results
        """
        results = []

        for policy_id, policy in self.policies.items():
            # Skip inactive policies unless specifically requested
            if policy["status"] not in [PolicyStatus.ACTIVE.value, PolicyStatus.APPROVED.value]:
                continue

            # Calculate relevance
            content = policy.get("content", "")
            relevance = self._calculate_policy_relevance(query, policy, content)

            if relevance > 0.3:  # Minimum relevance threshold for policies
                result = RetrievalResult(
                    document_id=policy_id,
                    content=content[:1000] + "..." if len(content) > 1000 else content,
                    relevance_score=relevance,
                    metadata={
                        "title": policy["title"],
                        "category": policy["category"],
                        "status": policy["status"],
                        "version": policy["version"],
                        "effective_date": (
                            policy["effective_date"].isoformat()
                            if hasattr(policy["effective_date"], "isoformat")
                            else str(policy["effective_date"])
                        ),
                        "owner": policy.get("owner", ""),
                        "regulations": policy.get("regulations", []),
                    },
                    source=f"Policy: {policy['title']} (v{policy['version']})",
                    chunk_index=0,
                )
                results.append(result)

        # Sort by relevance
        results.sort(key=lambda x: x.relevance_score, reverse=True)

        # Limit results
        return results[: self.rag_config.retrieval_top_k]

    def _calculate_policy_relevance(
        self, query: str, policy: Dict[str, Any], content: str
    ) -> float:
        """Calculate relevance score for policy."""
        query_lower = query.lower()

        # Initialize score
        score = 0.0

        # Title match
        if query_lower in policy["title"].lower():
            score += 0.4

        # Category match
        if query_lower in policy["category"].lower():
            score += 0.3

        # Regulation match
        for regulation in policy.get("regulations", []):
            if query_lower in regulation.lower():
                score += 0.2

        # Content match
        content_lower = content.lower()
        query_words = set(query_lower.split())
        content_words = set(content_lower.split())

        if query_words and content_words:
            intersection = len(query_words.intersection(content_words))
            union = len(query_words.union(content_words))
            if union > 0:
                score += intersection / union * 0.3

        # Recency bonus (newer policies slightly favored)
        try:
            if isinstance(policy["effective_date"], str):
                effective_date = datetime.fromisoformat(
                    policy["effective_date"].replace("Z", "+00:00")
                )
            else:
                effective_date = policy["effective_date"]

            days_since_effective = (datetime.now(timezone.utc) - effective_date).days
            if days_since_effective < 365:  # Within last year
                score += 0.1
        except:
            pass

        return min(score, 1.0)

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process policy-related requests.

        Args:
            message: AgentMessage with policy request

        Returns:
            AgentResponse with policy results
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

            if action == "create_policy":
                required_fields = [
                    "title",
                    "category",
                    "content",
                    "owner",
                    "applicable_to",
                    "regulations",
                ]
                missing_fields = [f for f in required_fields if f not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse category
                try:
                    category = PolicyCategory(content["category"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid category: {content['category']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse effective date if provided
                effective_date = None
                if "effective_date" in content:
                    try:
                        effective_date = datetime.fromisoformat(
                            content["effective_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid effective_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.create_policy(
                    title=content["title"],
                    category=category,
                    content=content["content"],
                    owner=content["owner"],
                    applicable_to=content["applicable_to"],
                    regulations=content["regulations"],
                    version=content.get("version", "1.0"),
                    effective_date=effective_date,
                    review_cycle_days=content.get("review_cycle_days"),
                )

            elif action == "update_policy":
                policy_id = content.get("policy_id")
                changed_by = content.get("changed_by", "system")
                change_description = content.get("change_description", "Policy update")

                if not policy_id:
                    return AgentResponse(
                        success=False,
                        error="policy_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse effective date if provided
                effective_date = None
                if "effective_date" in content:
                    try:
                        effective_date = datetime.fromisoformat(
                            content["effective_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid effective_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                # Parse review date if provided
                review_date = None
                if "review_date" in content:
                    try:
                        review_date = datetime.fromisoformat(
                            content["review_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid review_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.update_policy(
                    policy_id=policy_id,
                    content=content.get("content"),
                    version=content.get("version"),
                    effective_date=effective_date,
                    review_date=review_date,
                    changed_by=changed_by,
                    change_description=change_description,
                )

            elif action == "approve_policy":
                policy_id = content.get("policy_id")
                approver = content.get("approver")
                approval_notes = content.get("approval_notes", "")

                if not all([policy_id, approver]):
                    return AgentResponse(
                        success=False,
                        error="policy_id and approver are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.approve_policy(policy_id, approver, approval_notes)

            elif action == "assess_compliance":
                policy_id = content.get("policy_id")
                assessor = content.get("assessor")
                compliance_status = content.get("compliance_status", "compliant")

                if not all([policy_id, assessor]):
                    return AgentResponse(
                        success=False,
                        error="policy_id and assessor are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse assessment date if provided
                assessment_date = None
                if "assessment_date" in content:
                    try:
                        assessment_date = datetime.fromisoformat(
                            content["assessment_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid assessment_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                # Parse assessment score
                assessment_score = content.get("assessment_score")
                if assessment_score is not None:
                    try:
                        assessment_score = float(assessment_score)
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid assessment_score format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.assess_policy_compliance(
                    policy_id=policy_id,
                    assessor=assessor,
                    assessment_date=assessment_date,
                    compliance_status=compliance_status,
                    assessment_score=assessment_score,
                    issues=content.get("issues"),
                    remediation_plan=content.get("remediation_plan"),
                )

            elif action == "get_policies_by_regulation":
                regulation = content.get("regulation")

                if not regulation:
                    return AgentResponse(
                        success=False,
                        error="regulation is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                policies = await self.get_policies_by_regulation(regulation)
                result = {"success": True, "policies": policies, "count": len(policies)}

            elif action == "check_reviews":
                result = await self.check_policy_reviews()

            elif action == "get_policy":
                policy_id = content.get("policy_id")

                if not policy_id:
                    return AgentResponse(
                        success=False,
                        error="policy_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                if policy_id not in self.policies:
                    result = {"success": False, "error": "Policy not found"}
                else:
                    policy = self.policies[policy_id]
                    compliance = self.policy_compliance.get(policy_id)

                    result = {
                        "success": True,
                        "policy_id": policy_id,
                        "title": policy["title"],
                        "category": policy["category"],
                        "status": policy["status"],
                        "version": policy["version"],
                        "content": policy.get("content", ""),
                        "effective_date": (
                            policy["effective_date"].isoformat()
                            if hasattr(policy["effective_date"], "isoformat")
                            else str(policy["effective_date"])
                        ),
                        "review_date": policy.get("review_date", ""),
                        "owner": policy.get("owner", ""),
                        "applicable_to": policy.get("applicable_to", []),
                        "regulations": policy.get("regulations", []),
                        "compliance": (
                            {
                                "status": (
                                    compliance.compliance_status if compliance else "not_assessed"
                                ),
                                "last_assessment": (
                                    compliance.last_assessment.isoformat()
                                    if compliance and compliance.last_assessment
                                    else None
                                ),
                                "next_assessment": (
                                    compliance.next_assessment.isoformat()
                                    if compliance and compliance.next_assessment
                                    else None
                                ),
                                "assessment_score": (
                                    compliance.assessment_score if compliance else None
                                ),
                                "issues_count": len(compliance.issues) if compliance else 0,
                            }
                            if compliance
                            else None
                        ),
                    }

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: create_policy, update_policy, approve_policy, assess_compliance, get_policies_by_regulation, check_reviews, get_policy",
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
                    next_actions=["retry", "contact_policy_admin"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_policy_stats(self) -> Dict[str, Any]:
        """Get policy agent statistics."""
        total_policies = len(self.policies)

        # Count by status
        status_counts = defaultdict(int)
        for policy in self.policies.values():
            status_counts[policy["status"]] += 1

        # Count by category
        category_counts = defaultdict(int)
        for policy in self.policies.values():
            category_counts[policy["category"]] += 1

        # Compliance statistics
        compliance_stats = defaultdict(int)
        for compliance in self.policy_compliance.values():
            compliance_stats[compliance.compliance_status] += 1

        # Calculate compliance rate
        total_assessed = sum(compliance_stats.values())
        compliant_count = compliance_stats.get("compliant", 0)
        compliance_rate = compliant_count / total_assessed if total_assessed > 0 else 0

        # Review status
        review_check = self.check_policy_reviews()

        # Change history
        total_changes = len(self.policy_changes)

        # Average policy age
        now = datetime.now(timezone.utc)
        total_age_days = 0
        for policy in self.policies.values():
            try:
                if isinstance(policy["effective_date"], str):
                    effective_date = datetime.fromisoformat(
                        policy["effective_date"].replace("Z", "+00:00")
                    )
                else:
                    effective_date = policy["effective_date"]

                age_days = (now - effective_date).days
                total_age_days += age_days
            except:
                pass

        avg_policy_age = total_age_days / total_policies if total_policies > 0 else 0

        return {
            "total_policies": total_policies,
            "status_distribution": dict(status_counts),
            "category_distribution": dict(category_counts),
            "compliance_distribution": dict(compliance_stats),
            "compliance_rate": round(compliance_rate * 100, 2),
            "review_status": review_check,
            "total_changes": total_changes,
            "average_policy_age_days": round(avg_policy_age, 1),
            "regulations_covered": len(
                set(
                    reg
                    for policy in self.policies.values()
                    for reg in policy.get("regulations", [])
                )
            ),
            "policy_templates": len(self.policy_templates),
        }
