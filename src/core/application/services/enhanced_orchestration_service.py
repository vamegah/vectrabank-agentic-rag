# Enhanced SK Orchestration Service with Azure Services
"""Enhanced orchestration service integrating all Azure services"""
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import logging
import uuid

from ..semantic_kernel.kernel_factory import KernelFactory
from ..semantic_kernel.sk_agent import SKRouterAgent, SKCoordinatorAgent
from ..semantic_kernel.specialized_agents import (
    SKAccountAgent,
    SKLoanAgent,
    SKFraudAgent,
    SKDocumentAgent,
    SKSupportAgent
)
from ..infrastructure.azure.cosmos_service import CosmosDBService
from ..infrastructure.cache.redis_service import RedisCacheService
from ..infrastructure.azure.rag_service import RAGService

logger = logging.getLogger(__name__)


class EnhancedSKOrchestrationService:
    """Enhanced orchestration service with full Azure integration"""
    
    def __init__(self):
        self.kernel = KernelFactory.create_kernel()
        
        # Initialize Azure services
        self.cosmos_service = CosmosDBService()
        self.redis_service = RedisCacheService()
        self.rag_service = RAGService()
        
        # Initialize SK agents
        self.router = SKRouterAgent(self.kernel)
        self.coordinator = SKCoordinatorAgent(self.kernel)
        
        self.agents = {
            "account_agent": SKAccountAgent(self.kernel),
            "loan_agent": SKLoanAgent(self.kernel),
            "fraud_agent": SKFraudAgent(self.kernel),
            "document_agent": SKDocumentAgent(self.kernel),
            "support_agent": SKSupportAgent(self.kernel)
        }
        
        self._initialized = False
        logger.info("Enhanced SK Orchestration Service created")
    
    async def initialize(self):
        """Initialize async services"""
        if not self._initialized:
            await self.cosmos_service.initialize()
            self._initialized = True
            logger.info("Enhanced SK Orchestration Service initialized")
    
    async def process_chat_request(self, request: Any) -> Dict[str, Any]:
        """Process chat request with full Azure integration"""
        if not self._initialized:
            await self.initialize()
        
        start_time = datetime.now(timezone.utc)
        
        try:
            message = request.message if hasattr(request, 'message') else str(request)
            context = request.context if hasattr(request, 'context') else {}
            conversation_id = context.get("conversation_id") or str(uuid.uuid4())
            
            # Check cache first
            cached_response = await self.redis_service.get(f"response:{message[:50]}")
            if cached_response:
                logger.info("Cache hit for query")
                return cached_response
            
            # Route to appropriate agent
            routing_result = await self.router.route_query(message, list(self.agents.keys()))
            target_agent_name = routing_result["target_agent"]
            
            # Check if query needs RAG
            needs_rag = self._needs_rag(message, target_agent_name)
            
            if needs_rag:
                # Use RAG service
                rag_result = await self.rag_service.retrieve_and_generate(
                    query=message,
                    top_k=5,
                    context=context
                )
                response_text = rag_result["response"]
                sources = rag_result["sources"]
                confidence = rag_result["confidence"]
            else:
                # Use agent directly
                target_agent = self.agents.get(target_agent_name, self.agents["support_agent"])
                agent_result = await target_agent.process(message, context)
                response_text = agent_result.get("response", "")
                sources = []
                confidence = routing_result["confidence"]
            
            # Build result
            result = {
                "response": response_text,
                "conversation_id": conversation_id,
                "agent_type": target_agent_name,
                "confidence_score": confidence,
                "sources": sources,
                "suggested_actions": self._generate_suggestions(message, target_agent_name),
                "metadata": {
                    "routing_reasoning": routing_result["reasoning"],
                    "used_rag": needs_rag
                },
                "processing_time_ms": (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            }
            
            # Save conversation to Cosmos DB
            await self._save_conversation(conversation_id, message, result, context)
            
            # Cache response
            await self.redis_service.set(f"response:{message[:50]}", result, ttl=300)
            
            return result
            
        except Exception as e:
            logger.error(f"Error processing chat request: {e}")
            return {
                "response": "I apologize, but I encountered an error. Please try again.",
                "conversation_id": "error",
                "agent_type": "error_handler",
                "confidence_score": 0.0,
                "sources": [],
                "suggested_actions": ["retry"],
                "metadata": {"error": str(e)},
                "processing_time_ms": (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            }
    
    async def get_conversation_history(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation from cache or Cosmos DB"""
        # Try cache first
        cached = await self.redis_service.get_conversation(conversation_id)
        if cached:
            return cached
        
        # Get from Cosmos DB
        conversation = await self.cosmos_service.get_conversation(conversation_id)
        
        # Cache it
        if conversation:
            await self.redis_service.set_conversation(conversation_id, conversation)
        
        return conversation
    
    async def delete_conversation(self, conversation_id: str):
        """Delete conversation from cache and Cosmos DB"""
        await self.redis_service.delete(f"conversation:{conversation_id}")
        await self.cosmos_service.delete_conversation(conversation_id)
    
    async def get_conversation_suggestions(self, conversation_id: str) -> List[str]:
        """Get conversation suggestions"""
        return [
            "Check account balance",
            "View recent transactions",
            "Apply for a loan",
            "Report suspicious activity"
        ]
    
    async def stream_chat_response(self, request: Any):
        """Stream chat response"""
        result = await self.process_chat_request(request)
        response = result.get("response", "")
        
        words = response.split()
        for i in range(0, len(words), 3):
            chunk = " ".join(words[i:i+3]) + " "
            yield chunk
    
    def _needs_rag(self, message: str, agent_type: str) -> bool:
        """Determine if query needs RAG"""
        rag_keywords = ["policy", "requirement", "how to", "what is", "explain", "document", "terms"]
        message_lower = message.lower()
        return any(keyword in message_lower for keyword in rag_keywords) or agent_type == "document_agent"
    
    def _generate_suggestions(self, message: str, agent_type: str) -> List[str]:
        """Generate suggested actions"""
        suggestions_map = {
            "account_agent": ["View transactions", "Check balance", "Download statement"],
            "loan_agent": ["Check eligibility", "View rates", "Apply now"],
            "fraud_agent": ["Report fraud", "Lock card", "Review activity"],
            "document_agent": ["View policy", "Read FAQ", "Contact support"],
            "support_agent": ["Talk to agent", "View help center", "Send feedback"]
        }
        return suggestions_map.get(agent_type, ["Continue conversation"])
    
    async def _save_conversation(
        self,
        conversation_id: str,
        message: str,
        result: Dict[str, Any],
        context: Dict[str, Any]
    ):
        """Save conversation to Cosmos DB"""
        try:
            # Get existing conversation or create new
            conversation = await self.cosmos_service.get_conversation(conversation_id)
            
            if not conversation:
                conversation = {
                    "conversation_id": conversation_id,
                    "user_id": context.get("user_id", "unknown"),
                    "messages": [],
                    "metadata": context,
                    "created_at": datetime.now(timezone.utc).isoformat()
                }
            
            # Add new message
            conversation["messages"].append({
                "role": "user",
                "content": message,
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            
            conversation["messages"].append({
                "role": "assistant",
                "content": result["response"],
                "agent_type": result["agent_type"],
                "confidence": result["confidence_score"],
                "timestamp": datetime.now(timezone.utc).isoformat()
            })
            
            await self.cosmos_service.save_conversation(conversation_id, conversation)
            
        except Exception as e:
            logger.error(f"Error saving conversation: {e}")
    
    async def close(self):
        """Close all connections"""
        await self.cosmos_service.close()
        await self.redis_service.close()
