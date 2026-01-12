"""
Example: Semantic Kernel Multi-Agent System for VectraBank
Demonstrates Phase 1 implementation with SK-based agents
"""
import asyncio
import logging
from dotenv import load_dotenv

from src.core.semantic_kernel import (
    KernelFactory,
    SKRouterAgent,
    SKCoordinatorAgent,
    SKAccountAgent,
    SKLoanAgent,
    SKFraudAgent,
    SKDocumentAgent
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()


async def demo_basic_agent():
    """Demo: Basic SK agent interaction"""
    logger.info("\n=== Demo 1: Basic SK Agent ===")
    
    agent = SKAccountAgent()
    result = await agent.process("What is my account balance?")
    
    logger.info(f"Response: {result['response']}")
    logger.info(f"Execution time: {result['execution_time']:.2f}s")


async def demo_router_agent():
    """Demo: SK Router Agent"""
    logger.info("\n=== Demo 2: SK Router Agent ===")
    
    router = SKRouterAgent()
    
    queries = [
        "What is my account balance?",
        "I want to apply for a mortgage",
        "I see a suspicious transaction on my card",
        "What are your overdraft fees?"
    ]
    
    for query in queries:
        routing = await router.route_query(query, [
            "account_agent", "loan_agent", "fraud_agent", "document_agent"
        ])
        logger.info(f"Query: {query}")
        logger.info(f"Routed to: {routing['target_agent']} (confidence: {routing['confidence']})")


async def demo_multi_agent_workflow():
    """Demo: Multi-agent workflow with coordinator"""
    logger.info("\n=== Demo 3: Multi-Agent Workflow ===")
    
    coordinator = SKCoordinatorAgent()
    
    # Complex workflow requiring multiple agents
    goal = """
    Help a customer who wants to:
    1. Check their account balance
    2. Apply for a personal loan of $10,000
    3. Ensure there's no suspicious activity on their account
    """
    
    result = await coordinator.coordinate_workflow(goal)
    
    logger.info(f"Workflow completed: {result['success']}")
    logger.info(f"Response: {result['response'][:200]}...")


async def demo_rag_agent():
    """Demo: RAG-enabled document agent"""
    logger.info("\n=== Demo 4: RAG Document Agent ===")
    
    doc_agent = SKDocumentAgent()
    
    result = await doc_agent.retrieve_and_answer(
        "What are the requirements for opening a savings account?"
    )
    
    logger.info(f"RAG Response: {result['response']}")


async def demo_planner():
    """Demo: SK Planner for complex tasks"""
    logger.info("\n=== Demo 5: SK Planner ===")
    
    agent = SKAccountAgent()
    
    goal = "Get my account balance and recent transactions, then summarize my spending"
    result = await agent.process_with_planner(goal)
    
    logger.info(f"Plan executed with {result.get('plan_steps', 0)} steps")
    logger.info(f"Result: {result['response'][:200]}...")


async def demo_orchestration_service():
    """Demo: Full orchestration service"""
    logger.info("\n=== Demo 6: SK Orchestration Service ===")
    
    from src.core.application.services.sk_orchestration_service import SKOrchestrationService
    
    service = SKOrchestrationService()
    
    # Simulate chat request
    class MockRequest:
        def __init__(self, message):
            self.message = message
            self.context = {"customer_id": "cust_12345", "conversation_id": "conv_001"}
    
    request = MockRequest("I want to check my balance and apply for a loan")
    result = await service.process_chat_request(request)
    
    logger.info(f"Agent used: {result['agent_type']}")
    logger.info(f"Response: {result['response']}")
    logger.info(f"Confidence: {result['confidence_score']}")
    logger.info(f"Suggestions: {result['suggested_actions']}")


async def main():
    """Run all demonstrations"""
    logger.info("=" * 60)
    logger.info("VectraBank Semantic Kernel Integration - Phase 1")
    logger.info("=" * 60)
    
    try:
        await demo_basic_agent()
        await demo_router_agent()
        await demo_multi_agent_workflow()
        await demo_rag_agent()
        await demo_planner()
        await demo_orchestration_service()
        
        logger.info("\n" + "=" * 60)
        logger.info("All demonstrations completed successfully!")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"Error during demonstration: {e}", exc_info=True)
        logger.info("\nNote: Ensure AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT are set in .env")


if __name__ == "__main__":
    asyncio.run(main())
