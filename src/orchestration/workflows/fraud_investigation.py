# Fraud investigation workflow
"""
Fraud Investigation Workflow - Investigate and respond to suspected fraud
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from ...core.domain.entities.banking_entities import Transaction
from ...core.domain.value_objects.banking_context import FraudSeverity

logger = logging.getLogger(__name__)


class InvestigationStatus(Enum):
    """Fraud investigation status"""

    INITIATED = "initiated"
    IN_PROGRESS = "in_progress"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    CLOSED = "closed"
    FALSE_POSITIVE = "false_positive"


class FraudType(Enum):
    """Types of fraud"""

    ACCOUNT_TAKEOVER = "account_takeover"
    TRANSACTION_FRAUD = "transaction_fraud"
    APPLICATION_FRAUD = "application_fraud"
    INSIDER_THREAT = "insider_threat"
    MONEY_LAUNDERING = "money_laundering"
    PHISHING = "phishing"


@dataclass
class FraudAlertInput:
    """Input for fraud investigation workflow"""

    alert_id: str
    alert_type: FraudType
    severity: FraudSeverity
    customer_id: Optional[str] = None
    account_number: Optional[str] = None
    transaction_ids: List[str] = field(default_factory=list)
    alert_data: Dict[str, Any] = field(default_factory=dict)
    detection_source: str = "automated"
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class InvestigationOutput:
    """Output from fraud investigation"""

    investigation_id: str
    status: InvestigationStatus
    fraud_confirmed: bool
    fraud_type: Optional[FraudType] = None
    affected_accounts: List[str] = field(default_factory=list)
    estimated_loss: Optional[float] = None
    actions_taken: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    resolution_summary: Optional[str] = None
    case_closed: bool = False


class FraudInvestigationWorkflow:
    """Fraud investigation workflow implementation"""

    def __init__(self, workflow_engine: Any):
        self.workflow_engine = workflow_engine
        self.workflow_id = "fraud_investigation_v1"
        self._initialize_workflow()

    async def _initialize_workflow(self) -> None:
        """Initialize the fraud investigation workflow"""
        from ..engines.workflow_engine import WorkflowDefinition, WorkflowStep

        # Define workflow steps
        steps = [
            # Step 1: Alert Triage
            WorkflowStep(
                step_id="alert_triage",
                agent_name="fraud_triage_agent",
                agent_config={
                    "priority_calculation": True,
                    "auto_escalation": True,
                    "risk_threshold": 0.7,
                },
                timeout_seconds=30,
                retry_count=2,
                depends_on=[],
                input_mapping={
                    "alert_data": "alert_data",
                    "severity": "severity",
                    "alert_type": "alert_type",
                },
                output_mapping={
                    "investigation_priority": "investigation_priority",
                    "risk_score": "triage_risk_score",
                    "initial_assessment": "triage_assessment",
                },
            ),
            # Step 2: Customer Profile Analysis
            WorkflowStep(
                step_id="customer_analysis",
                agent_name="customer_analysis_agent",
                agent_config={
                    "analysis_depth": "comprehensive",
                    "historical_patterns": True,
                    "behavioral_analysis": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["alert_triage"],
                input_mapping={"customer_id": "customer_id", "alert_data": "alert_data"},
                output_mapping={
                    "customer_risk_profile": "customer_risk_profile",
                    "behavioral_anomalies": "behavioral_anomalies",
                    "historical_context": "historical_fraud_context",
                },
            ),
            # Step 3: Transaction Analysis
            WorkflowStep(
                step_id="transaction_analysis",
                agent_name="transaction_analysis_agent",
                agent_config={
                    "pattern_detection": True,
                    "network_analysis": True,
                    "velocity_checks": True,
                },
                timeout_seconds=90,
                retry_count=2,
                depends_on=["alert_triage"],
                input_mapping={
                    "transaction_ids": "transaction_ids",
                    "account_number": "account_number",
                    "alert_data": "alert_data",
                },
                output_mapping={
                    "suspicious_transactions": "suspicious_transactions",
                    "fraud_pattern": "detected_fraud_pattern",
                    "transaction_network": "transaction_network_map",
                },
            ),
            # Step 4: Device & Location Analysis
            WorkflowStep(
                step_id="device_analysis",
                agent_name="device_analysis_agent",
                agent_config={
                    "device_fingerprinting": True,
                    "location_analysis": True,
                    "proxy_detection": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["alert_triage"],
                input_mapping={"alert_data": "alert_data", "transaction_ids": "transaction_ids"},
                output_mapping={
                    "device_risk": "device_risk_score",
                    "location_anomalies": "location_anomalies",
                    "session_analysis": "session_analysis",
                },
            ),
            # Step 5: Cross-Channel Analysis
            WorkflowStep(
                step_id="cross_channel_analysis",
                agent_name="cross_channel_agent",
                agent_config={
                    "channels": ["online", "mobile", "atm", "branch"],
                    "correlation_window": "24h",
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["customer_analysis", "transaction_analysis"],
                input_mapping={
                    "customer_id": "customer_id",
                    "alert_data": "alert_data",
                    "suspicious_transactions": "suspicious_transactions",
                },
                output_mapping={
                    "channel_correlations": "cross_channel_correlations",
                    "multi_channel_risk": "multi_channel_risk_score",
                    "attack_vector": "suspected_attack_vector",
                },
            ),
            # Step 6: External Intelligence
            WorkflowStep(
                step_id="external_intelligence",
                agent_name="intelligence_agent",
                agent_config={
                    "data_sources": ["dark_web", "threat_intel", "fraud_networks"],
                    "real_time_checks": True,
                },
                timeout_seconds=120,
                retry_count=3,
                depends_on=["alert_triage"],
                input_mapping={
                    "customer_data": "customer_data",
                    "transaction_data": "transaction_data",
                    "alert_data": "alert_data",
                },
                output_mapping={
                    "external_indicators": "external_risk_indicators",
                    "threat_intel": "threat_intelligence",
                    "breach_data": "data_breach_checks",
                },
            ),
            # Step 7: Risk Scoring & Assessment
            WorkflowStep(
                step_id="risk_assessment",
                agent_name="fraud_risk_agent",
                agent_config={"model_version": "fraud_risk_v2", "ensemble_scoring": True},
                timeout_seconds=45,
                retry_count=2,
                depends_on=[
                    "customer_analysis",
                    "transaction_analysis",
                    "device_analysis",
                    "cross_channel_analysis",
                    "external_intelligence",
                ],
                input_mapping={
                    "triage_risk_score": "triage_risk_score",
                    "behavioral_anomalies": "behavioral_anomalies",
                    "suspicious_transactions": "suspicious_transactions",
                    "device_risk_score": "device_risk_score",
                    "external_risk_indicators": "external_risk_indicators",
                },
                output_mapping={
                    "composite_risk_score": "final_fraud_risk_score",
                    "confidence_level": "investigation_confidence",
                    "fraud_likelihood": "fraud_probability",
                },
            ),
            # Step 8: Immediate Action Determination
            WorkflowStep(
                step_id="action_determination",
                agent_name="action_agent",
                agent_config={
                    "action_framework": "fraud_response",
                    "auto_actions": True,
                    "escalation_rules": True,
                },
                timeout_seconds=30,
                retry_count=2,
                depends_on=["risk_assessment"],
                input_mapping={
                    "final_fraud_risk_score": "final_fraud_risk_score",
                    "investigation_priority": "investigation_priority",
                    "suspected_attack_vector": "suspected_attack_vector",
                },
                output_mapping={
                    "immediate_actions": "recommended_immediate_actions",
                    "account_controls": "account_control_measures",
                    "escalation_level": "required_escalation_level",
                },
            ),
            # Step 9: Case Management
            WorkflowStep(
                step_id="case_management",
                agent_name="case_management_agent",
                agent_config={
                    "case_creation": True,
                    "evidence_collection": True,
                    "timeline_building": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["action_determination"],
                input_mapping={
                    "alert_data": "alert_data",
                    "final_fraud_risk_score": "final_fraud_risk_score",
                    "recommended_immediate_actions": "recommended_immediate_actions",
                },
                output_mapping={
                    "case_id": "fraud_case_id",
                    "case_summary": "case_summary",
                    "evidence_collected": "collected_evidence",
                    "investigation_timeline": "investigation_timeline",
                },
            ),
            # Step 10: Regulatory Reporting
            WorkflowStep(
                step_id="regulatory_reporting",
                agent_name="regulatory_agent",
                agent_config={"regulations": ["sar", "ctr", "aml"], "auto_filing": True},
                timeout_seconds=90,
                retry_count=3,
                depends_on=["case_management"],
                condition="requires_regulatory_reporting",
                input_mapping={
                    "alert_data": "alert_data",
                    "case_summary": "case_summary",
                    "collected_evidence": "collected_evidence",
                },
                output_mapping={
                    "reports_generated": "regulatory_reports",
                    "filing_requirements": "regulatory_filing_requirements",
                    "compliance_status": "regulatory_compliance_status",
                },
            ),
            # Step 11: Customer Communication
            WorkflowStep(
                step_id="customer_communication",
                agent_name="communication_agent",
                agent_config={
                    "communication_plan": "fraud_response",
                    "channels": ["phone", "email", "sms"],
                    "templates": "fraud_notification",
                },
                timeout_seconds=45,
                retry_count=3,
                depends_on=["action_determination"],
                input_mapping={
                    "customer_id": "customer_id",
                    "recommended_immediate_actions": "recommended_immediate_actions",
                    "fraud_case_id": "fraud_case_id",
                },
                output_mapping={
                    "communications_sent": "customer_communications",
                    "customer_response": "customer_response_status",
                    "next_contact": "next_customer_contact",
                },
            ),
            # Step 12: Recovery Actions
            WorkflowStep(
                step_id="recovery_actions",
                agent_name="recovery_agent",
                agent_config={
                    "recovery_methods": ["funds_recovery", "account_recovery", "fraud_reversal"],
                    "partner_coordination": True,
                },
                timeout_seconds=120,
                retry_count=3,
                depends_on=["case_management"],
                condition="fraud_confirmed",
                input_mapping={
                    "suspicious_transactions": "suspicious_transactions",
                    "estimated_loss": "estimated_loss",
                    "fraud_case_id": "fraud_case_id",
                },
                output_mapping={
                    "recovery_actions": "funds_recovery_actions",
                    "recovery_status": "recovery_status",
                    "recovered_amount": "amount_recovered",
                },
            ),
            # Step 13: Investigation Resolution
            WorkflowStep(
                step_id="investigation_resolution",
                agent_name="resolution_agent",
                agent_config={
                    "resolution_criteria": "fraud_investigation",
                    "closure_approval": True,
                    "report_generation": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["regulatory_reporting", "customer_communication", "recovery_actions"],
                input_mapping={
                    "case_summary": "case_summary",
                    "final_fraud_risk_score": "final_fraud_risk_score",
                    "collected_evidence": "collected_evidence",
                    "recovery_status": "recovery_status",
                },
                output_mapping={
                    "resolution": "investigation_resolution",
                    "fraud_confirmed": "fraud_confirmed_flag",
                    "resolution_summary": "resolution_summary",
                    "lessons_learned": "investigation_lessons",
                },
            ),
            # Step 14: Feedback Loop
            WorkflowStep(
                step_id="feedback_loop",
                agent_name="feedback_agent",
                agent_config={
                    "model_retraining": True,
                    "rule_optimization": True,
                    "false_positive_analysis": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["investigation_resolution"],
                input_mapping={
                    "investigation_resolution": "investigation_resolution",
                    "fraud_confirmed_flag": "fraud_confirmed_flag",
                    "investigation_lessons": "investigation_lessons",
                },
                output_mapping={
                    "model_updates": "fraud_model_updates",
                    "rule_adjustments": "detection_rule_adjustments",
                    "feedback_applied": "feedback_implementation_status",
                },
            ),
        ]

        # Create workflow definition
        workflow_def = WorkflowDefinition(
            workflow_id=self.workflow_id,
            name="Fraud Investigation Workflow",
            version="1.0.0",
            description="Comprehensive fraud investigation including analysis, containment, recovery, and reporting.",
            steps=steps,
            max_execution_time=1800,  # 30 minutes
            error_handling_policy={
                "continue_on_error": True,  # Continue even if some steps fail
                "critical_steps": ["action_determination", "customer_communication"],
                "retry_policy": {"max_retries": 3, "backoff_factor": 2},
                "escalation_rules": {
                    "high_risk": "immediate_human_intervention",
                    "regulatory_required": "compliance_team",
                },
            },
            metadata={
                "business_unit": "fraud_operations",
                "sla": "2_hours",
                "regulatory_requirements": ["SAR", "AML", "Reg E"],
                "confidentiality_level": "high",
            },
        )

        # Register workflow
        await self.workflow_engine.register_workflow(workflow_def)

        logger.info(f"Fraud investigation workflow registered: {self.workflow_id}")

    async def investigate_fraud_alert(
        self, alert_input: FraudAlertInput, context: Optional[Dict[str, Any]] = None
    ) -> InvestigationOutput:
        """Initiate fraud investigation for an alert"""
        # Prepare workflow input
        workflow_input = {
            "alert_id": alert_input.alert_id,
            "alert_type": alert_input.alert_type.value,
            "severity": alert_input.severity.value,
            "customer_id": alert_input.customer_id,
            "account_number": alert_input.account_number,
            "transaction_ids": alert_input.transaction_ids,
            "alert_data": alert_input.alert_data,
            "detection_source": alert_input.detection_source,
            "timestamp": alert_input.timestamp.isoformat(),
        }

        # Add context for investigation
        investigation_context = {
            **(context or {}),
            "investigation_type": "fraud_alert",
            "response_time": datetime.now(timezone.utc).isoformat(),
            "investigation_team": "automated_system",
        }

        # Execute workflow
        instance = await self.workflow_engine.execute_workflow(
            self.workflow_id, workflow_input, investigation_context
        )

        # Monitor investigation
        investigation_result = await self._monitor_investigation(instance.instance_id)

        # Create output
        output = InvestigationOutput(
            investigation_id=investigation_result.get("fraud_case_id", ""),
            status=self._map_status(investigation_result.get("investigation_resolution")),
            fraud_confirmed=investigation_result.get("fraud_confirmed_flag", False),
            fraud_type=alert_input.alert_type,
            affected_accounts=self._extract_affected_accounts(investigation_result),
            estimated_loss=investigation_result.get("estimated_loss"),
            actions_taken=investigation_result.get("recommended_immediate_actions", []),
            recommendations=investigation_result.get("investigation_lessons", []),
            resolution_summary=investigation_result.get("resolution_summary"),
            case_closed=investigation_result.get("investigation_resolution") == "closed",
        )

        return output

    async def _monitor_investigation(self, instance_id: str) -> Dict[str, Any]:
        """Monitor fraud investigation execution"""
        max_wait_time = 1800  # 30 minutes
        check_interval = 10  # seconds

        start_time = datetime.now(timezone.utc)

        while (datetime.now(timezone.utc) - start_time).total_seconds() < max_wait_time:
            instance = await self.workflow_engine.get_workflow_status(instance_id)

            if not instance:
                raise Exception("Investigation instance not found")

            if instance.status.value in ["completed", "failed", "cancelled"]:
                # Compile results
                results = {
                    **instance.output_data,
                    "status": instance.status.value,
                    "instance_id": instance_id,
                    "completed_at": (
                        instance.completed_at.isoformat() if instance.completed_at else None
                    ),
                }

                if instance.status.value == "failed":
                    results["error"] = instance.error_details

                return results

            await asyncio.sleep(check_interval)

        raise TimeoutError("Fraud investigation workflow timed out")

    def _map_status(self, resolution: Optional[str]) -> InvestigationStatus:
        """Map resolution to investigation status"""
        if not resolution:
            return InvestigationStatus.IN_PROGRESS

        resolution_lower = resolution.lower()

        if "closed" in resolution_lower:
            return InvestigationStatus.CLOSED
        elif "resolved" in resolution_lower:
            return InvestigationStatus.RESOLVED
        elif "false" in resolution_lower or "positive" in resolution_lower:
            return InvestigationStatus.FALSE_POSITIVE
        elif "escalated" in resolution_lower:
            return InvestigationStatus.ESCALATED
        else:
            return InvestigationStatus.IN_PROGRESS

    def _extract_affected_accounts(self, investigation_result: Dict[str, Any]) -> List[str]:
        """Extract affected accounts from investigation results"""
        accounts = []

        # Check various result fields for account information
        if "suspicious_transactions" in investigation_result:
            for tx in investigation_result["suspicious_transactions"]:
                if isinstance(tx, dict) and "account_number" in tx:
                    accounts.append(tx["account_number"])

        if "account_number" in investigation_result:
            accounts.append(investigation_result["account_number"])

        # Remove duplicates
        return list(set(accounts))

    async def initiate_rapid_response(self, alert_input: FraudAlertInput) -> InvestigationOutput:
        """Rapid response for high-severity fraud alerts"""
        # Use simplified workflow for rapid response
        rapid_context = {
            "rapid_response": True,
            "auto_actions": True,
            "bypass_approvals": True,
            "sla": "15_minutes",
        }

        return await self.investigate_fraud_alert(alert_input, rapid_context)

    async def batch_investigation(
        self, alert_inputs: List[FraudAlertInput]
    ) -> List[InvestigationOutput]:
        """Batch investigation for multiple alerts"""
        # Use parallel orchestration for batch processing
        from ..patterns.parallel_orchestration import ParallelOrchestrator

        investigations = []

        # Process in batches of 5
        batch_size = 5
        for i in range(0, len(alert_inputs), batch_size):
            batch = alert_inputs[i : i + batch_size]

            # Process batch in parallel
            tasks = []
            for alert_input in batch:
                task = asyncio.create_task(self.investigate_fraud_alert(alert_input))
                tasks.append(task)

            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            # Collect successful investigations
            for result in batch_results:
                if isinstance(result, InvestigationOutput):
                    investigations.append(result)
                elif isinstance(result, Exception):
                    logger.error(f"Batch investigation failed: {result}")

        return investigations

    async def get_investigation_summary(self, case_id: str) -> Dict[str, Any]:
        """Get summary of a fraud investigation"""
        # In production, this would query from database
        # For now, return mock data

        return {
            "case_id": case_id,
            "status": "in_progress",
            "risk_score": 0.75,
            "investigation_stage": "transaction_analysis",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "assigned_analyst": "AI_System",
            "estimated_completion": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
        }
