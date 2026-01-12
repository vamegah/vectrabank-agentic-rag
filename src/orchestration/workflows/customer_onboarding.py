# Customer onboarding workflow
"""
Customer Onboarding Workflow - Complete customer onboarding process
"""
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field

from core.domain.entities.customer_entities import RiskLevel

from ...core.domain.entities.banking_entities import Customer, Account
from ...core.domain.value_objects.banking_context import BankingContext
from ..engines.workflow_engine import WorkflowDefinition, WorkflowStep

logger = logging.getLogger(__name__)


@dataclass
class CustomerOnboardingInput:
    """Input for customer onboarding workflow"""

    customer_data: Dict[str, Any]
    identity_documents: List[Dict[str, Any]]
    initial_deposit: Optional[float] = None
    requested_account_types: List[str] = field(default_factory=lambda: ["checking"])
    source_channel: str = "online"  # online, branch, mobile
    marketing_preferences: Dict[str, bool] = field(default_factory=dict)


@dataclass
class CustomerOnboardingOutput:
    """Output from customer onboarding workflow"""

    customer_id: str
    account_numbers: List[str]
    onboarding_status: str
    risk_level: RiskLevel
    kyc_status: str
    next_steps: List[str]
    estimated_completion_time: Optional[datetime] = None
    issues_detected: List[str] = field(default_factory=list)


