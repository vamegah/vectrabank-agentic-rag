# Integration Tests for Orchestration
"""Integration tests for multi-agent orchestration"""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.core.application.services.enhanced_orchestration_service import EnhancedSKOrchestrationService


@pytest.mark.asyncio
class TestEnhancedOrchestration:
    """Test Enhanced Orchestration Service"""
    
    async def test_process_chat_request(self):
        """Test complete chat request processing"""
        with patch('src.core.application.services.enhanced_orchestration_service.KernelFactory'), \
             patch('src.core.application.services.enhanced_orchestration_service.CosmosDBService') as mock_cosmos, \
             patch('src.core.application.services.enhanced_orchestration_service.RedisCacheService') as mock_redis, \
             patch('src.core.application.services.enhanced_orchestration_service.RAGService') as mock_rag:
            
            mock_cosmos.return_value.initialize = AsyncMock()
            mock_redis.return_value.get = AsyncMock(return_value=None)
            mock_redis.return_value.set = AsyncMock(return_value=True)
            mock_cosmos.return_value.save_conversation = AsyncMock(return_value=True)
            mock_cosmos.return_value.get_conversation = AsyncMock(return_value=None)
            
            service = EnhancedSKOrchestrationService()
            
            # Mock router
            service.router.route_query = AsyncMock(return_value={
                "target_agent": "account_agent",
                "confidence": 0.9,
                "reasoning": "Account query"
            })
            
            # Mock agent
            service.agents["account_agent"].process = AsyncMock(return_value={
                "response": "Your balance is $1000",
                "execution_time": 0.5
            })
            
            class MockRequest:
                message = "What is my balance?"
                context = {"customer_id": "123"}
            
            result = await service.process_chat_request(MockRequest())
            
            assert result["response"] == "Your balance is $1000"
            assert result["agent_type"] == "account_agent"
            assert result["confidence_score"] == 0.9
    
    async def test_rag_query_processing(self):
        """Test RAG-enabled query processing"""
        with patch('src.core.application.services.enhanced_orchestration_service.KernelFactory'), \
             patch('src.core.application.services.enhanced_orchestration_service.CosmosDBService') as mock_cosmos, \
             patch('src.core.application.services.enhanced_orchestration_service.RedisCacheService') as mock_redis, \
             patch('src.core.application.services.enhanced_orchestration_service.RAGService') as mock_rag:
            
            mock_cosmos.return_value.initialize = AsyncMock()
            mock_redis.return_value.get = AsyncMock(return_value=None)
            mock_redis.return_value.set = AsyncMock(return_value=True)
            mock_cosmos.return_value.save_conversation = AsyncMock(return_value=True)
            mock_cosmos.return_value.get_conversation = AsyncMock(return_value=None)
            
            mock_rag.return_value.retrieve_and_generate = AsyncMock(return_value={
                "response": "Requirements: ID, proof of address",
                "sources": [{"title": "Policy", "content": "...", "score": 0.9}],
                "confidence": 0.85
            })
            
            service = EnhancedSKOrchestrationService()
            service.router.route_query = AsyncMock(return_value={
                "target_agent": "document_agent",
                "confidence": 0.9,
                "reasoning": "Document query"
            })
            
            class MockRequest:
                message = "What are the requirements for opening an account?"
                context = {}
            
            result = await service.process_chat_request(MockRequest())
            
            assert "Requirements" in result["response"]
            assert len(result["sources"]) > 0
            assert result["metadata"]["used_rag"] is True
    
    async def test_conversation_persistence(self):
        """Test conversation saving and retrieval"""
        with patch('src.core.application.services.enhanced_orchestration_service.KernelFactory'), \
             patch('src.core.application.services.enhanced_orchestration_service.CosmosDBService') as mock_cosmos, \
             patch('src.core.application.services.enhanced_orchestration_service.RedisCacheService') as mock_redis, \
             patch('src.core.application.services.enhanced_orchestration_service.RAGService'):
            
            mock_cosmos.return_value.initialize = AsyncMock()
            mock_redis.return_value.get_conversation = AsyncMock(return_value=None)
            mock_redis.return_value.set_conversation = AsyncMock(return_value=True)
            
            conversation_data = {
                "conversation_id": "conv_001",
                "messages": [{"role": "user", "content": "Hello"}],
                "user_id": "user_123"
            }
            mock_cosmos.return_value.get_conversation = AsyncMock(return_value=conversation_data)
            
            service = EnhancedSKOrchestrationService()
            await service.initialize()
            
            result = await service.get_conversation_history("conv_001")
            
            assert result["conversation_id"] == "conv_001"
            assert len(result["messages"]) == 1
    
    async def test_cache_hit(self):
        """Test cache hit scenario"""
        with patch('src.core.application.services.enhanced_orchestration_service.KernelFactory'), \
             patch('src.core.application.services.enhanced_orchestration_service.CosmosDBService') as mock_cosmos, \
             patch('src.core.application.services.enhanced_orchestration_service.RedisCacheService') as mock_redis, \
             patch('src.core.application.services.enhanced_orchestration_service.RAGService'):
            
            mock_cosmos.return_value.initialize = AsyncMock()
            
            cached_response = {
                "response": "Cached response",
                "agent_type": "account_agent",
                "confidence_score": 0.9
            }
            mock_redis.return_value.get = AsyncMock(return_value=cached_response)
            
            service = EnhancedSKOrchestrationService()
            
            class MockRequest:
                message = "What is my balance?"
                context = {}
            
            result = await service.process_chat_request(MockRequest())
            
            assert result["response"] == "Cached response"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
