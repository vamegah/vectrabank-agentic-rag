# Test Configuration and Fixtures
"""Pytest configuration and shared fixtures"""
import pytest
import asyncio
from unittest.mock import Mock, AsyncMock


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests"""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def mock_kernel():
    """Mock Semantic Kernel"""
    kernel = Mock()
    kernel.invoke_prompt = AsyncMock(return_value="Mock response")
    kernel.add_service = Mock()
    kernel.add_plugin = Mock()
    return kernel


@pytest.fixture
def mock_cosmos_service():
    """Mock Cosmos DB service"""
    service = Mock()
    service.initialize = AsyncMock()
    service.save_agent_state = AsyncMock(return_value=True)
    service.get_agent_state = AsyncMock(return_value={"status": "active"})
    service.save_conversation = AsyncMock(return_value=True)
    service.get_conversation = AsyncMock(return_value={
        "conversation_id": "test",
        "messages": []
    })
    service.delete_conversation = AsyncMock(return_value=True)
    service.close = AsyncMock()
    return service


@pytest.fixture
def mock_redis_service():
    """Mock Redis cache service"""
    service = Mock()
    service.get = AsyncMock(return_value=None)
    service.set = AsyncMock(return_value=True)
    service.delete = AsyncMock(return_value=True)
    service.exists = AsyncMock(return_value=False)
    service.get_agent_state = AsyncMock(return_value=None)
    service.set_agent_state = AsyncMock(return_value=True)
    service.get_conversation = AsyncMock(return_value=None)
    service.set_conversation = AsyncMock(return_value=True)
    service.close = AsyncMock()
    return service


@pytest.fixture
def mock_search_service():
    """Mock Azure Search service"""
    service = Mock()
    service.search = AsyncMock(return_value=[
        {
            "id": "doc_1",
            "title": "Test Document",
            "content": "Test content",
            "score": 0.9,
            "document_type": "policy",
            "category": "accounts"
        }
    ])
    service.upload_documents = AsyncMock(return_value=True)
    service.create_index = Mock()
    return service


@pytest.fixture
def mock_embedding_service():
    """Mock embedding service"""
    service = Mock()
    service.generate_embedding = AsyncMock(return_value=[0.1] * 1536)
    service.generate_embeddings = AsyncMock(return_value=[[0.1] * 1536, [0.2] * 1536])
    return service


@pytest.fixture
def mock_rag_service():
    """Mock RAG service"""
    service = Mock()
    service.retrieve_and_generate = AsyncMock(return_value={
        "response": "Generated response",
        "sources": [{"title": "Test", "content": "...", "score": 0.9}],
        "confidence": 0.85,
        "num_sources": 1
    })
    service.index_document = AsyncMock(return_value=True)
    return service


@pytest.fixture
def sample_conversation():
    """Sample conversation data"""
    return {
        "conversation_id": "conv_001",
        "user_id": "user_123",
        "messages": [
            {"role": "user", "content": "Hello", "timestamp": "2024-01-01T00:00:00Z"},
            {"role": "assistant", "content": "Hi! How can I help?", "timestamp": "2024-01-01T00:00:01Z"}
        ],
        "metadata": {"customer_id": "cust_123"},
        "created_at": "2024-01-01T00:00:00Z"
    }


@pytest.fixture
def sample_documents():
    """Sample documents for testing"""
    return [
        {
            "id": "doc_1",
            "title": "Savings Account Policy",
            "content": "Requirements for opening a savings account: Valid ID, proof of address, minimum deposit $25",
            "document_type": "policy",
            "category": "accounts",
            "content_vector": [0.1] * 1536
        },
        {
            "id": "doc_2",
            "title": "Loan Application Guide",
            "content": "To apply for a loan: Check eligibility, submit application, provide documents",
            "document_type": "guide",
            "category": "loans",
            "content_vector": [0.2] * 1536
        }
    ]


@pytest.fixture
def mock_chat_request():
    """Mock chat request"""
    class MockRequest:
        message = "What is my account balance?"
        context = {
            "customer_id": "cust_123",
            "user_id": "user_123",
            "conversation_id": "conv_001"
        }
    return MockRequest()
