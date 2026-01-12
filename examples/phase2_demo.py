"""
Phase 2 Demo: Azure Services Integration
Demonstrates Azure AI Search, Cosmos DB, Redis, and complete RAG pipeline
"""
import asyncio
import logging
from dotenv import load_dotenv

from src.core.infrastructure.azure import (
    AzureSearchService,
    CosmosDBService,
    EmbeddingService,
    RAGService
)
from src.core.infrastructure.cache import RedisCacheService
from src.core.application.services.enhanced_orchestration_service import EnhancedSKOrchestrationService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

load_dotenv()


async def demo_azure_search():
    """Demo: Azure AI Search"""
    logger.info("\n=== Demo 1: Azure AI Search ===")
    
    search_service = AzureSearchService()
    
    # Create index
    try:
        search_service.create_index()
        logger.info("Search index created successfully")
    except Exception as e:
        logger.info(f"Index may already exist: {e}")
    
    # Search documents
    results = await search_service.search("savings account requirements", top=3)
    logger.info(f"Found {len(results)} documents")
    for doc in results:
        logger.info(f"  - {doc['title']} (score: {doc['score']:.2f})")


async def demo_cosmos_db():
    """Demo: Cosmos DB"""
    logger.info("\n=== Demo 2: Cosmos DB ===")
    
    cosmos_service = CosmosDBService()
    await cosmos_service.initialize()
    
    # Save agent state
    await cosmos_service.save_agent_state("test_agent", {"status": "active", "requests": 10})
    logger.info("Agent state saved")
    
    # Get agent state
    state = await cosmos_service.get_agent_state("test_agent")
    logger.info(f"Retrieved state: {state}")
    
    # Save conversation
    conversation = {
        "conversation_id": "conv_001",
        "user_id": "user_123",
        "messages": [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi! How can I help?"}
        ]
    }
    await cosmos_service.save_conversation("conv_001", conversation)
    logger.info("Conversation saved")
    
    # Get conversation
    retrieved = await cosmos_service.get_conversation("conv_001")
    logger.info(f"Retrieved conversation with {len(retrieved['messages'])} messages")
    
    await cosmos_service.close()


async def demo_redis_cache():
    """Demo: Redis Cache"""
    logger.info("\n=== Demo 3: Redis Cache ===")
    
    redis_service = RedisCacheService()
    
    # Set cache
    await redis_service.set("test_key", {"data": "cached_value"}, ttl=60)
    logger.info("Value cached")
    
    # Get cache
    value = await redis_service.get("test_key")
    logger.info(f"Retrieved from cache: {value}")
    
    # Check existence
    exists = await redis_service.exists("test_key")
    logger.info(f"Key exists: {exists}")
    
    # Cache agent state
    await redis_service.set_agent_state("agent_001", {"status": "ready"})
    state = await redis_service.get_agent_state("agent_001")
    logger.info(f"Agent state from cache: {state}")
    
    await redis_service.close()


async def demo_embeddings():
    """Demo: Embedding Service"""
    logger.info("\n=== Demo 4: Embedding Service ===")
    
    embedding_service = EmbeddingService()
    
    # Generate single embedding
    text = "What are the requirements for opening a savings account?"
    embedding = await embedding_service.generate_embedding(text)
    logger.info(f"Generated embedding with {len(embedding)} dimensions")
    logger.info(f"First 5 values: {embedding[:5]}")
    
    # Generate batch embeddings
    texts = [
        "Account balance inquiry",
        "Loan application process",
        "Fraud detection alert"
    ]
    embeddings = await embedding_service.generate_embeddings(texts)
    logger.info(f"Generated {len(embeddings)} embeddings")


