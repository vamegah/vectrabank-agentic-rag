# tests/e2e/workflows/test_customer_onboarding.py
"""
End-to-end tests for customer onboarding workflow.
"""
import pytest
import asyncio
from datetime import datetime
import json
from pathlib import Path


class TestCustomerOnboardingE2E:
    """E2E tests for customer onboarding workflow."""

    @pytest.fixture
    def onboarding_test_data(self):
        """Load onboarding test scenarios."""
        test_data_path = Path(__file__).parent.parent / "scenarios" / "onboarding_scenarios.json"
        with open(test_data_path, "r") as f:
            return json.load(f)

    @pytest.mark.e2e
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "scenario", ["new_customer_account", "joint_account_opening", "business_account_setup"]
    )
    async def test_onboarding_workflow_scenarios(self, scenario, onboarding_test_data):
        """Test various onboarding scenarios."""
        # Get scenario data
        test_scenario = onboarding_test_data[scenario]

        # Mock external dependencies
        with (
            patch("src.infrastructure.azure.ai_search_client.AzureAISearchClient") as mock_search,
            patch("src.infrastructure.azure.cosmosdb_client.CosmosDBClient") as mock_db,
            patch("src.infrastructure.azure.service_bus_client.ServiceBusClient") as mock_sb,
        ):

            # Configure mocks based on scenario
            mock_search.return_value.search_documents.return_value = test_scenario["mock_documents"]
            mock_db.return_value.create_item.return_value = {"id": "new-customer-id"}
            mock_sb.return_value.send_message.return_value = None

            # Import workflow
            from src.orchestration.workflows.customer_onboarding import CustomerOnboardingWorkflow

            # Initialize workflow
            workflow = CustomerOnboardingWorkflow(
                search_client=mock_search.return_value,
                db_client=mock_db.return_value,
                message_client=mock_sb.return_value,
            )

            # Execute workflow
            result = await workflow.execute_onboarding(
                customer_data=test_scenario["input_data"],
                documents=test_scenario["uploaded_documents"],
            )

            # Verify results
            assert result["status"] == "COMPLETED"
            assert "customer_id" in result
            assert "account_numbers" in result
            assert len(result["account_numbers"]) > 0

            # Verify workflow steps
            assert result["steps_completed"] == test_scenario["expected_steps"]

            # Verify notifications were sent
            mock_sb.return_value.send_message.assert_called()

    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_onboarding_with_kyc_verification(self):
        """Test onboarding with KYC verification flow."""
        # This test simulates a real KYC verification process
        from src.agents.specialized.compliance.kyc_agent import KYCAgent
        from src.orchestration.workflows.customer_onboarding import KYCVerificationWorkflow

        # Mock document analysis
        mock_documents = [
            {
                "type": "PASSPORT",
                "content": "base64_encoded_image_or_pdf",
                "metadata": {"country": "US", "expiry_date": "2030-12-31"},
            },
            {
                "type": "PROOF_OF_ADDRESS",
                "content": "utility_bill.pdf",
                "metadata": {"address": "123 Main St, City, State"},
            },
        ]

        with patch(
            "src.agents.specialized.compliance.kyc_agent.KYCAgent.analyze_document"
        ) as mock_analyze:
            # Mock KYC analysis results
            mock_analyze.side_effect = [
                {"verified": True, "confidence": 0.95, "document_type": "PASSPORT"},
                {"verified": True, "confidence": 0.88, "document_type": "ADDRESS_PROOF"},
            ]

            # Initialize workflow
            workflow = KYCVerificationWorkflow()

            # Execute KYC verification
            kyc_result = await workflow.verify_customer(
                customer_id="CUST-E2E-001",
                documents=mock_documents,
                customer_data={"name": "John Doe", "dob": "1990-01-01"},
            )

            # Verify KYC result
            assert kyc_result["overall_status"] == "VERIFIED"
            assert kyc_result["documents_verified"] == 2
            assert kyc_result["compliance_score"] > 0.8

    @pytest.mark.e2e
    @pytest.mark.asyncio
    async def test_onboarding_error_recovery(self):
        """Test onboarding error handling and recovery."""
        from src.orchestration.workflows.customer_onboarding import CustomerOnboardingWorkflow
        from src.core.application.services.agent_orchestration import OrchestrationError

        # Mock a failing agent
        with patch(
            "src.agents.specialized.customer_service.query_handler_agent.QueryHandlerAgent"
        ) as mock_agent:
            mock_agent.return_value.process.side_effect = Exception("Database connection failed")

            workflow = CustomerOnboardingWorkflow()

            # Execute with error
            result = await workflow.execute_onboarding(
                customer_data={"name": "Test User"}, documents=[]
            )

            # Should have error recovery
            assert result["status"] in ["FAILED", "RETRYING"]
            assert "error" in result
            assert "recovery_attempts" in result

            # Verify retry logic was triggered
            if result["status"] == "RETRYING":
                assert result["recovery_attempts"] > 0
