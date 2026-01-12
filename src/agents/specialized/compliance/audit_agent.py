# Audit agent
"""
Audit Agent - Performs compliance audits and regulatory reporting.
"""
from collections import defaultdict
import hashlib
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
import json
from dataclasses import dataclass

from pydantic import BaseModel

from agents.base import BaseAgent
from agents.base.base_agent import AgentCapability, AgentMessage, AgentResponse, AgentType
from agents.base.rag_agent import RAGAgent, RAGConfig
import logging

logger = logging.getLogger(__name__)


class AuditType(Enum):
    """Types of audits."""

    COMPLIANCE = "compliance"
    OPERATIONAL = "operational"
    FINANCIAL = "financial"
    IT_SECURITY = "it_security"
    REGULATORY = "regulatory"
    AD_HOC = "ad_hoc"


class AuditStatus(Enum):
    """Audit status."""

    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AuditFindingSeverity(Enum):
    """Audit finding severity levels."""

    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFORMATIONAL = "informational"


@dataclass
class AuditFinding:
    """Audit finding."""

    finding_id: str
    audit_id: str
    title: str
    description: str
    severity: AuditFindingSeverity
    regulation_reference: str
    evidence: List[Dict[str, Any]]
    recommendation: str
    status: str = "open"  # open, in_progress, resolved, closed
    assigned_to: Optional[str] = None
    due_date: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    created_at: datetime = datetime.now(timezone.utc)


@dataclass
class AuditTrail:
    """Audit trail entry."""

    trail_id: str
    entity_type: str  # customer, transaction, account, etc.
    entity_id: str
    action: str
    user_id: str
    timestamp: datetime = datetime.now(timezone.utc)
    details: Dict[str, Any] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    def __post_init__(self):
        if self.details is None:
            self.details = {}


class Regulation(BaseModel):
    """Regulation model."""

    regulation_id: str
    name: str
    jurisdiction: str
    effective_date: datetime
    requirements: List[Dict[str, Any]]
    applicable_entities: List[str]
    last_updated: datetime = datetime.now(timezone.utc)


