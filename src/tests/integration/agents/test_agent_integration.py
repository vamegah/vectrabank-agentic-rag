# tests/integration/agents/test_agent_integration.py
"""
Integration tests for agent interactions.
"""
import pytest
import asyncio
from datetime import datetime
from unittest.mock import patch, AsyncMock


class TestAgentIntegration:
    """Integration test suite for agent interactions."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_customer_query_workflow(self, test_conversation_context):
        """Test end-to-end customer query workflow."""
        # Setup mock dependencies
        with (
            patch("azure.ai.search.aio.SearchClient") as mock_search,
            patch("azure.cosmos.aio.CosmosClient") as mock_cosmos,
            patch("openai.AsyncAzureOpenAI") as mock_openai,
        ):

            # Configure mocks
            mock_search.return_value.search.return_value = [
                {"content": "Account balance is $15,000", "score": 0.95}
            ]

            mock_container = AsyncMock()
            mock_container.read_item.return_value = test_conversation_context
            mock_cosmos.return_value.get_database_client.return_value.get_container_client.return_value = (
                mock_container
            )

            mock_openai.return_value.chat.completions.create.return_value.choices = [
                AsyncMock(message=AsyncMock(content="Your account balance is $15,000"))
            ]

            # Import and initialize agents
            from src.agents.specialized.customer_service.query_handler_agent import (
                QueryHandlerAgent,
            )
            from src.agents.specialized.operations.account_agent import AccountAgent
            from src.orchestration.workflows.customer_onboarding import CustomerQueryWorkflow

            # Initialize agents
            query_agent = QueryHandlerAgent(
                openai_client=mock_openai.return_value, search_client=mock_search.return_value
            )

            account_agent = AccountAgent(
                openai_client=mock_openai.return_value, cosmos_client=mock_cosmos.return_value
            )

            # Create workflow
            workflow = CustomerQueryWorkflow(query_agent=query_agent, account_agent=account_agent)

            # Execute workflow
            result = await workflow.execute(
                query="What's my account balance?",
                customer_id="CUST-001",
                conversation_id="CONV-001",
            )

            # Verify results
            assert "response" in result
            assert "balance" in result["response"].lower()
            assert "sources" in result
            assert len(result["sources"]) > 0

            # Verify data was retrieved
            mock_search.return_value.search.assert_called_once()
            mock_container.read_item.assert_called_once()

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_fraud_detection_integration(self):
        """Test fraud detection agent integration with transaction data."""
        from src.agents.specialized.compliance.fraud_detection_agent import FraudDetectionAgent
        from src.core.domain.entities.banking_entities import Transaction

        # Create suspicious transaction
        suspicious_transaction = Transaction(
            transaction_id="TXN-SUSP-001",
            account_id="ACC-001",
            type="DEBIT",
            amount=5000.00,
            currency="USD",
            description="International Wire Transfer",
            merchant="Unknown",
            category="TRANSFER",
            timestamp=datetime.utcnow().isoformat(),
            status="PENDING",
            location="IP: 192.168.1.100, Country: XX",
        )

        # Mock AI model response
        with patch("openai.AsyncAzureOpenAI") as mock_openai:
            mock_openai.return_value.chat.completions.create.return_value.choices = [
                AsyncMock(
                    message=AsyncMock(
                        content=json.dumps(
                            {
                                "fraud_score": 0.85,
                                "risk_level": "HIGH",
                                "reasons": [
                                    "Unusual location",
                                    "Large amount",
                                    "Suspicious merchant",
                                ],
                                "recommendation": "HOLD_AND_REVIEW",
                            }
                        )
                    )
                )
            ]

            fraud_agent = FraudDetectionAgent(openai_client=mock_openai.return_value, threshold=0.7)

            # Analyze transaction
            analysis = await fraud_agent.analyze_transaction(suspicious_transaction)

            # Verify analysis
            assert analysis["fraud_score"] > 0.7
            assert analysis["risk_level"] == "HIGH"
            assert "HOLD_AND_REVIEW" in analysis["recommendation"]
            assert len(analysis["reasons"]) > 0

    @pytest.mark.integration
    @pytest.mark.slow
    @pytest.mark.asyncio
    async def test_rag_integration_with_multiple_agents(self, banking_documents):
        """Test RAG integration with multiple specialized agents."""
        from src.retrieval.vector_store.azure_ai_search import AzureAISearchVectorStore
        from src.agents.specialized.knowledge.document_retrieval_agent import DocumentRetrievalAgent
        from src.agents.specialized.knowledge.policy_agent import PolicyAgent

        # Mock vector store
        with patch("azure.ai.search.aio.SearchClient") as mock_search:
            # Setup mock responses for different queries
            def mock_search_side_effect(*args, **kwargs):
                query = kwargs.get("search_text", "")
                if "account" in query.lower():
                    return [
                        {
                            "id": "DOC-001",
                            "content": "Account opening requires ID verification...",
                            "score": 0.92,
                        }
                    ]
                elif "loan" in query.lower():
                    return [
                        {
                            "id": "DOC-002",
                            "content": "Loan applications need credit score 650+...",
                            "score": 0.88,
                        }
                    ]
                return []

            mock_search.return_value.search.side_effect = mock_search_side_effect

            # Initialize vector store
            vector_store = AzureAISearchVectorStore(
                endpoint="https://test.search.windows.net",
                index_name="test-index",
                credential="test-key",
            )

            # Initialize agents
            doc_agent = DocumentRetrievalAgent(vector_store=vector_store)
            policy_agent = PolicyAgent(vector_store=vector_store)

            # Test document retrieval for account query
            account_docs = await doc_agent.retrieve_documents(
                query="How to open a new account?", filters={"document_type": "PROCEDURE"}, top_k=3
            )

            assert len(account_docs) > 0
            assert "account" in account_docs[0]["content"].lower()

            # Test policy retrieval for loan query
            loan_policies = await policy_agent.get_relevant_policies(
                query="What are loan requirements?", department="LENDING"
            )

            assert len(loan_policies) > 0
            assert "loan" in loan_policies[0]["content"].lower()
