# Unit Tests for Azure Services
"""Unit tests for Azure infrastructure services"""
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from src.core.infrastructure.azure import (
    AzureSearchService,
    CosmosDBService,
    EmbeddingService,
    RAGService
)
from src.core.infrastructure.cache import RedisCacheService


@pytest.mark.asyncio
class TestAzureSearchService:
    """Test Azure AI Search Service"""
    
    async def test_search(self):
        """Test document search"""
        with patch('src.core.infrastructure.azure.search_service.SearchClient') as mock_client:
            mock_results = [
                {"id": "1", "content": "test", "title": "Test", "@search.score": 0.9}
            ]
            mock_client.return_value.search.return_value = mock_results
            
            service = AzureSearchService({"endpoint": "test", "api_key": "key", "index_name": "test"})
            results = await service.search("test query", top=5)
            
            assert isinstance(results, list)
    
    async def test_upload_documents(self):
        """Test document upload"""
        with patch('src.core.infrastructure.azure.search_service.SearchClient') as mock_client:
            mock_client.return_value.upload_documents.return_value = None
            
            service = AzureSearchService({"endpoint": "test", "api_key": "key", "index_name": "test"})
            docs = [{"id": "1", "content": "test"}]
            result = await service.upload_documents(docs)
            
            assert result is True


@pytest.mark.asyncio
class TestCosmosDBService:
    """Test Cosmos DB Service"""
    
    async def test_save_agent_state(self):
        """Test saving agent state"""
        with patch('src.core.infrastructure.azure.cosmos_service.CosmosClient'):
            service = CosmosDBService({"endpoint": "test", "key": "key"})
            service.containers = {"agent_states": AsyncMock()}
            
            result = await service.save_agent_state("agent_001", {"status": "active"})
            assert result is True
    
    async def test_get_agent_state(self):
        """Test getting agent state"""
        with patch('src.core.infrastructure.azure.cosmos_service.CosmosClient'):
            service = CosmosDBService({"endpoint": "test", "key": "key"})
            
            mock_container = AsyncMock()
            mock_container.query_items.return_value.__aiter__.return_value = [
                {"state": {"status": "active"}}
            ]
            service.containers = {"agent_states": mock_container}
            
            state = await service.get_agent_state("agent_001")
            assert state == {"status": "active"}
    
    async def test_save_conversation(self):
        """Test saving conversation"""
        with patch('src.core.infrastructure.azure.cosmos_service.CosmosClient'):
            service = CosmosDBService({"endpoint": "test", "key": "key"})
            service.containers = {"conversations": AsyncMock()}
            
            conv = {"conversation_id": "conv_001", "messages": []}
            result = await service.save_conversation("conv_001", conv)
            assert result is True


@pytest.mark.asyncio
class TestRedisCacheService:
    """Test Redis Cache Service"""
    
    async def test_set_and_get(self):
        """Test cache set and get"""
        with patch('src.core.infrastructure.cache.redis_service.redis.Redis') as mock_redis:
            mock_client = AsyncMock()
            mock_client.get.return_value = '{"data": "value"}'
            mock_redis.return_value = mock_client
            
            service = RedisCacheService({"host": "localhost", "port": 6379})
            await service.set("key", {"data": "value"})
            value = await service.get("key")
            
            assert value == {"data": "value"}
    
    async def test_exists(self):
        """Test key existence check"""
        with patch('src.core.infrastructure.cache.redis_service.redis.Redis') as mock_redis:
            mock_client = AsyncMock()
            mock_client.exists.return_value = 1
            mock_redis.return_value = mock_client
            
            service = RedisCacheService({"host": "localhost", "port": 6379})
            exists = await service.exists("key")
            
            assert exists is True


@pytest.mark.asyncio
class TestEmbeddingService:
    """Test Embedding Service"""
    
    async def test_generate_embedding(self):
        """Test single embedding generation"""
        with patch('src.core.infrastructure.azure.embedding_service.AsyncAzureOpenAI') as mock_client:
            mock_response = Mock()
            mock_response.data = [Mock(embedding=[0.1] * 1536)]
            mock_client.return_value.embeddings.create = AsyncMock(return_value=mock_response)
            
            service = EmbeddingService({"api_key": "key", "endpoint": "test"})
            embedding = await service.generate_embedding("test text")
            
            assert len(embedding) == 1536
    
    async def test_generate_embeddings_batch(self):
        """Test batch embedding generation"""
        with patch('src.core.infrastructure.azure.embedding_service.AsyncAzureOpenAI') as mock_client:
            mock_response = Mock()
            mock_response.data = [
                Mock(embedding=[0.1] * 1536),
                Mock(embedding=[0.2] * 1536)
            ]
            mock_client.return_value.embeddings.create = AsyncMock(return_value=mock_response)
            
            service = EmbeddingService({"api_key": "key", "endpoint": "test"})
            embeddings = await service.generate_embeddings(["text1", "text2"])
            
            assert len(embeddings) == 2


@pytest.mark.asyncio
class TestRAGService:
    """Test RAG Service"""
    
    async def test_retrieve_and_generate(self):
        """Test complete RAG pipeline"""
        with patch('src.core.infrastructure.azure.rag_service.AzureSearchService') as mock_search, \
             patch('src.core.infrastructure.azure.rag_service.EmbeddingService') as mock_embed, \
             patch('src.core.infrastructure.azure.rag_service.KernelFactory'):
            
            mock_search.return_value.search = AsyncMock(return_value=[
                {"id": "1", "title": "Test", "content": "Test content", "score": 0.9, "document_type": "policy"}
            ])
            mock_embed.return_value.generate_embedding = AsyncMock(return_value=[0.1] * 1536)
            
            service = RAGService()
            service.kernel.invoke_prompt = AsyncMock(return_value="Generated response")
            
            result = await service.retrieve_and_generate("test query")
            
            assert result["response"] == "Generated response"
            assert len(result["sources"]) > 0
    
    async def test_index_document(self):
        """Test document indexing"""
        with patch('src.core.infrastructure.azure.rag_service.AzureSearchService') as mock_search, \
             patch('src.core.infrastructure.azure.rag_service.EmbeddingService') as mock_embed:
            
            mock_embed.return_value.generate_embedding = AsyncMock(return_value=[0.1] * 1536)
            mock_search.return_value.upload_documents = AsyncMock(return_value=True)
            
            service = RAGService()
            result = await service.index_document(
                "doc_001", "content", "title", "policy", "accounts"
            )
            
            assert result is True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