async def demo_rag_service():
    """Demo: Complete RAG Service"""
    logger.info("\n=== Demo 5: RAG Service ===")
    
    rag_service = RAGService()
    
    # Index a sample document
    success = await rag_service.index_document(
        document_id="doc_001",
        content="To open a savings account, you need: 1) Valid government ID, 2) Proof of address, 3) Minimum deposit of $25, 4) Social Security Number",
        title="Savings Account Requirements",
        document_type="policy",
        category="accounts",
        metadata={"version": "1.0", "last_updated": "2024-01-01"}
    )
    logger.info(f"Document indexed: {success}")
    
    # Retrieve and generate
    result = await rag_service.retrieve_and_generate(
        query="What do I need to open a savings account?",
        top_k=3
    )
    
    logger.info(f"RAG Response: {result['response']}")
    logger.info(f"Confidence: {result['confidence']:.2f}")
    logger.info(f"Sources: {len(result['sources'])}")
    for source in result['sources']:
        logger.info(f"  - {source['title']} (score: {source['score']:.2f})")


async def demo_enhanced_orchestration():
    """Demo: Enhanced Orchestration Service"""
    logger.info("\n=== Demo 6: Enhanced Orchestration Service ===")
    
    service = EnhancedSKOrchestrationService()
    await service.initialize()
    
    # Mock request
    class MockRequest:
        def __init__(self, message):
            self.message = message
            self.context = {
                "customer_id": "cust_12345",
                "conversation_id": "conv_enhanced_001",
                "user_id": "user_123"
            }
    
    # Test queries
    queries = [
        "What is my account balance?",
        "What are the requirements for a personal loan?",
        "I see a suspicious transaction on my card"
    ]
    
    for query in queries:
        logger.info(f"\nQuery: {query}")
        request = MockRequest(query)
        result = await service.process_chat_request(request)
        
        logger.info(f"Agent: {result['agent_type']}")
        logger.info(f"Response: {result['response'][:100]}...")
        logger.info(f"Confidence: {result['confidence_score']:.2f}")
        logger.info(f"Used RAG: {result['metadata'].get('used_rag', False)}")
        logger.info(f"Processing time: {result['processing_time_ms']:.2f}ms")
    
    # Get conversation history
    conversation = await service.get_conversation_history("conv_enhanced_001")
    if conversation:
        logger.info(f"\nConversation has {len(conversation['messages'])} messages")
    
    await service.close()


async def demo_full_pipeline():
    """Demo: Complete end-to-end pipeline"""
    logger.info("\n=== Demo 7: Full Pipeline ===")
    
    service = EnhancedSKOrchestrationService()
    await service.initialize()
    
    class MockRequest:
        def __init__(self, message, conv_id):
            self.message = message
            self.context = {
                "customer_id": "cust_999",
                "conversation_id": conv_id,
                "user_id": "user_999"
            }
    
    conversation_id = "conv_full_pipeline"
    
    # Multi-turn conversation
    messages = [
        "Hello, I want to open a new account",
        "What documents do I need?",
        "Can I do this online?",
        "What's the minimum deposit?"
    ]
    
    for msg in messages:
        logger.info(f"\nUser: {msg}")
        request = MockRequest(msg, conversation_id)
        result = await service.process_chat_request(request)
        logger.info(f"Assistant: {result['response'][:150]}...")
    
    # Retrieve full conversation
    conversation = await service.get_conversation_history(conversation_id)
    logger.info(f"\nFull conversation saved with {len(conversation['messages'])} messages")
    
    await service.close()


async def main():
    """Run all Phase 2 demonstrations"""
    logger.info("=" * 60)
    logger.info("VectraBank Phase 2: Azure Services Integration")
    logger.info("=" * 60)
    
    try:
        await demo_azure_search()
        await demo_cosmos_db()
        await demo_redis_cache()
        await demo_embeddings()
        await demo_rag_service()
        await demo_enhanced_orchestration()
        await demo_full_pipeline()
        
        logger.info("\n" + "=" * 60)
        logger.info("Phase 2 demonstrations completed successfully!")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Error during demonstration: {e}", exc_info=True)
        logger.info("\nNote: Ensure all Azure services are configured in .env")


if __name__ == "__main__":
    asyncio.run(main())
