# Complaint resolution workflow
"""
Complaint Resolution Workflow - Handle customer complaints end-to-end
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from core.domain.entities.customer_entities import ComplaintSeverity


logger = logging.getLogger(__name__)


class ComplaintStatus(Enum):
    """Complaint status"""

    RECEIVED = "received"
    ACKNOWLEDGED = "acknowledged"
    IN_PROGRESS = "in_progress"
    ESCALATED = "escalated"
    RESOLVED = "resolved"
    CLOSED = "closed"
    REOPENED = "reopened"


class ComplaintCategory(Enum):
    """Complaint categories"""

    ACCOUNT_ISSUE = "account_issue"
    TRANSACTION_PROBLEM = "transaction_problem"
    SERVICE_QUALITY = "service_quality"
    BILLING_DISPUTE = "billing_dispute"
    FRAUD_CONCERN = "fraud_concern"
    PRIVACY_ISSUE = "privacy_issue"
    REGULATORY = "regulatory"
    OTHER = "other"


@dataclass
class ComplaintInput:
    """Input for complaint resolution workflow"""

    customer_id: str
    complaint_text: str
    category: ComplaintCategory
    severity: ComplaintSeverity
    related_accounts: List[str] = field(default_factory=list)
    supporting_documents: List[Dict[str, Any]] = field(default_factory=list)
    preferred_contact_method: str = "email"
    requested_resolution: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ResolutionOutput:
    """Output from complaint resolution"""

    complaint_id: str
    status: ComplaintStatus
    assigned_agent: str
    estimated_resolution_time: Optional[str] = None
    resolution_summary: Optional[str] = None
    customer_satisfaction_score: Optional[float] = None
    compensation_offered: Optional[Dict[str, Any]] = None
    follow_up_required: bool = False
    root_cause_analysis: Optional[Dict[str, Any]] = None
    preventive_measures: List[str] = field(default_factory=list)


class ComplaintResolutionWorkflow:
    """Complaint resolution workflow implementation"""

    def __init__(self, workflow_engine: Any):
        self.workflow_engine = workflow_engine
        self.workflow_id = "complaint_resolution_v1"
        self._initialize_workflow()

    async def _initialize_workflow(self) -> None:
        """Initialize the complaint resolution workflow"""
        from ..engines.workflow_engine import WorkflowDefinition, WorkflowStep

        # Define workflow steps
        steps = [
            # Step 1: Complaint Intake & Classification
            WorkflowStep(
                step_id="complaint_intake",
                agent_name="intake_agent",
                agent_config={
                    "classification_model": "complaint_classifier_v2",
                    "sentiment_analysis": True,
                    "urgency_detection": True,
                },
                timeout_seconds=30,
                retry_count=2,
                depends_on=[],
                input_mapping={
                    "complaint_text": "complaint_text",
                    "category": "category",
                    "severity": "severity",
                },
                output_mapping={
                    "classified_category": "final_category",
                    "sentiment_score": "customer_sentiment",
                    "urgency_level": "complaint_urgency",
                    "key_issues": "identified_issues",
                },
            ),
            # Step 2: Customer Profile Analysis
            WorkflowStep(
                step_id="customer_analysis",
                agent_name="customer_analysis_agent",
                agent_config={
                    "relationship_value": True,
                    "complaint_history": True,
                    "preference_analysis": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["complaint_intake"],
                input_mapping={
                    "customer_id": "customer_id",
                    "related_accounts": "related_accounts",
                },
                output_mapping={
                    "customer_value_tier": "customer_tier",
                    "complaint_frequency": "historical_complaint_count",
                    "preferred_channels": "customer_preferences",
                    "escalation_risk": "customer_escalation_risk",
                },
            ),
            # Step 3: Initial Response Generation
            WorkflowStep(
                step_id="initial_response",
                agent_name="response_agent",
                agent_config={
                    "response_templates": "complaint_acknowledgement",
                    "personalization_level": "high",
                    "empathy_scoring": True,
                },
                timeout_seconds=30,
                retry_count=3,
                depends_on=["complaint_intake"],
                input_mapping={
                    "customer_id": "customer_id",
                    "complaint_text": "complaint_text",
                    "customer_sentiment": "customer_sentiment",
                    "preferred_contact_method": "preferred_contact_method",
                },
                output_mapping={
                    "acknowledgement_message": "initial_response",
                    "response_channel": "response_delivery_channel",
                    "empathy_score": "response_empathy_score",
                },
            ),
            # Step 4: Root Cause Analysis
            WorkflowStep(
                step_id="root_cause_analysis",
                agent_name="analysis_agent",
                agent_config={
                    "analysis_method": "five_whys",
                    "system_integration": True,
                    "process_mapping": True,
                },
                timeout_seconds=90,
                retry_count=2,
                depends_on=["complaint_intake"],
                input_mapping={
                    "complaint_text": "complaint_text",
                    "identified_issues": "identified_issues",
                    "related_accounts": "related_accounts",
                    "supporting_documents": "supporting_documents",
                },
                output_mapping={
                    "root_cause": "identified_root_cause",
                    "contributing_factors": "contributing_factors",
                    "process_gaps": "process_gaps_identified",
                    "system_issues": "system_related_issues",
                },
            ),
            # Step 5: Resolution Planning
            WorkflowStep(
                step_id="resolution_planning",
                agent_name="planning_agent",
                agent_config={
                    "resolution_framework": "customer_first",
                    "compensation_calculator": True,
                    "sla_compliance": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["root_cause_analysis"],
                input_mapping={
                    "complaint_urgency": "complaint_urgency",
                    "identified_root_cause": "identified_root_cause",
                    "customer_tier": "customer_tier",
                    "requested_resolution": "requested_resolution",
                },
                output_mapping={
                    "resolution_plan": "proposed_resolution",
                    "compensation_offered": "suggested_compensation",
                    "estimated_timeline": "resolution_timeline",
                    "required_approvals": "approval_requirements",
                },
            ),
            # Step 6: Multi-Channel Coordination
            WorkflowStep(
                step_id="channel_coordination",
                agent_name="coordination_agent",
                agent_config={
                    "channels": ["phone", "email", "chat", "social_media"],
                    "consistency_check": True,
                    "escalation_paths": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["initial_response"],
                input_mapping={
                    "customer_preferences": "customer_preferences",
                    "complaint_urgency": "complaint_urgency",
                    "customer_escalation_risk": "customer_escalation_risk",
                },
                output_mapping={
                    "channel_strategy": "multi_channel_strategy",
                    "escalation_path": "defined_escalation_path",
                    "coordination_plan": "channel_coordination_plan",
                },
            ),
            # Step 7: Regulatory Compliance Check
            WorkflowStep(
                step_id="regulatory_check",
                agent_name="regulatory_agent",
                agent_config={
                    "regulations": ["cfpb", "reg_e", "reg_z", "udap"],
                    "auto_reporting": True,
                    "disclosure_requirements": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["complaint_intake"],
                condition="requires_regulatory_check",
                input_mapping={
                    "complaint_text": "complaint_text",
                    "category": "final_category",
                    "severity": "severity",
                },
                output_mapping={
                    "regulatory_flags": "regulatory_compliance_flags",
                    "reporting_requirements": "regulatory_reporting_needs",
                    "disclosure_obligations": "required_disclosures",
                },
            ),
            # Step 8: Resolution Execution
            WorkflowStep(
                step_id="resolution_execution",
                agent_name="execution_agent",
                agent_config={
                    "action_tracking": True,
                    "system_updates": True,
                    "customer_confirmation": True,
                },
                timeout_seconds=120,
                retry_count=3,
                depends_on=["resolution_planning"],
                input_mapping={
                    "proposed_resolution": "proposed_resolution",
                    "suggested_compensation": "suggested_compensation",
                    "related_accounts": "related_accounts",
                    "customer_id": "customer_id",
                },
                output_mapping={
                    "actions_completed": "resolution_actions",
                    "system_updates_made": "system_changes",
                    "execution_status": "resolution_execution_status",
                    "customer_confirmation": "customer_confirmation_received",
                },
            ),
            # Step 9: Quality Assurance
            WorkflowStep(
                step_id="quality_assurance",
                agent_name="qa_agent",
                agent_config={
                    "quality_metrics": ["accuracy", "timeliness", "completeness"],
                    "customer_satisfaction_prediction": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["resolution_execution"],
                input_mapping={
                    "resolution_actions": "resolution_actions",
                    "proposed_resolution": "proposed_resolution",
                    "resolution_execution_status": "resolution_execution_status",
                },
                output_mapping={
                    "qa_score": "resolution_quality_score",
                    "improvement_opportunities": "qa_improvement_areas",
                    "satisfaction_prediction": "predicted_satisfaction",
                },
            ),
            # Step 10: Customer Follow-up
            WorkflowStep(
                step_id="customer_followup",
                agent_name="followup_agent",
                agent_config={
                    "followup_strategy": "tiered_approach",
                    "satisfaction_survey": True,
                    "relationship_recovery": True,
                },
                timeout_seconds=60,
                retry_count=3,
                depends_on=["quality_assurance"],
                input_mapping={
                    "customer_id": "customer_id",
                    "resolution_actions": "resolution_actions",
                    "predicted_satisfaction": "predicted_satisfaction",
                    "customer_preferences": "customer_preferences",
                },
                output_mapping={
                    "followup_plan": "customer_followup_plan",
                    "satisfaction_survey": "satisfaction_survey_sent",
                    "recovery_actions": "relationship_recovery_actions",
                },
            ),
            # Step 11: Feedback Collection & Analysis
            WorkflowStep(
                step_id="feedback_analysis",
                agent_name="feedback_agent",
                agent_config={
                    "sentiment_analysis": True,
                    "theme_extraction": True,
                    "trend_identification": True,
                },
                timeout_seconds=90,
                retry_count=2,
                depends_on=["customer_followup"],
                input_mapping={
                    "complaint_text": "complaint_text",
                    "resolution_actions": "resolution_actions",
                    "customer_sentiment": "customer_sentiment",
                    "satisfaction_survey": "satisfaction_survey_sent",
                },
                output_mapping={
                    "feedback_summary": "customer_feedback_summary",
                    "improvement_themes": "identified_improvement_themes",
                    "trend_analysis": "complaint_trend_analysis",
                },
            ),
            # Step 12: Process Improvement
            WorkflowStep(
                step_id="process_improvement",
                agent_name="improvement_agent",
                agent_config={
                    "improvement_framework": "continuous_improvement",
                    "impact_analysis": True,
                    "implementation_planning": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["feedback_analysis"],
                input_mapping={
                    "identified_root_cause": "identified_root_cause",
                    "process_gaps_identified": "process_gaps_identified",
                    "identified_improvement_themes": "identified_improvement_themes",
                    "complaint_trend_analysis": "complaint_trend_analysis",
                },
                output_mapping={
                    "improvement_recommendations": "process_improvement_recommendations",
                    "implementation_plan": "improvement_implementation_plan",
                    "expected_impact": "improvement_expected_impact",
                },
            ),
            # Step 13: Case Closure
            WorkflowStep(
                step_id="case_closure",
                agent_name="closure_agent",
                agent_config={
                    "closure_criteria": "complaint_resolution",
                    "documentation_requirements": True,
                    "archival_process": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["quality_assurance", "customer_followup", "process_improvement"],
                input_mapping={
                    "resolution_actions": "resolution_actions",
                    "customer_confirmation_received": "customer_confirmation_received",
                    "resolution_quality_score": "resolution_quality_score",
                },
                output_mapping={
                    "closure_decision": "case_closure_decision",
                    "closure_summary": "case_closure_summary",
                    "archival_status": "case_archival_status",
                    "retention_period": "record_retention_period",
                },
            ),
            # Step 14: Reporting & Analytics
            WorkflowStep(
                step_id="reporting_analytics",
                agent_name="analytics_agent",
                agent_config={
                    "report_types": ["management", "regulatory", "operational"],
                    "dashboard_updates": True,
                    "kpi_tracking": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["case_closure"],
                input_mapping={
                    "case_closure_summary": "case_closure_summary",
                    "complaint_trend_analysis": "complaint_trend_analysis",
                    "process_improvement_recommendations": "process_improvement_recommendations",
                },
                output_mapping={
                    "reports_generated": "analytical_reports",
                    "kpi_updates": "updated_performance_kpis",
                    "dashboard_data": "dashboard_updates",
                },
            ),
        ]

        # Create workflow definition
        workflow_def = WorkflowDefinition(
            workflow_id=self.workflow_id,
            name="Complaint Resolution Workflow",
            version="1.0.0",
            description="End-to-end complaint resolution process including analysis, resolution, follow-up, and process improvement.",
            steps=steps,
            max_execution_time=14400,  # 4 hours
            error_handling_policy={
                "continue_on_error": True,
                "critical_steps": ["initial_response", "resolution_execution"],
                "retry_policy": {"max_retries": 3, "backoff_factor": 2},
                "escalation_rules": {
                    "high_severity": "immediate_escalation",
                    "regulatory_complaint": "compliance_team",
                },
            },
            metadata={
                "business_unit": "customer_service",
                "sla": "48_hours",
                "regulatory_requirements": ["CFPB", "Regulation E"],
                "customer_satisfaction_target": 0.9,
            },
        )

        # Register workflow
        await self.workflow_engine.register_workflow(workflow_def)

        logger.info(f"Complaint resolution workflow registered: {self.workflow_id}")

    async def submit_complaint(
        self, complaint_input: ComplaintInput, context: Optional[Dict[str, Any]] = None
    ) -> ResolutionOutput:
        """Submit and process a customer complaint"""
        # Prepare workflow input
        workflow_input = {
            "customer_id": complaint_input.customer_id,
            "complaint_text": complaint_input.complaint_text,
            "category": complaint_input.category.value,
            "severity": complaint_input.severity.value,
            "related_accounts": complaint_input.related_accounts,
            "supporting_documents": complaint_input.supporting_documents,
            "preferred_contact_method": complaint_input.preferred_contact_method,
            "requested_resolution": complaint_input.requested_resolution,
            "timestamp": complaint_input.timestamp.isoformat(),
        }

        # Add context for resolution
        resolution_context = {
            **(context or {}),
            "workflow_type": "complaint_resolution",
            "submission_channel": "customer_portal",
            "priority_level": complaint_input.severity.value,
        }

        # Execute workflow
        instance = await self.workflow_engine.execute_workflow(
            self.workflow_id, workflow_input, resolution_context
        )

        # Monitor resolution
        resolution_result = await self._monitor_resolution(instance.instance_id)

        # Create output
        output = ResolutionOutput(
            complaint_id=resolution_result.get("case_id", ""),
            status=self._map_complaint_status(resolution_result.get("case_closure_decision")),
            assigned_agent=resolution_result.get("assigned_agent", "AI_System"),
            estimated_resolution_time=self._estimate_resolution_time(resolution_result),
            resolution_summary=resolution_result.get("case_closure_summary"),
            customer_satisfaction_score=resolution_result.get("predicted_satisfaction"),
            compensation_offered=resolution_result.get("suggested_compensation"),
            follow_up_required=resolution_result.get("customer_followup_plan") is not None,
            root_cause_analysis=resolution_result.get("identified_root_cause"),
            preventive_measures=resolution_result.get("process_improvement_recommendations", []),
        )

        return output

    async def _monitor_resolution(self, instance_id: str) -> Dict[str, Any]:
        """Monitor complaint resolution execution"""
        max_wait_time = 14400  # 4 hours
        check_interval = 30  # seconds

        start_time = datetime.now(timezone.utc)

        while (datetime.now(timezone.utc) - start_time).total_seconds() < max_wait_time:
            instance = await self.workflow_engine.get_workflow_status(instance_id)

            if not instance:
                raise Exception("Resolution instance not found")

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

        raise TimeoutError("Complaint resolution workflow timed out")

    def _map_complaint_status(self, closure_decision: Optional[str]) -> ComplaintStatus:
        """Map closure decision to complaint status"""
        if not closure_decision:
            return ComplaintStatus.IN_PROGRESS

        closure_lower = closure_decision.lower()

        if "closed" in closure_lower:
            return ComplaintStatus.CLOSED
        elif "resolved" in closure_lower:
            return ComplaintStatus.RESOLVED
        elif "escalated" in closure_lower:
            return ComplaintStatus.ESCALATED
        elif "reopened" in closure_lower:
            return ComplaintStatus.REOPENED
        else:
            return ComplaintStatus.IN_PROGRESS

    def _estimate_resolution_time(self, resolution_result: Dict[str, Any]) -> Optional[str]:
        """Estimate remaining resolution time"""
        status = resolution_result.get("status")

        if status == "completed":
            return "Completed"

        # Estimate based on current step and severity
        current_step = resolution_result.get("current_step", "")
        severity = resolution_result.get("severity", "medium")

        if "initial_response" in current_step:
            return "Within 2 hours"
        elif "root_cause_analysis" in current_step:
            if severity == "high":
                return "Within 4 hours"
            else:
                return "Within 24 hours"
        elif "resolution_execution" in current_step:
            return "1-2 business days"
        else:
            return "In progress"

    async def expedite_complaint(self, complaint_input: ComplaintInput) -> ResolutionOutput:
        """Expedited processing for high-severity complaints"""
        expedite_context = {
            "expedited": True,
            "priority_handling": True,
            "escalation_path": "direct_to_supervisor",
            "sla": "4_hours",
        }

        return await self.submit_complaint(complaint_input, expedite_context)

    async def batch_process_complaints(
        self, complaint_inputs: List[ComplaintInput]
    ) -> List[ResolutionOutput]:
        """Batch process multiple complaints"""
        # Use parallel orchestration for batch processing
        from ..patterns.parallel_orchestration import ParallelOrchestrator

        resolutions = []

        # Process in batches of 10
        batch_size = 10
        for i in range(0, len(complaint_inputs), batch_size):
            batch = complaint_inputs[i : i + batch_size]

            # Process batch in parallel
            tasks = []
            for complaint_input in batch:
                task = asyncio.create_task(self.submit_complaint(complaint_input))
                tasks.append(task)

            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            # Collect successful resolutions
            for result in batch_results:
                if isinstance(result, ResolutionOutput):
                    resolutions.append(result)
                elif isinstance(result, Exception):
                    logger.error(f"Batch complaint processing failed: {result}")

        return resolutions

    async def get_complaint_status(self, complaint_id: str) -> Dict[str, Any]:
        """Get status of a complaint"""
        # In production, this would query from database
        # For now, return mock data

        return {
            "complaint_id": complaint_id,
            "status": "in_progress",
            "current_stage": "root_cause_analysis",
            "assigned_agent": "AI_System",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "estimated_resolution": (datetime.now(timezone.utc) + timedelta(hours=12)).isoformat(),
            "customer_satisfaction_prediction": 0.85,
        }
