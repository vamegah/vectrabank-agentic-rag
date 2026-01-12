# Loan application workflow
"""
Loan Application Workflow - End-to-end loan processing
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum

from orchestration.engines.workflow_engine import WorkflowStep


logger = logging.getLogger(__name__)


class LoanStatus(Enum):
    """Loan application status"""

    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    CONDITIONAL_APPROVAL = "conditional_approval"
    DISBURSED = "disbursed"
    CANCELLED = "cancelled"


@dataclass
class LoanApplicationInput:
    """Input for loan application workflow"""

    applicant_data: Dict[str, Any]
    loan_details: Dict[str, Any]
    supporting_documents: List[Dict[str, Any]]
    collateral_info: Optional[Dict[str, Any]] = None
    co_applicants: List[Dict[str, Any]] = field(default_factory=list)
    purpose_of_loan: str = "personal"
    requested_amount: float = 0.0
    loan_term_months: int = 60


@dataclass
class LoanApplicationOutput:
    """Output from loan application workflow"""

    application_id: str
    loan_status: LoanStatus
    approved_amount: Optional[float] = None
    interest_rate: Optional[float] = None
    loan_term: Optional[int] = None
    conditions: List[str] = field(default_factory=list)
    rejection_reason: Optional[str] = None
    next_steps: List[str] = field(default_factory=list)
    estimated_processing_time: Optional[str] = None


class LoanApplicationWorkflow:
    """Loan application workflow implementation"""

    def __init__(self, workflow_engine: Any):
        self.workflow_engine = workflow_engine
        self.workflow_id = "loan_application_v1"
        self._initialize_workflow()

    async def _initialize_workflow(self) -> None:
        """Initialize the loan application workflow"""
        # Define workflow steps
        steps = [
            # Step 1: Application Validation
            WorkflowStep(
                step_id="application_validation",
                agent_name="validation_agent",
                agent_config={
                    "validate_fields": ["applicant_info", "loan_amount", "loan_purpose"],
                    "check_completeness": True,
                },
                timeout_seconds=30,
                retry_count=2,
                depends_on=[],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "loan_details": "loan_details",
                    "supporting_documents": "supporting_documents",
                },
                output_mapping={
                    "validation_result": "application_validation_result",
                    "missing_fields": "validation_missing_fields",
                },
            ),
            # Step 2: Credit Assessment
            WorkflowStep(
                step_id="credit_assessment",
                agent_name="credit_assessment_agent",
                agent_config={
                    "credit_bureaus": ["experian", "equifax", "transunion"],
                    "minimum_score": 680,
                    "debt_to_income_max": 0.43,
                },
                timeout_seconds=120,
                retry_count=3,
                depends_on=["application_validation"],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "loan_details": "loan_details",
                    "co_applicants": "co_applicants",
                },
                output_mapping={
                    "credit_score": "applicant_credit_score",
                    "credit_report": "credit_report_summary",
                    "recommendation": "credit_recommendation",
                },
            ),
            # Step 3: Income Verification
            WorkflowStep(
                step_id="income_verification",
                agent_name="income_verification_agent",
                agent_config={
                    "verification_methods": ["document_analysis", "employer_verification"],
                    "minimum_income_multiple": 3.0,
                },
                timeout_seconds=90,
                retry_count=2,
                depends_on=["credit_assessment"],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "supporting_documents": "supporting_documents",
                    "loan_details": "loan_details",
                },
                output_mapping={
                    "verified_income": "monthly_verified_income",
                    "income_stability": "income_stability_score",
                    "verification_status": "income_verification_status",
                },
            ),
            # Step 4: Collateral Evaluation
            WorkflowStep(
                step_id="collateral_evaluation",
                agent_name="collateral_agent",
                agent_config={"valuation_method": "automated", "loan_to_value_max": 0.8},
                timeout_seconds=60,
                retry_count=2,
                depends_on=["application_validation"],
                condition="has_collateral",
                input_mapping={
                    "collateral_info": "collateral_info",
                    "loan_details": "loan_details",
                },
                output_mapping={
                    "collateral_value": "estimated_collateral_value",
                    "ltv_ratio": "loan_to_value_ratio",
                    "collateral_risk": "collateral_risk_score",
                },
            ),
            # Step 5: Risk Scoring
            WorkflowStep(
                step_id="risk_scoring",
                agent_name="risk_scoring_agent",
                agent_config={
                    "model_version": "loan_risk_v3",
                    "risk_categories": ["credit", "income", "collateral", "application"],
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["credit_assessment", "income_verification", "collateral_evaluation"],
                input_mapping={
                    "credit_score": "applicant_credit_score",
                    "monthly_verified_income": "monthly_verified_income",
                    "loan_to_value_ratio": "loan_to_value_ratio",
                    "applicant_data": "applicant_data",
                },
                output_mapping={
                    "risk_score": "overall_risk_score",
                    "risk_level": "risk_level",
                    "risk_factors": "key_risk_factors",
                },
            ),
            # Step 6: Pricing Calculation
            WorkflowStep(
                step_id="pricing_calculation",
                agent_name="pricing_agent",
                agent_config={
                    "base_rate": 0.05,
                    "risk_adjustment": True,
                    "market_conditions": True,
                },
                timeout_seconds=30,
                retry_count=2,
                depends_on=["risk_scoring"],
                input_mapping={
                    "risk_score": "overall_risk_score",
                    "loan_details": "loan_details",
                    "applicant_data": "applicant_data",
                },
                output_mapping={
                    "interest_rate": "calculated_interest_rate",
                    "apr": "annual_percentage_rate",
                    "monthly_payment": "estimated_monthly_payment",
                },
            ),
            # Step 7: Fraud Detection
            WorkflowStep(
                step_id="fraud_detection",
                agent_name="fraud_detection_agent",
                agent_config={
                    "check_type": "loan_application",
                    "identity_theft_check": True,
                    "application_fraud_check": True,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["application_validation"],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "supporting_documents": "supporting_documents",
                    "co_applicants": "co_applicants",
                },
                output_mapping={
                    "fraud_score": "application_fraud_score",
                    "fraud_indicators": "fraud_indicators",
                    "recommended_action": "fraud_recommendation",
                },
            ),
            # Step 8: Compliance Check
            WorkflowStep(
                step_id="compliance_check",
                agent_name="compliance_agent",
                agent_config={
                    "regulations": ["tila", "resp", "hmda", "fair_lending"],
                    "auto_escalate": True,
                },
                timeout_seconds=45,
                retry_count=2,
                depends_on=["fraud_detection"],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "loan_details": "loan_details",
                    "fraud_indicators": "fraud_indicators",
                },
                output_mapping={
                    "compliance_status": "compliance_check_status",
                    "regulatory_flags": "regulatory_flags",
                    "disclosure_requirements": "required_disclosures",
                },
            ),
            # Step 9: Underwriting Decision
            WorkflowStep(
                step_id="underwriting_decision",
                agent_name="underwriting_agent",
                agent_config={
                    "decision_model": "automated_underwriting_system",
                    "auto_approve_threshold": 0.85,
                    "auto_reject_threshold": 0.4,
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=["risk_scoring", "pricing_calculation", "compliance_check"],
                input_mapping={
                    "overall_risk_score": "overall_risk_score",
                    "calculated_interest_rate": "calculated_interest_rate",
                    "regulatory_flags": "regulatory_flags",
                    "credit_recommendation": "credit_recommendation",
                },
                output_mapping={
                    "decision": "underwriting_decision",
                    "decision_reason": "decision_reasoning",
                    "conditions": "approval_conditions",
                    "recommended_amount": "recommended_loan_amount",
                },
            ),
            # Step 10: Approval Workflow
            WorkflowStep(
                step_id="approval_workflow",
                agent_name="approval_agent",
                agent_config={
                    "approval_levels": ["auto", "team_lead", "manager", "committee"],
                    "escalation_rules": "risk_based",
                },
                timeout_seconds=120,
                retry_count=3,
                depends_on=["underwriting_decision"],
                input_mapping={
                    "underwriting_decision": "underwriting_decision",
                    "risk_level": "risk_level",
                    "loan_details": "loan_details",
                },
                output_mapping={
                    "final_decision": "loan_decision",
                    "approved_amount": "final_approved_amount",
                    "approver": "approval_authority",
                    "approval_notes": "approval_notes",
                },
            ),
            # Step 11: Document Generation
            WorkflowStep(
                step_id="document_generation",
                agent_name="document_agent",
                agent_config={
                    "required_docs": ["loan_agreement", "disclosures", "payment_schedule"],
                    "format": "pdf",
                },
                timeout_seconds=90,
                retry_count=3,
                depends_on=["approval_workflow"],
                condition="is_approved",
                input_mapping={
                    "applicant_data": "applicant_data",
                    "loan_details": "loan_details",
                    "final_approved_amount": "final_approved_amount",
                    "calculated_interest_rate": "calculated_interest_rate",
                },
                output_mapping={
                    "generated_documents": "loan_documents",
                    "signature_required": "signature_requirements",
                    "document_status": "document_generation_status",
                },
            ),
            # Step 12: Customer Notification
            WorkflowStep(
                step_id="customer_notification",
                agent_name="communication_agent",
                agent_config={
                    "notification_types": ["email", "sms", "portal"],
                    "templates": {
                        "approved": "loan_approved_template",
                        "rejected": "loan_rejected_template",
                        "conditional": "conditional_approval_template",
                    },
                },
                timeout_seconds=30,
                retry_count=3,
                depends_on=["approval_workflow"],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "loan_decision": "loan_decision",
                    "final_approved_amount": "final_approved_amount",
                },
                output_mapping={
                    "notifications_sent": "customer_notifications",
                    "next_steps": "customer_next_steps",
                    "follow_up_required": "follow_up_required",
                },
            ),
            # Step 13: System Integration
            WorkflowStep(
                step_id="system_integration",
                agent_name="integration_agent",
                agent_config={
                    "systems": ["core_banking", "loan_servicing", "document_management", "crm"]
                },
                timeout_seconds=60,
                retry_count=3,
                depends_on=["document_generation", "customer_notification"],
                input_mapping={
                    "applicant_data": "applicant_data",
                    "loan_details": "loan_details",
                    "loan_decision": "loan_decision",
                    "loan_documents": "loan_documents",
                },
                output_mapping={
                    "integrations_completed": "system_integrations",
                    "application_id": "generated_application_id",
                    "integration_status": "system_integration_status",
                },
            ),
        ]

        # Create workflow definition
        from ..engines.workflow_engine import WorkflowDefinition

        workflow_def = WorkflowDefinition(
            workflow_id=self.workflow_id,
            name="Loan Application Workflow",
            version="1.0.0",
            description="End-to-end loan application processing including credit assessment, risk scoring, underwriting, and approval.",
            steps=steps,
            max_execution_time=900,  # 15 minutes
            error_handling_policy={
                "continue_on_error": False,
                "critical_steps": ["credit_assessment", "underwriting_decision"],
                "retry_policy": {"max_retries": 3, "backoff_factor": 2},
                "escalation_rules": {
                    "manual_review_threshold": 0.6,
                    "committee_review_threshold": 0.8,
                },
            },
            metadata={
                "business_unit": "lending",
                "loan_types": ["personal", "auto", "mortgage", "business"],
                "sla": "24_hours",
                "regulatory_requirements": ["TILA", "RESPA", "Fair Lending"],
            },
        )

        # Register workflow
        await self.workflow_engine.register_workflow(workflow_def)

        logger.info(f"Loan application workflow registered: {self.workflow_id}")

    async def submit_loan_application(
        self, input_data: LoanApplicationInput, context: Optional[Dict[str, Any]] = None
    ) -> LoanApplicationOutput:
        """Submit and process a loan application"""
        # Prepare workflow input
        workflow_input = {
            "applicant_data": input_data.applicant_data,
            "loan_details": {
                **input_data.loan_details,
                "requested_amount": input_data.requested_amount,
                "loan_term_months": input_data.loan_term_months,
                "purpose": input_data.purpose_of_loan,
            },
            "supporting_documents": input_data.supporting_documents,
            "collateral_info": input_data.collateral_info,
            "co_applicants": input_data.co_applicants,
            "application_timestamp": datetime.utcnow().isoformat(),
        }

        # Execute workflow
        instance = await self.workflow_engine.execute_workflow(
            self.workflow_id, workflow_input, context or {}
        )

        # Monitor processing
        loan_result = await self._monitor_loan_processing(instance.instance_id)

        # Create output
        loan_status = self._map_decision_to_status(loan_result.get("loan_decision"))

        output = LoanApplicationOutput(
            application_id=loan_result.get("generated_application_id", ""),
            loan_status=loan_status,
            approved_amount=loan_result.get("final_approved_amount"),
            interest_rate=loan_result.get("calculated_interest_rate"),
            loan_term=input_data.loan_term_months,
            conditions=loan_result.get("approval_conditions", []),
            rejection_reason=(
                loan_result.get("decision_reasoning")
                if loan_status == LoanStatus.REJECTED
                else None
            ),
            next_steps=loan_result.get("customer_next_steps", []),
            estimated_processing_time=self._estimate_processing_time(loan_result),
        )

        return output

    async def _monitor_loan_processing(self, instance_id: str) -> Dict[str, Any]:
        """Monitor loan processing execution"""
        max_wait_time = 900  # 15 minutes
        check_interval = 5  # seconds

        start_time = datetime.now(timezone.utc)

        while (datetime.now(timezone.utc) - start_time).total_seconds() < max_wait_time:
            instance = await self.workflow_engine.get_workflow_status(instance_id)

            if not instance:
                raise Exception("Loan processing instance not found")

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

        raise TimeoutError("Loan processing workflow timed out")

    def _map_decision_to_status(self, decision: Optional[str]) -> LoanStatus:
        """Map underwriting decision to loan status"""
        if not decision:
            return LoanStatus.UNDER_REVIEW

        decision_lower = decision.lower()

        if "approved" in decision_lower:
            return LoanStatus.APPROVED
        elif "rejected" in decision_lower or "denied" in decision_lower:
            return LoanStatus.REJECTED
        elif "conditional" in decision_lower:
            return LoanStatus.CONDITIONAL_APPROVAL
        elif "pending" in decision_lower:
            return LoanStatus.UNDER_REVIEW
        else:
            return LoanStatus.UNDER_REVIEW

    def _estimate_processing_time(self, loan_result: Dict[str, Any]) -> Optional[str]:
        """Estimate remaining processing time"""
        # This would be based on business rules and historical data
        status = loan_result.get("status")

        if status == "completed":
            return "Completed"

        # Simple estimation based on current step
        current_step = loan_result.get("current_step", "")

        if "credit_assessment" in current_step:
            return "2-4 hours"
        elif "underwriting_decision" in current_step:
            return "1-2 business days"
        elif "approval_workflow" in current_step:
            return "1-3 business days"
        else:
            return "Processing"

    async def fast_track_loan(
        self, applicant_data: Dict[str, Any], loan_details: Dict[str, Any], credit_score: float
    ) -> LoanApplicationOutput:
        """Fast-track loan for existing customers with good credit"""
        input_data = LoanApplicationInput(
            applicant_data=applicant_data,
            loan_details=loan_details,
            supporting_documents=[],  # Simplified for fast-track
        )

        context = {
            "fast_track": True,
            "existing_customer": True,
            "credit_score": credit_score,
            "auto_approve_threshold": 750,
            "skip_document_verification": True,
        }

        return await self.submit_loan_application(input_data, context)

    async def get_loan_status(self, application_id: str) -> Dict[str, Any]:
        """Get status of a loan application"""
        # In production, this would query from database
        # For now, check if there's an active workflow instance

        # This is a simplified implementation
        return {
            "application_id": application_id,
            "status": "under_review",
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "estimated_decision_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        }

    async def pre_qualify_loan(
        self, applicant_data: Dict[str, Any], loan_amount: float, loan_purpose: str
    ) -> Dict[str, Any]:
        """Pre-qualification check without full application"""
        # Simplified pre-qualification using parallel execution
        from ..patterns.parallel_orchestration import ParallelOrchestrator

        # Create agents for parallel checks
        # (In production, these would be real agent instances)

        # Simulate parallel checks
        credit_check = {"success": True, "credit_score": 720}
        income_check = {"success": True, "monthly_income": 5000}
        debt_check = {"success": True, "dti_ratio": 0.35}

        # Calculate pre-qualification result
        pre_qualified = (
            credit_check["success"]
            and income_check["success"]
            and debt_check["success"]
            and credit_check["credit_score"] >= 680
            and debt_check["dti_ratio"] <= 0.43
        )

        return {
            "pre_qualified": pre_qualified,
            "estimated_approval_amount": loan_amount if pre_qualified else 0,
            "estimated_interest_rate": 0.065 if pre_qualified else None,
            "confidence_score": 0.85 if pre_qualified else 0.3,
            "next_steps": (
                ["submit_full_application"] if pre_qualified else ["improve_credit_score"]
            ),
        }
