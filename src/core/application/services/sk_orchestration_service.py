# SK Orchestration Service
"""Service layer for SK-based multi-agent orchestration"""
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import logging

from ..semantic_kernel.kernel_factory import KernelFactory
from ..semantic_kernel.sk_agent import SKRouterAgent, SKCoordinatorAgent
from ..semantic_kernel.specialized_agents import (
    SKAccountAgent,
    SKLoanAgent,
    SKFraudAgent,
    SKDocumentAgent,
    SKSupportAgent
)

logger = logging.getLogger(__name__)


class SKOrchestrationService:
    """Orchestration service using Semantic Kernel agents"""
    
    def __init__(self):
        self.kernel = KernelFactory.create_kernel()
        
        # Initialize SK agents
        self.router = SKRouterAgent(self.kernel)
        self.coordinator = SKCoordinatorAgent(self.kernel)
        
        # Initialize specialized agents
        self.agents = {
            "account_agent": SKAccountAgent(self.kernel),
            "loan_agent": SKLoanAgent(self.kernel),
            "fraud_agent": SKFraudAgent(self.kernel),
            "document_agent": SKDocumentAgent(self.kernel),
            "support_agent": SKSupportAgent(self.kernel)
        }
        
        logger.info("SK Orchestration Service initialized with all agents")
    
    async def process_chat_request(self, request: Any) -> Dict[str, Any]:
        """Process chat request using SK agents"""
        start_time = datetime.now(timezone.utc)
        
        try:
            message = request.message if hasattr(request, 'message') else str(request)
            context = request.context if hasattr(request, 'context') else {}
            
            # Route to appropriate agent
            routing_result = await self.router.route_query(
                message,
                list(self.agents.keys())
            )
            
            target_agent_name = routing_result["target_agent"]
            target_agent = self.agents.get(target_agent_name, self.agents["support_agent"])
            
            # Process with selected agent
            agent_result = await target_agent.process(message, context)
            
            processing_time = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            return {
                "response": agent_result.get("response", ""),
                "conversation_id": context.get("conversation_id", "new"),
                "agent_type": target_agent_name,
                "confidence_score": routing_result["confidence"],
                "sources": [],
                "suggested_actions": self._generate_suggestions(message, target_agent_name),
                "metadata": {
                    "routing_reasoning": routing_result["reasoning"],
                    "agent_execution_time": agent_result.get("execution_time", 0)
                },
                "processing_time_ms": processing_time * 1000
            }
            
        except Exception as e:
            logger.error(f"Error processing chat request: {e}")
            return {
                "response": "I apologize, but I encountered an error processing your request. Please try again.",
                "conversation_id": "error",
                "agent_type": "error_handler",
                "confidence_score": 0.0,
                "sources": [],
                "suggested_actions": ["retry", "contact_support"],
                "metadata": {"error": str(e)},
                "processing_time_ms": (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
            }
    
    async def process_workflow(self, workflow_goal: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process complex workflow using SK coordinator"""
        return await self.coordinator.coordinate_workflow(workflow_goal, context)
    
    async def get_conversation_history(self, conversation_id: str) -> Optional[Dict[str, Any]]:
        """Get conversation history"""
        # TODO: Implement with actual storage
        return {
            "conversation_id": conversation_id,
            "messages": [],
            "user_id": "unknown",
            "created_at": datetime.now(timezone.utc).isoformat()
        }
    
    async def delete_conversation(self, conversation_id: str):
        """Delete conversation"""
        # TODO: Implement with actual storage
        logger.info(f"Deleting conversation: {conversation_id}")
    
    async def get_conversation_suggestions(self, conversation_id: str) -> List[str]:
        """Get conversation suggestions"""
        return [
            "Check account balance",
            "View recent transactions",
            "Apply for a loan",
            "Report suspicious activity"
        ]
    
    async def stream_chat_response(self, request: Any):
        """Stream chat response (generator)"""
        result = await self.process_chat_request(request)
        response = result.get("response", "")
        
        # Simulate streaming by yielding chunks
        words = response.split()
        for i in range(0, len(words), 3):
            chunk = " ".join(words[i:i+3]) + " "
            yield chunk
    
    def _generate_suggestions(self, message: str, agent_type: str) -> List[str]:
        """Generate suggested actions based on context"""
        suggestions_map = {
            "account_agent": ["View transactions", "Check balance", "Download statement"],
            "loan_agent": ["Check eligibility", "View rates", "Apply now"],
            "fraud_agent": ["Report fraud", "Lock card", "Review activity"],
            "document_agent": ["View policy", "Read FAQ", "Contact support"],
            "support_agent": ["Talk to agent", "View help center", "Send feedback"]
        }
        return suggestions_map.get(agent_type, ["Continue conversation"])
