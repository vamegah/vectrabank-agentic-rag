# tests/conftest.py
"""
Pytest configuration and shared fixtures for VectraBank test suite
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Dict, Any, Generator
import json
import os
from datetime import datetime, timedelta

# Configure test environment
os.environ["ENVIRONMENT"] = "testing"
os.environ["AZURE_OPENAI_API_KEY"] = "test-key"
os.environ["AZURE_AI_SEARCH_KEY"] = "test-search-key"


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
def mock_azure_config():
    """Mock Azure configuration for testing."""
    return {
        "openai_endpoint": "https://test.openai.azure.com/",
        "openai_deployment": "gpt-4-test",
        "ai_search_endpoint": "https://test.search.windows.net",
        "cosmosdb_endpoint": "https://test.cosmos.azure.com:443/",
        "service_bus_connection": "Endpoint=sb://test.servicebus.windows.net/;",
    }


@pytest.fixture
def banking_customer():
    """Sample banking customer data."""
    return {
        "customer_id": "CUST-001",
        "name": "John Doe",
        "email": "john.doe@email.com",
        "accounts": ["ACC-001", "ACC-002"],
        "risk_profile": "MODERATE",
        "kyc_status": "VERIFIED",
        "last_login": datetime.utcnow().isoformat(),
    }


@pytest.fixture
def bank_account_data():
    """Sample bank account data."""
    return {
        "account_id": "ACC-001",
        "customer_id": "CUST-001",
        "account_type": "CHECKING",
        "balance": 15000.75,
        "currency": "USD",
        "status": "ACTIVE",
        "opened_date": "2023-01-15",
        "last_transaction": datetime.utcnow().isoformat(),
    }


@pytest.fixture
def banking_transaction():
    """Sample transaction data."""
    return {
        "transaction_id": "TXN-001",
        "account_id": "ACC-001",
        "type": "DEBIT",
        "amount": 250.50,
        "currency": "USD",
        "description": "POS Purchase - Amazon",
        "merchant": "Amazon Inc.",
        "category": "SHOPPING",
        "timestamp": datetime.utcnow().isoformat(),
        "status": "COMPLETED",
    }


@pytest.fixture
def banking_documents():
    """Sample banking documents for RAG testing."""
    return [
        {
            "id": "DOC-001",
            "title": "Account Opening Procedures",
            "content": "To open a new account, customers must provide government-issued ID and proof of address...",
            "document_type": "PROCEDURE",
            "department": "OPERATIONS",
            "effective_date": "2024-01-01",
            "tags": ["account", "onboarding", "compliance"],
        },
        {
            "id": "DOC-002",
            "title": "Loan Application Policy",
            "content": "Loan applications require credit score above 650 and debt-to-income ratio below 40%...",
            "document_type": "POLICY",
            "department": "LENDING",
            "effective_date": "2024-02-01",
            "tags": ["loan", "credit", "policy"],
        },
    ]


@pytest.fixture
def agent_configuration():
    """Agent configuration for testing."""
    return {
        "coordinator_agent": {
            "model": "gpt-4",
            "temperature": 0.1,
            "max_tokens": 1000,
            "timeout": 30,
        },
        "query_handler_agent": {
            "model": "gpt-4",
            "temperature": 0.2,
            "max_tokens": 500,
            "timeout": 20,
        },
        "fraud_detection_agent": {
            "model": "gpt-4",
            "temperature": 0.0,
            "max_tokens": 300,
            "timeout": 15,
        },
    }


@pytest.fixture
def mock_semantic_kernel():
    """Mock Semantic Kernel for testing."""
    with patch("semantic_kernel.Kernel") as mock_kernel:
        mock_kernel.add_plugin = MagicMock()
        mock_kernel.add_service = MagicMock()
        mock_kernel.invoke = AsyncMock(return_value="Mocked response")
        yield mock_kernel


@pytest.fixture
def mock_azure_ai_search():
    """Mock Azure AI Search client."""
    with patch("azure.search.documents.aio.SearchClient") as mock_client:
        mock_client.search = AsyncMock()
        mock_client.search.return_value = [
            {
                "id": "1",
                "content": "Test document content",
                "score": 0.95,
                "metadata": {"source": "test.pdf"},
            }
        ]
        yield mock_client


@pytest.fixture
def mock_cosmosdb_client():
    """Mock Cosmos DB client."""
    with patch("azure.cosmos.aio.CosmosClient") as mock_client:
        mock_container = AsyncMock()
        mock_container.read_item = AsyncMock(return_value={"id": "test", "state": "active"})
        mock_container.upsert_item = AsyncMock(return_value={"id": "test"})
        mock_container.query_items = AsyncMock(return_value=[])
        mock_client.get_database_client = MagicMock(
            return_value=MagicMock(get_container_client=MagicMock(return_value=mock_container))
        )
        yield mock_client


@pytest.fixture
def test_conversation_context():
    """Test conversation context for agent testing."""
    return {
        "conversation_id": "CONV-001",
        "customer_id": "CUST-001",
        "session_start": datetime.utcnow().isoformat(),
        "messages": [
            {
                "role": "user",
                "content": "What's my account balance?",
                "timestamp": datetime.utcnow().isoformat(),
            }
        ],
        "agent_state": {
            "current_agent": "query_handler",
            "previous_agents": [],
            "context_retrieved": True,
        },
    }


@pytest.fixture
def performance_test_config():
    """Configuration for performance testing."""
    return {
        "load_test": {
            "users": 100,
            "spawn_rate": 10,
            "duration": 300,  # seconds
            "endpoints": [
                "/api/v1/chat",
                "/api/v1/agents/query",
            ],
        },
        "stress_test": {
            "users": 1000,
            "spawn_rate": 100,
            "duration": 600,
        },
    }


# Custom markers for test categorization
def pytest_configure(config):
    config.addinivalue_line("markers", "unit: mark test as a unit test")
    config.addinivalue_line("markers", "integration: mark test as an integration test")
    config.addinivalue_line("markers", "e2e: mark test as an end-to-end test")
    config.addinivalue_line("markers", "performance: mark test as a performance test")
    config.addinivalue_line("markers", "slow: mark test as slow-running")
    config.addinivalue_line("markers", "security: mark test as security-focused")


# Test utilities
class TestUtilities:
    """Utility class for test helpers."""

    @staticmethod
    def assert_agent_response(response: Dict[str, Any], expected_fields: list):
        """Assert agent response contains expected fields."""
        for field in expected_fields:
            assert field in response, f"Missing field: {field}"

    @staticmethod
    def create_mock_agent_response(agent_type: str, content: str):
        """Create a standardized mock agent response."""
        return {
            "agent_id": f"{agent_type}_001",
            "agent_type": agent_type,
            "response": content,
            "timestamp": datetime.utcnow().isoformat(),
            "confidence": 0.95,
            "sources": [],
        }

    @staticmethod
    def load_test_data(filename: str) -> Dict:
        """Load test data from JSON file."""
        test_data_dir = os.path.join(os.path.dirname(__file__), "data")
        filepath = os.path.join(test_data_dir, filename)
        with open(filepath, "r") as f:
            return json.load(f)
