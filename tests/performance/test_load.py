# Performance and Load Tests
"""Performance and load testing for VectraBank"""
import pytest
import asyncio
import time
from unittest.mock import patch, AsyncMock


@pytest.mark.asyncio
class TestPerformance:
    """Performance tests"""
    
    async def test_response_time(self):
        """Test response time is under 2 seconds"""
        with patch('src.core.application.services.enhanced_orchestration_service.KernelFactory'), \
             patch('src.core.application.services.enhanced_orchestration_service.CosmosDBService') as mock_cosmos, \
             patch('src.core.application.services.enhanced_orchestration_service.RedisCacheService') as mock_redis, \
             patch('src.core.application.services.enhanced_orchestration_service.RAGService'):
            
            from src.core.application.services.enhanced_orchestration_service import EnhancedSKOrchestrationService
            
            mock_cosmos.return_value.initialize = AsyncMock()
            mock_redis.return_value.get = AsyncMock(return_value=None)
            mock_redis.return_value.set = AsyncMock(return_value=True)
            mock_cosmos.return_value.save_conversation = AsyncMock(return_value=True)
            mock_cosmos.return_value.get_conversation = AsyncMock(return_value=None)
            
            service = EnhancedSKOrchestrationService()
            await service.initialize()
            
            service.router.route_query = AsyncMock(return_value={
                "target_agent": "account_agent",
                "confidence": 0.9,
                "reasoning": "Test"
            })
            service.agents["account_agent"].process = AsyncMock(return_value={
                "response": "Test response",
                "execution_time": 0.1
            })
            
            class MockRequest:
                message = "Test query"
                context = {}
            
            start = time.time()
            result = await service.process_chat_request(MockRequest())
            duration = time.time() - start
            
            assert duration < 2.0
            assert result["processing_time_ms"] < 2000
    
    async def test_concurrent_requests(self):
        """Test handling concurrent requests"""
        with patch('src.core.application.services.enhanced_orchestration_service.KernelFactory'), \
             patch('src.core.application.services.enhanced_orchestration_service.CosmosDBService') as mock_cosmos, \
             patch('src.core.application.services.enhanced_orchestration_service.RedisCacheService') as mock_redis, \
             patch('src.core.application.services.enhanced_orchestration_service.RAGService'):
            
            from src.core.application.services.enhanced_orchestration_service import EnhancedSKOrchestrationService
            
            mock_cosmos.return_value.initialize = AsyncMock()
            mock_redis.return_value.get = AsyncMock(return_value=None)
            mock_redis.return_value.set = AsyncMock(return_value=True)
            mock_cosmos.return_value.save_conversation = AsyncMock(return_value=True)
            mock_cosmos.return_value.get_conversation = AsyncMock(return_value=None)
            
            service = EnhancedSKOrchestrationService()
            await service.initialize()
            
            service.router.route_query = AsyncMock(return_value={
                "target_agent": "account_agent",
                "confidence": 0.9,
                "reasoning": "Test"
            })
            service.agents["account_agent"].process = AsyncMock(return_value={
                "response": "Test response",
                "execution_time": 0.1
            })
            
            class MockRequest:
                message = "Test query"
                context = {}
            
            # Send 10 concurrent requests
            tasks = [service.process_chat_request(MockRequest()) for _ in range(10)]
            results = await asyncio.gather(*tasks)
            
            assert len(results) == 10
            assert all(r.get("response") for r in results)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