class CustomerOnboardingWorkflow:
    """Customer onboarding workflow implementation"""

    def __init__(self, workflow_engine: Any):
        self.workflow_engine = workflow_engine
        self.workflow_id = "customer_onboarding_v1"
        self._initialize_workflow()

    async def _initialize_workflow(self) -> None:
        """Initialize the customer onboarding workflow"""
        # Define workflow steps
        steps = [
            # Step 1: Document Validation
            WorkflowStep(
                step_id="document_validation",
                agent_name="document_validation_agent",
                agent_config={
                    "required_documents": ["id_proof", "address_proof", "photo"],
                    "validation_level": "strict",
                },
                timeout_seconds=60,
                retry_count=2,
                depends_on=[],
                input_mapping={
                    "customer_data": "customer_data",
                    "identity_documents": "identity_documents",
                },
                output_mapping={
                    "validation_result": "document_validation_result",
                    "validation_score": "document_validation_score",
                },
            ),
            # Step 2: KYC Check
            WorkflowStep(
                step_id="kyc_check",
                agent_name="kyc_agent",
                agent_config={
                    "compliance_level": "standard",
                    "sanctions_check": True,
                    "pep_check": True,
                },
                timeout_seconds=90,
                retry_count=3,
                depends_on=["document_validation"],
                input_mapping={
                    "customer_data": "customer_data",
                    "validation_result": "document_validation_result",
                },
                output_mapping={
                    "kyc_status": "kyc_status",
                    "risk_score": "kyc_risk_score",
                    "flags": "kyc_flags",
                },
            ),
            # Step 3: Risk Assessment
            WorkflowStep(
                step_id="risk_assessment",
                agent_name="risk_assessment_agent",
                agent_config={"model_version": "v2", "auto_approve_threshold": 0.7},
                timeout_seconds=45,
                retry_count=2,
                depends_on=["kyc_check"],
                input_mapping={
                    "customer_data": "customer_data",
                    "kyc_risk_score": "kyc_risk_score",
                    "kyc_flags": "kyc_flags",
                },
                output_mapping={
                    "risk_level": "risk_level",
                    "risk_score": "final_risk_score",
                    "approval_required": "risk_approval_required",
                },
            ),
            # Step 4: Credit Check (if applicable)
            WorkflowStep(
                step_id="credit_check",
                agent_name="credit_check_agent",
                agent_config={"bureau": "experian", "minimum_score": 650},
                timeout_seconds=120,
                retry_count=2,
                depends_on=["risk_assessment"],
                condition="needs_credit_check",  # Custom condition
                input_mapping={"customer_data": "customer_data", "risk_level": "risk_level"},
                output_mapping={
                    "credit_score": "credit_score",
                    "credit_limit": "suggested_credit_limit",
                },
            ),
            # Step 5: Account Creation
            WorkflowStep(
                step_id="account_creation",
                agent_name="account_creation_agent",
                agent_config={"default_currency": "USD", "generate_online_banking": True},
                timeout_seconds=60,
                retry_count=3,
                depends_on=["risk_assessment", "credit_check"],
                input_mapping={
                    "customer_data": "customer_data",
                    "requested_account_types": "requested_account_types",
                    "initial_deposit": "initial_deposit",
                    "risk_level": "risk_level",
                },
                output_mapping={
                    "accounts": "created_accounts",
                    "customer_id": "generated_customer_id",
                },
            ),
            # Step 6: Fraud Check
            WorkflowStep(
                step_id="fraud_check",
                agent_name="fraud_detection_agent",
                agent_config={"check_type": "onboarding", "alert_threshold": 0.8},
                timeout_seconds=45,
                retry_count=2,
                depends_on=["account_creation"],
                input_mapping={
                    "customer_data": "customer_data",
                    "created_accounts": "created_accounts",
                    "risk_level": "risk_level",
                },
                output_mapping={
                    "fraud_score": "fraud_score",
                    "fraud_flags": "fraud_flags",
                    "requires_review": "fraud_review_required",
                },
            ),
            # Step 7: Compliance Approval
            WorkflowStep(
                step_id="compliance_approval",
                agent_name="compliance_agent",
                agent_config={"regulations": ["aml", "kfc", "gdpr"], "auto_approve": True},
                timeout_seconds=60,
                retry_count=2,
                depends_on=["fraud_check"],
                input_mapping={
                    "customer_data": "customer_data",
                    "kyc_status": "kyc_status",
                    "fraud_flags": "fraud_flags",
                    "risk_level": "risk_level",
                },
                output_mapping={
                    "compliance_status": "compliance_status",
                    "approval_level": "compliance_approval_level",
                },
            ),
            # Step 8: Welcome Communication
            WorkflowStep(
                step_id="welcome_communication",
                agent_name="communication_agent",
                agent_config={
                    "channel": "multi",
                    "templates": ["welcome_email", "welcome_sms", "postal_welcome"],
                },
                timeout_seconds=30,
                retry_count=3,
                depends_on=["compliance_approval"],
                input_mapping={
                    "customer_data": "customer_data",
                    "created_accounts": "created_accounts",
                    "compliance_status": "compliance_status",
                    "marketing_preferences": "marketing_preferences",
                },
                output_mapping={
                    "communications_sent": "communications_sent",
                    "next_actions": "customer_next_actions",
                },
            ),
            # Step 9: Integration Setup
            WorkflowStep(
                step_id="integration_setup",
                agent_name="integration_agent",
                agent_config={"systems": ["core_banking", "online_banking", "mobile_app", "crm"]},
                timeout_seconds=90,
                retry_count=2,
                depends_on=["account_creation"],
                input_mapping={
                    "customer_data": "customer_data",
                    "created_accounts": "created_accounts",
                    "generated_customer_id": "generated_customer_id",
                },
                output_mapping={
                    "integrations_completed": "system_integrations",
                    "setup_status": "integration_status",
                },
            ),
            # Step 10: Final Verification
            WorkflowStep(
                step_id="final_verification",
                agent_name="verification_agent",
                agent_config={"verification_type": "comprehensive", "generate_report": True},
                timeout_seconds=45,
                retry_count=2,
                depends_on=["welcome_communication", "integration_setup", "compliance_approval"],
                input_mapping={
                    "document_validation_result": "document_validation_result",
                    "kyc_status": "kyc_status",
                    "compliance_status": "compliance_status",
                    "fraud_score": "fraud_score",
                    "integration_status": "integration_status",
                },
                output_mapping={
                    "overall_status": "onboarding_status",
                    "verification_report": "verification_report",
                    "next_steps": "final_next_steps",
                },
            ),
        ]

        # Create workflow definition
        workflow_def = WorkflowDefinition(
            workflow_id=self.workflow_id,
            name="Customer Onboarding Workflow",
            version="1.0.0",
            description="Complete customer onboarding process including KYC, risk assessment, account creation, and compliance checks.",
            steps=steps,
            max_execution_time=600,  # 10 minutes
            error_handling_policy={
                "continue_on_error": False,
                "critical_steps": ["kyc_check", "compliance_approval"],
                "retry_policy": {"max_retries": 3, "backoff_factor": 2},
                "escalation_rules": {
                    "timeout": "notify_support",
                    "critical_error": "escalate_to_team_lead",
                },
            },
            metadata={
                "business_unit": "retail_banking",
                "regulatory_requirements": ["KYC", "AML", "GDPR"],
                "sla": "30_minutes",
                "success_rate_target": 0.95,
            },
        )

        # Register workflow
        await self.workflow_engine.register_workflow(workflow_def)

        logger.info(f"Customer onboarding workflow registered: {self.workflow_id}")

    async def onboard_customer(
        self, input_data: CustomerOnboardingInput, context: Optional[Dict[str, Any]] = None
    ) -> CustomerOnboardingOutput:
        """Execute customer onboarding workflow"""
        # Prepare workflow input
        workflow_input = {
            "customer_data": input_data.customer_data,
            "identity_documents": input_data.identity_documents,
            "initial_deposit": input_data.initial_deposit,
            "requested_account_types": input_data.requested_account_types,
            "source_channel": input_data.source_channel,
            "marketing_preferences": input_data.marketing_preferences,
            "workflow_type": "customer_onboarding",
            "timestamp": datetime.now(datetime.timezone.utc).isoformat(),
        }

        # Execute workflow
        instance = await self.workflow_engine.execute_workflow(
            self.workflow_id, workflow_input, context or {}
        )

        # Monitor execution
        onboarding_result = await self._monitor_onboarding(instance.instance_id)

        # Create output
        output = CustomerOnboardingOutput(
            customer_id=onboarding_result.get("generated_customer_id", ""),
            account_numbers=self._extract_account_numbers(
                onboarding_result.get("created_accounts", [])
            ),
            onboarding_status=onboarding_result.get("onboarding_status", "pending"),
            risk_level=RiskLevel(onboarding_result.get("risk_level", "medium")),
            kyc_status=onboarding_result.get("kyc_status", "pending"),
            next_steps=onboarding_result.get("final_next_steps", []),
            issues_detected=onboarding_result.get("issues", []),
        )

        return output

    async def _monitor_onboarding(self, instance_id: str) -> Dict[str, Any]:
        """Monitor onboarding execution and collect results"""
        max_wait_time = 600  # 10 minutes
        check_interval = 2  # seconds

        start_time = datetime.now(datetime.timezone.utc)

        while (datetime.now(datetime.timezone.utc) - start_time).total_seconds() < max_wait_time:
            instance = await self.workflow_engine.get_workflow_status(instance_id)

            if not instance:
                raise Exception("Onboarding instance not found")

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
                    results["issues"] = [instance.error_details]

                return results

            await asyncio.sleep(check_interval)

        raise TimeoutError("Onboarding workflow timed out")

    def _extract_account_numbers(self, accounts_data: List[Dict[str, Any]]) -> List[str]:
        """Extract account numbers from accounts data"""
        account_numbers = []

        if isinstance(accounts_data, list):
            for account in accounts_data:
                if isinstance(account, dict) and "account_number" in account:
                    account_numbers.append(account["account_number"])

        return account_numbers

    async def fast_track_onboarding(
        self, customer_data: Dict[str, Any], identity_documents: List[Dict[str, Any]]
    ) -> CustomerOnboardingOutput:
        """Fast-track onboarding for low-risk customers"""
        # Simplified workflow for fast-track
        input_data = CustomerOnboardingInput(
            customer_data=customer_data,
            identity_documents=identity_documents,
            source_channel="fast_track",
        )

        # Use modified context for fast-track
        context = {
            "fast_track": True,
            "risk_profile": "low",
            "skip_credit_check": True,
            "auto_approve": True,
        }

        return await self.onboard_customer(input_data, context)

    async def corporate_onboarding(
        self,
        company_data: Dict[str, Any],
        signatory_data: List[Dict[str, Any]],
        business_documents: List[Dict[str, Any]],
    ) -> CustomerOnboardingOutput:
        """Corporate customer onboarding"""
        # Corporate onboarding has additional steps
        input_data = CustomerOnboardingInput(
            customer_data={**company_data, "customer_type": "corporate"},
            identity_documents=signatory_data + business_documents,
            requested_account_types=["checking", "savings", "business_credit"],
        )

        context = {
            "customer_type": "corporate",
            "additional_checks": ["ubo", "business_registration", "tax_id"],
            "approval_workflow": "multi_level",
        }

        return await self.onboard_customer(input_data, context)

    async def get_onboarding_status(self, instance_id: str) -> Dict[str, Any]:
        """Get status of an onboarding instance"""
        instance = await self.workflow_engine.get_workflow_status(instance_id)

        if instance:
            return {
                "instance_id": instance_id,
                "status": instance.status.value,
                "current_step": self._get_current_step(instance),
                "progress": self._calculate_progress(instance),
                "output_data": instance.output_data,
                "error_details": instance.error_details,
                "started_at": instance.started_at.isoformat() if instance.started_at else None,
                "estimated_completion": self._estimate_completion(instance),
            }

        return {"instance_id": instance_id, "status": "not_found"}

    def _get_current_step(self, instance: Any) -> Optional[str]:
        """Get current step from workflow instance"""
        # Implementation would parse step_states
        return None

    def _calculate_progress(self, instance: Any) -> float:
        """Calculate progress percentage"""
        if not instance.step_states:
            return 0.0

        completed_steps = len(
            [state for state in instance.step_states.values() if state.get("status") == "completed"]
        )

        total_steps = len(instance.step_states)

        return (completed_steps / total_steps) * 100 if total_steps > 0 else 0.0

    def _estimate_completion(self, instance: Any) -> Optional[str]:
        """Estimate completion time"""
        if not instance.started_at:
            return None

        elapsed = (datetime.now(datetime.timezone.utc) - instance.started_at).total_seconds()
        progress = self._calculate_progress(instance)

        if progress > 0:
            total_estimated = elapsed * (100 / progress)
            remaining = total_estimated - elapsed

            from datetime import timedelta

            estimated_completion = datetime.now(datetime.timezone.utc) + timedelta(seconds=remaining)
            return estimated_completion.isoformat()

        return None