class AuditAgent(RAGAgent):
    """
    Audit Agent for compliance monitoring and regulatory reporting.

    Responsibilities:
    - Scheduled and ad-hoc audits
    - Regulatory compliance monitoring
    - Audit trail management
    - Finding management and remediation tracking
    - Regulatory reporting
    - Compliance risk assessment
    """

    def __init__(
        self,
        agent_id: str = "audit_agent_001",
        name: str = "Compliance Audit System",
        description: str = "Performs compliance audits, manages audit trails, and generates regulatory reports",
        **kwargs,
    ):
        """
        Initialize Audit Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for regulatory documents
        rag_config = RAGConfig(
            retrieval_top_k=6,
            similarity_threshold=0.9,
            max_context_length=4000,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.AUDIT,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
                AgentCapability.APPROVAL,
            ],
            rag_config=rag_config,
            knowledge_base_name="regulations_compliance_docs",
            **kwargs,
        )

        # Audit management
        self.audits: Dict[str, Dict[str, Any]] = {}
        self.audit_findings: Dict[str, AuditFinding] = {}
        self.audit_trails: Dict[str, List[AuditTrail]] = defaultdict(list)

        # Regulations database
        self.regulations: Dict[str, Regulation] = {}

        # Compliance requirements
        self.compliance_requirements = self._initialize_compliance_requirements()

        # Audit schedules
        self.audit_schedules = self._initialize_audit_schedules()

        # Initialize with sample data
        self._initialize_sample_data()

    def _initialize_compliance_requirements(self) -> Dict[str, List[Dict[str, Any]]]:
        """Initialize compliance requirements."""
        return {
            "aml_ctf": [  # Anti-Money Laundering / Counter-Terrorism Financing
                {
                    "requirement_id": "AML001",
                    "description": "Customer Due Diligence (CDD)",
                    "frequency": "ongoing",
                    "evidence_required": ["kyc_documents", "risk_assessment"],
                    "regulation": "BSA/AML",
                },
                {
                    "requirement_id": "AML002",
                    "description": "Suspicious Activity Reporting (SAR)",
                    "frequency": "as_needed",
                    "threshold": "$5,000",
                    "regulation": "BSA/AML",
                },
                {
                    "requirement_id": "AML003",
                    "description": "Currency Transaction Reporting (CTR)",
                    "frequency": "daily",
                    "threshold": "$10,000",
                    "regulation": "BSA/AML",
                },
            ],
            "kyc": [
                {
                    "requirement_id": "KYC001",
                    "description": "Identity Verification",
                    "frequency": "onboarding",
                    "regulation": "USA PATRIOT Act",
                },
                {
                    "requirement_id": "KYC002",
                    "description": "Beneficial Ownership",
                    "frequency": "onboarding_and_annual",
                    "regulation": "CDD Rule",
                },
            ],
            "data_privacy": [
                {
                    "requirement_id": "DP001",
                    "description": "Data Protection Impact Assessment",
                    "frequency": "annual",
                    "regulation": "GDPR",
                },
                {
                    "requirement_id": "DP002",
                    "description": "Privacy Notice Updates",
                    "frequency": "annual",
                    "regulation": "CCPA",
                },
            ],
        }

    def _initialize_audit_schedules(self) -> Dict[str, Dict[str, Any]]:
        """Initialize standard audit schedules."""
        return {
            "quarterly_compliance_audit": {
                "audit_type": AuditType.COMPLIANCE,
                "frequency": "quarterly",
                "scope": ["aml_ctf", "kyc", "sanctions"],
                "duration_days": 10,
                "lead_auditor": "audit_agent_001",
            },
            "annual_it_security_audit": {
                "audit_type": AuditType.IT_SECURITY,
                "frequency": "annual",
                "scope": ["access_controls", "data_protection", "incident_response"],
                "duration_days": 15,
                "lead_auditor": "audit_agent_001",
            },
            "monthly_transaction_audit": {
                "audit_type": AuditType.OPERATIONAL,
                "frequency": "monthly",
                "scope": ["transactions", "fraud_detection"],
                "duration_days": 5,
                "lead_auditor": "audit_agent_001",
            },
        }

    def _initialize_sample_data(self):
        """Initialize sample audit data."""
        # Sample regulation
        sample_reg = Regulation(
            regulation_id="REG001",
            name="Bank Secrecy Act / Anti-Money Laundering",
            jurisdiction="United States",
            effective_date=datetime(2020, 1, 1),
            requirements=[
                {
                    "section": "312",
                    "description": "Due diligence for correspondent accounts",
                    "requirements": ["CDD", "EDD", "ongoing_monitoring"],
                }
            ],
            applicable_entities=["banks", "msbs", "casinos"],
        )

        self.regulations["REG001"] = sample_reg

        # Sample audit finding
        sample_finding = AuditFinding(
            finding_id="FIND001",
            audit_id="AUD001",
            title="Incomplete Customer Due Diligence",
            description="5 customer files missing source of funds documentation",
            severity=AuditFindingSeverity.HIGH,
            regulation_reference="BSA/AML Section 326",
            evidence=[
                {"customer_id": "cust_1001", "missing_doc": "source_of_funds"},
                {"customer_id": "cust_1002", "missing_doc": "source_of_funds"},
            ],
            recommendation="Update customer files with required documentation within 30 days",
            due_date=datetime.now(timezone.utc) + timedelta(days=30),
        )

        self.audit_findings["FIND001"] = sample_finding

    async def create_audit(
        self, audit_type: AuditType, scope: List[str], schedule: Dict[str, Any], auditors: List[str]
    ) -> Dict[str, Any]:
        """
        Create a new audit.

        Args:
            audit_type: Type of audit
            scope: Audit scope areas
            schedule: Audit schedule
            auditors: List of auditor IDs

        Returns:
            Audit creation result
        """
        audit_id = f"AUD{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.audits) + 1:04d}"

        audit = {
            "audit_id": audit_id,
            "audit_type": audit_type.value,
            "scope": scope,
            "status": AuditStatus.SCHEDULED.value,
            "schedule": schedule,
            "auditors": auditors,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "start_date": schedule.get("start_date"),
            "end_date": schedule.get("end_date"),
            "findings": [],
            "metrics": {
                "total_findings": 0,
                "critical_findings": 0,
                "high_findings": 0,
                "medium_findings": 0,
                "low_findings": 0,
            },
        }

        self.audits[audit_id] = audit

        logger.info(f"Created audit {audit_id} of type {audit_type.value}")

        return {
            "success": True,
            "audit_id": audit_id,
            "audit_type": audit_type.value,
            "status": audit["status"],
            "schedule": schedule,
            "next_steps": self._get_audit_next_steps(audit_type, scope),
        }

    def _get_audit_next_steps(self, audit_type: AuditType, scope: List[str]) -> List[str]:
        """Get next steps for audit preparation."""
        steps = []

        if audit_type == AuditType.COMPLIANCE:
            steps.append("Review applicable regulations")
            steps.append("Gather compliance documentation")
            steps.append("Schedule interviews with compliance officers")

        if "aml_ctf" in scope:
            steps.append("Collect AML/CTF policy documents")
            steps.append("Review SAR/CTR filings")
            steps.append("Sample test customer due diligence files")

        if "kyc" in scope:
            steps.append("Review KYC procedures")
            steps.append("Sample test customer onboarding files")
            steps.append("Check PEP and sanctions screening")

        if "data_privacy" in scope:
            steps.append("Review data protection policies")
            steps.append("Check data processing agreements")
            steps.append("Review data breach response plans")

        steps.append("Create audit work program")
        steps.append("Assign audit team responsibilities")

        return steps

    async def execute_audit(self, audit_id: str) -> Dict[str, Any]:
        """
        Execute an audit.

        Args:
            audit_id: Audit identifier

        Returns:
            Audit execution result
        """
        if audit_id not in self.audits:
            return {"success": False, "error": "Audit not found"}

        audit = self.audits[audit_id]
        audit["status"] = AuditStatus.IN_PROGRESS.value
        audit["started_at"] = datetime.now(timezone.utc).isoformat()

        logger.info(f"Starting audit execution: {audit_id}")

        # Perform audit based on scope
        findings = []

        for scope_area in audit["scope"]:
            scope_findings = await self._audit_scope_area(scope_area, audit_id)
            findings.extend(scope_findings)

        # Update audit with findings
        audit["findings"] = findings

        # Calculate metrics
        self._update_audit_metrics(audit, findings)

        # Complete audit
        audit["status"] = AuditStatus.COMPLETED.value
        audit["completed_at"] = datetime.now(timezone.utc).isoformat()

        logger.info(f"Completed audit {audit_id} with {len(findings)} findings")

        return {
            "success": True,
            "audit_id": audit_id,
            "status": audit["status"],
            "total_findings": len(findings),
            "findings_by_severity": audit["metrics"],
            "execution_time": (
                datetime.now(timezone.utc) - datetime.fromisoformat(audit["started_at"])
            ).total_seconds(),
        }

    async def _audit_scope_area(self, scope_area: str, audit_id: str) -> List[Dict[str, Any]]:
        """
        Audit a specific scope area.

        Args:
            scope_area: Area to audit
            audit_id: Audit identifier

        Returns:
            List of findings
        """
        findings = []

        if scope_area in self.compliance_requirements:
            requirements = self.compliance_requirements[scope_area]

            for req in requirements:
                # Check compliance with requirement
                compliance_check = await self._check_compliance_requirement(req, scope_area)

                if not compliance_check["compliant"]:
                    finding = await self._create_audit_finding(
                        audit_id=audit_id,
                        title=f"Non-compliance with {req['description']}",
                        description=compliance_check["description"],
                        severity=self._determine_finding_severity(req, compliance_check),
                        regulation_reference=req.get("regulation", "N/A"),
                        recommendation=compliance_check["recommendation"],
                        evidence=compliance_check.get("evidence", []),
                    )

                    findings.append(finding)

        return findings

    async def _check_compliance_requirement(
        self, requirement: Dict[str, Any], scope_area: str
    ) -> Dict[str, Any]:
        """
        Check compliance with a specific requirement.

        Args:
            requirement: Requirement to check
            scope_area: Scope area

        Returns:
            Compliance check result
        """
        # In production, this would perform actual checks against systems/data
        # For demonstration, using simulated checks

        req_id = requirement["requirement_id"]

        # Simulate different compliance scenarios
        import random

        is_compliant = random.random() > 0.3  # 70% compliant

        if is_compliant:
            return {
                "compliant": True,
                "description": f"Requirement {req_id} is fully compliant",
                "evidence": ["Compliance documentation verified", "Processes in place"],
            }
        else:
            # Generate specific non-compliance scenarios
            scenarios = [
                {
                    "description": f"Documentation missing for {requirement['description']}",
                    "recommendation": "Update procedures and document compliance",
                    "evidence": ["Missing policy documents", "Incomplete records"],
                },
                {
                    "description": f"Training not completed for {requirement['description']}",
                    "recommendation": "Schedule and complete required training",
                    "evidence": ["Training records incomplete", "Staff unaware of requirements"],
                },
                {
                    "description": f"Monitoring not performed for {requirement['description']}",
                    "recommendation": "Implement ongoing monitoring and reporting",
                    "evidence": ["No monitoring logs", "Missing reports"],
                },
            ]

            scenario = random.choice(scenarios)

            return {
                "compliant": False,
                "description": scenario["description"],
                "recommendation": scenario["recommendation"],
                "evidence": scenario["evidence"],
            }

    def _determine_finding_severity(
        self, requirement: Dict[str, Any], compliance_check: Dict[str, Any]
    ) -> AuditFindingSeverity:
        """Determine finding severity based on requirement and check."""
        # In production, this would use risk-based assessment
        # For demonstration, using requirement-based mapping

        severity_map = {
            "AML001": AuditFindingSeverity.HIGH,
            "AML002": AuditFindingSeverity.CRITICAL,
            "AML003": AuditFindingSeverity.HIGH,
            "KYC001": AuditFindingSeverity.HIGH,
            "KYC002": AuditFindingSeverity.MEDIUM,
            "DP001": AuditFindingSeverity.MEDIUM,
            "DP002": AuditFindingSeverity.LOW,
        }

        req_id = requirement["requirement_id"]
        return severity_map.get(req_id, AuditFindingSeverity.MEDIUM)

    async def _create_audit_finding(
        self,
        audit_id: str,
        title: str,
        description: str,
        severity: AuditFindingSeverity,
        regulation_reference: str,
        recommendation: str,
        evidence: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Create an audit finding."""
        finding_id = f"FIND{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.audit_findings) + 1:04d}"

        finding = AuditFinding(
            finding_id=finding_id,
            audit_id=audit_id,
            title=title,
            description=description,
            severity=severity,
            regulation_reference=regulation_reference,
            evidence=evidence,
            recommendation=recommendation,
            due_date=datetime.now(timezone.utc) + timedelta(days=30),  # Default 30-day remediation
        )

        self.audit_findings[finding_id] = finding

        return {
            "finding_id": finding_id,
            "title": title,
            "severity": severity.value,
            "regulation": regulation_reference,
            "description": description,
            "recommendation": recommendation,
        }

    def _update_audit_metrics(self, audit: Dict[str, Any], findings: List[Dict[str, Any]]):
        """Update audit metrics based on findings."""
        metrics = audit["metrics"]
        metrics["total_findings"] = len(findings)

        for finding in findings:
            severity = finding["severity"]
            if severity == "critical":
                metrics["critical_findings"] += 1
            elif severity == "high":
                metrics["high_findings"] += 1
            elif severity == "medium":
                metrics["medium_findings"] += 1
            elif severity == "low":
                metrics["low_findings"] += 1

    async def log_audit_trail(
        self,
        entity_type: str,
        entity_id: str,
        action: str,
        user_id: str,
        details: Dict[str, Any] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Log an audit trail entry.

        Args:
            entity_type: Type of entity (customer, transaction, account, etc.)
            entity_id: Entity identifier
            action: Action performed
            user_id: User who performed the action
            details: Additional details
            ip_address: IP address of user
            user_agent: User agent string

        Returns:
            Logging result
        """
        trail_id = f"TRAIL{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{hashlib.md5(f'{entity_type}{entity_id}'.encode()).hexdigest()[:8]}"

        trail = AuditTrail(
            trail_id=trail_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            user_id=user_id,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        self.audit_trails[entity_type].append(trail)

        logger.debug(f"Audit trail logged: {trail_id} for {entity_type}/{entity_id}")

        return {
            "success": True,
            "trail_id": trail_id,
            "timestamp": trail.timestamp.isoformat(),
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
        }

    async def get_audit_trail(
        self,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        action: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve audit trail entries with filtering.

        Args:
            entity_type: Filter by entity type
            entity_id: Filter by entity ID
            start_date: Filter by start date
            end_date: Filter by end date
            action: Filter by action
            user_id: Filter by user ID

        Returns:
            List of audit trail entries
        """
        all_trails = []
        for trails in self.audit_trails.values():
            all_trails.extend(trails)

        # Apply filters
        filtered = []
        for trail in all_trails:
            # Entity type filter
            if entity_type and trail.entity_type != entity_type:
                continue

            # Entity ID filter
            if entity_id and trail.entity_id != entity_id:
                continue

            # Date range filter
            if start_date and trail.timestamp < start_date:
                continue
            if end_date and trail.timestamp > end_date:
                continue

            # Action filter
            if action and trail.action != action:
                continue

            # User filter
            if user_id and trail.user_id != user_id:
                continue

            filtered.append(
                {
                    "trail_id": trail.trail_id,
                    "entity_type": trail.entity_type,
                    "entity_id": trail.entity_id,
                    "action": trail.action,
                    "user_id": trail.user_id,
                    "timestamp": trail.timestamp.isoformat(),
                    "details": trail.details,
                    "ip_address": trail.ip_address,
                    "user_agent": trail.user_agent,
                }
            )

        # Sort by timestamp (most recent first)
        filtered.sort(key=lambda x: x["timestamp"], reverse=True)

        return filtered

    async def generate_compliance_report(
        self,
        report_type: str,
        period_start: datetime,
        period_end: datetime,
        format: str = "json",  # json, pdf, csv
    ) -> Dict[str, Any]:
        """
        Generate compliance report.

        Args:
            report_type: Type of report (aml, kyc, general)
            period_start: Report period start
            period_end: Report period end
            format: Output format

        Returns:
            Compliance report
        """
        # Collect data for report
        report_data = {
            "report_type": report_type,
            "period": {"start": period_start.isoformat(), "end": period_end.isoformat()},
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "generated_by": self.agent_id,
        }

        if report_type == "aml":
            # AML-specific metrics
            report_data.update(
                {
                    "sar_filings": await self._get_sar_metrics(period_start, period_end),
                    "ctr_filings": await self._get_ctr_metrics(period_start, period_end),
                    "customer_risk_assessments": await self._get_risk_assessment_metrics(
                        period_start, period_end
                    ),
                    "aml_training_completion": await self._get_training_metrics(
                        period_start, period_end
                    ),
                }
            )

        elif report_type == "kyc":
            # KYC-specific metrics
            report_data.update(
                {
                    "new_customers": await self._get_new_customer_metrics(period_start, period_end),
                    "kyc_reviews": await self._get_kyc_review_metrics(period_start, period_end),
                    "sanction_checks": await self._get_sanction_check_metrics(
                        period_start, period_end
                    ),
                    "pep_identifications": await self._get_pep_metrics(period_start, period_end),
                }
            )

        elif report_type == "general":
            # General compliance metrics
            report_data.update(
                {
                    "audits_completed": await self._get_audit_metrics(period_start, period_end),
                    "findings_resolved": await self._get_finding_metrics(period_start, period_end),
                    "regulatory_changes": await self._get_regulatory_change_metrics(
                        period_start, period_end
                    ),
                    "compliance_training": await self._get_training_metrics(
                        period_start, period_end
                    ),
                }
            )

        # Calculate compliance score
        report_data["compliance_score"] = await self._calculate_compliance_score(report_data)

        # Add recommendations
        report_data["recommendations"] = await self._generate_recommendations(report_data)

        return {
            "success": True,
            "report": report_data,
            "format": format,
            "report_id": f"REPORT{datetime.now(timezone.utc).strftime('%Y%m%d')}_{hashlib.md5(json.dumps(report_data).encode()).hexdigest()[:8]}",
        }

    async def _get_sar_metrics(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Get SAR filing metrics."""
        # In production, this would query SAR database
        return {
            "total_filings": 12,
            "average_days_to_file": 2.5,
            "filing_by_type": {"suspicious": 8, "structuring": 3, "other": 1},
        }

    async def _get_ctr_metrics(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Get CTR filing metrics."""
        # In production, this would query CTR database
        return {
            "total_filings": 45,
            "total_amount": 1250000,
            "average_transaction_amount": 27777.78,
        }

    async def _calculate_compliance_score(self, report_data: Dict[str, Any]) -> float:
        """Calculate overall compliance score."""
        # Simplified scoring algorithm
        # In production, this would be more sophisticated

        score = 85.0  # Base score

        # Adjust based on findings
        if "findings_resolved" in report_data:
            findings = report_data["findings_resolved"]
            open_findings = findings.get("open", {}).get("total", 0)
            if open_findings > 0:
                score -= min(open_findings * 2, 20)  # Deduct up to 20 points

        return round(max(score, 0), 2)

    async def _generate_recommendations(self, report_data: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on report data."""
        recommendations = []

        # Check for high findings
        if "findings_resolved" in report_data:
            findings = report_data["findings_resolved"]
            if findings.get("open", {}).get("high", 0) > 0:
                recommendations.append("Address high severity findings within 30 days")

        # Check for training completion
        if "compliance_training" in report_data:
            training = report_data["compliance_training"]
            if training.get("completion_rate", 100) < 90:
                recommendations.append("Increase compliance training completion to at least 90%")

        # Generic recommendations
        recommendations.append("Conduct quarterly compliance reviews")
        recommendations.append("Update policies based on regulatory changes")
        recommendations.append("Enhance monitoring systems for suspicious activities")

        return recommendations

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process audit-related requests.

        Args:
            message: AgentMessage with audit request

        Returns:
            AgentResponse with audit results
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

            if action == "create_audit":
                audit_type_str = content.get("audit_type")
                scope = content.get("scope", [])
                schedule = content.get("schedule", {})
                auditors = content.get("auditors", [])

                if not all([audit_type_str, scope]):
                    return AgentResponse(
                        success=False,
                        error="audit_type and scope are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    audit_type = AuditType(audit_type_str)
                    result = await self.create_audit(audit_type, scope, schedule, auditors)
                except ValueError:
                    result = {"success": False, "error": f"Invalid audit type: {audit_type_str}"}

            elif action == "execute_audit":
                audit_id = content.get("audit_id")

                if not audit_id:
                    return AgentResponse(
                        success=False,
                        error="audit_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.execute_audit(audit_id)

            elif action == "log_audit_trail":
                entity_type = content.get("entity_type")
                entity_id = content.get("entity_id")
                action_str = content.get("action")
                user_id = content.get("user_id")
                details = content.get("details", {})
                ip_address = content.get("ip_address")
                user_agent = content.get("user_agent")

                if not all([entity_type, entity_id, action_str, user_id]):
                    return AgentResponse(
                        success=False,
                        error="entity_type, entity_id, action, and user_id are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.log_audit_trail(
                    entity_type, entity_id, action_str, user_id, details, ip_address, user_agent
                )

            elif action == "get_audit_trail":
                entity_type = content.get("entity_type")
                entity_id = content.get("entity_id")
                start_date_str = content.get("start_date")
                end_date_str = content.get("end_date")
                action_filter = content.get("action_filter")
                user_id = content.get("user_id")

                # Parse dates
                start_date = None
                end_date = None

                if start_date_str:
                    try:
                        start_date = datetime.fromisoformat(start_date_str.replace("Z", "+00:00"))
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid start_date format",
                            agent_id=self.agent_id,
                            execution_time=(
                                datetime.now(timezone.utc) - start_time
                            ).total_seconds(),
                        )

                if end_date_str:
                    try:
                        end_date = datetime.fromisoformat(end_date_str.replace("Z", "+00:00"))
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid end_date format",
                            agent_id=self.agent_id,
                            execution_time=(
                                datetime.now(timezone.utc) - start_time
                            ).total_seconds(),
                        )

                trails = await self.get_audit_trail(
                    entity_type, entity_id, start_date, end_date, action_filter, user_id
                )

                result = {"success": True, "trails": trails, "count": len(trails)}

            elif action == "generate_report":
                report_type = content.get("report_type")
                start_date_str = content.get("start_date")
                end_date_str = content.get("end_date")
                format = content.get("format", "json")

                if not all([report_type, start_date_str, end_date_str]):
                    return AgentResponse(
                        success=False,
                        error="report_type, start_date, and end_date are required",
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

                result = await self.generate_compliance_report(
                    report_type, start_date, end_date, format
                )

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: create_audit, execute_audit, log_audit_trail, get_audit_trail, generate_report",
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
                    next_actions=["retry", "escalate_to_compliance_officer"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_audit_stats(self) -> Dict[str, Any]:
        """Get audit agent statistics."""
        total_audits = len(self.audits)

        # Count by status
        status_counts = defaultdict(int)
        for audit in self.audits.values():
            status_counts[audit["status"]] += 1

        # Count by type
        type_counts = defaultdict(int)
        for audit in self.audits.values():
            type_counts[audit["audit_type"]] += 1

        # Total findings
        total_findings = len(self.audit_findings)

        # Findings by severity
        finding_severity = defaultdict(int)
        for finding in self.audit_findings.values():
            finding_severity[finding.severity.value] += 1

        # Open findings
        open_findings = sum(1 for f in self.audit_findings.values() if f.status == "open")

        # Audit trails
        total_trails = sum(len(trails) for trails in self.audit_trails.values())

        return {
            "total_audits": total_audits,
            "audit_status_distribution": dict(status_counts),
            "audit_type_distribution": dict(type_counts),
            "total_findings": total_findings,
            "finding_severity_distribution": dict(finding_severity),
            "open_findings": open_findings,
            "total_audit_trails": total_trails,
            "regulations_tracked": len(self.regulations),
            "compliance_requirements": len(self.compliance_requirements),
        }
