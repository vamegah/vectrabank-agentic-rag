# SK Agent Base
"""Semantic Kernel-based agent implementation"""
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from semantic_kernel import Kernel
from semantic_kernel.functions import KernelArguments
from semantic_kernel.planners import SequentialPlanner, FunctionCallingStepwisePlanner
from semantic_kernel.contents import ChatHistory
import logging

from ..kernel_factory import KernelFactory

logger = logging.getLogger(__name__)


class SKAgent:
    """Base agent using Semantic Kernel"""
    
    def __init__(
        self,
        agent_id: str,
        name: str,
        description: str,
        kernel: Optional[Kernel] = None,
        plugins: Optional[List[object]] = None
    ):
        self.agent_id = agent_id
        self.name = name
        self.description = description
        self.kernel = kernel or KernelFactory.create_kernel()
        
        # Add plugins to kernel
        if plugins:
            for plugin in plugins:
                plugin_name = plugin.__class__.__name__.replace("Plugin", "").lower()
                self.kernel.add_plugin(plugin, plugin_name=plugin_name)
        
        # Initialize planner
        self.planner = SequentialPlanner(self.kernel)
        
        # Chat history for context
        self.chat_history = ChatHistory()
        
        logger.info(f"SKAgent initialized: {name}")
    
    async def process(self, message: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process a message using SK"""
        start_time = datetime.now(timezone.utc)
        
        try:
            # Add user message to history
            self.chat_history.add_user_message(message)
            
            # Create kernel arguments
            arguments = KernelArguments()
            if context:
                for key, value in context.items():
                    arguments[key] = value
            arguments["input"] = message
            
            # Invoke kernel with chat completion
            result = await self.kernel.invoke_prompt(
                function_name="chat",
                plugin_name="chat",
                prompt=self._build_prompt(message, context),
                arguments=arguments
            )
            
            response_text = str(result)
            
            # Add assistant response to history
            self.chat_history.add_assistant_message(response_text)
            
            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            return {
                "success": True,
                "response": response_text,
                "agent_id": self.agent_id,
                "execution_time": execution_time,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            return {
                "success": False,
                "error": str(e),
                "agent_id": self.agent_id,
                "execution_time": (datetime.now(timezone.utc) - start_time).total_seconds()
            }
    
    async def process_with_planner(self, goal: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Process using SK planner for multi-step tasks"""
        start_time = datetime.now(timezone.utc)
        
        try:
            # Create plan
            plan = await self.planner.create_plan(goal)
            
            # Execute plan
            arguments = KernelArguments()
            if context:
                for key, value in context.items():
                    arguments[key] = value
            
            result = await plan.invoke(self.kernel, arguments)
            
            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            return {
                "success": True,
                "response": str(result),
                "plan_steps": len(plan._steps) if hasattr(plan, '_steps') else 0,
                "agent_id": self.agent_id,
                "execution_time": execution_time
            }
            
        except Exception as e:
            logger.error(f"Error in planner: {e}")
            return {
                "success": False,
                "error": str(e),
                "agent_id": self.agent_id,
                "execution_time": (datetime.now(timezone.utc) - start_time).total_seconds()
            }
    
    def _build_prompt(self, message: str, context: Optional[Dict[str, Any]] = None) -> str:
        """Build prompt with context"""
        prompt_parts = [
            f"You are {self.name}, a specialized banking assistant.",
            f"Your role: {self.description}",
            "",
            "User message:",
            message
        ]
        
        if context:
            prompt_parts.insert(3, f"Context: {context}")
        
        return "\n".join(prompt_parts)
    
    def clear_history(self):
        """Clear chat history"""
        self.chat_history = ChatHistory()


class SKRouterAgent(SKAgent):
    """Router agent using SK for intelligent routing"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_router_001",
            name="SK Router Agent",
            description="Routes banking queries to appropriate specialized agents using Semantic Kernel",
            kernel=kernel
        )
    
    async def route_query(self, query: str, available_agents: List[str]) -> Dict[str, Any]:
        """Route query to appropriate agent"""
        routing_prompt = f"""
        Analyze this banking query and determine which specialized agent should handle it.
        
        Query: {query}
        
        Available agents:
        - account_agent: Account balance, statements, account information
        - transaction_agent: Transactions, transfers, payments
        - loan_agent: Loans, mortgages, interest rates
        - fraud_agent: Fraud detection, security, suspicious activity
        - support_agent: General support, FAQs, policies
        
        Respond with ONLY the agent name that should handle this query.
        """
        
        result = await self.process(routing_prompt)
        
        if result["success"]:
            agent_name = result["response"].strip().lower()
            # Extract agent name from response
            for agent in available_agents:
                if agent in agent_name:
                    return {
                        "target_agent": agent,
                        "confidence": 0.9,
                        "reasoning": result["response"]
                    }
        
        return {
            "target_agent": "support_agent",
            "confidence": 0.5,
            "reasoning": "Fallback to support agent"
        }


class SKCoordinatorAgent(SKAgent):
    """Coordinator agent using SK for workflow orchestration"""
    
    def __init__(self, kernel: Optional[Kernel] = None):
        super().__init__(
            agent_id="sk_coordinator_001",
            name="SK Coordinator Agent",
            description="Orchestrates multi-agent workflows using Semantic Kernel planners",
            kernel=kernel
        )
        
        # Use stepwise planner for complex coordination
        self.stepwise_planner = FunctionCallingStepwisePlanner(self.kernel)
    
    async def coordinate_workflow(self, goal: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Coordinate multi-step workflow"""
        start_time = datetime.now(timezone.utc)
        
        try:
            # Use stepwise planner for dynamic planning
            arguments = KernelArguments()
            if context:
                for key, value in context.items():
                    arguments[key] = value
            arguments["input"] = goal
            
            result = await self.stepwise_planner.invoke(self.kernel, arguments)
            
            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()
            
            return {
                "success": True,
                "response": str(result),
                "agent_id": self.agent_id,
                "execution_time": execution_time,
                "workflow_completed": True
            }
            
        except Exception as e:
            logger.error(f"Coordination error: {e}")
            return {
                "success": False,
                "error": str(e),
                "agent_id": self.agent_id,
                "execution_time": (datetime.now(timezone.utc) - start_time).total_seconds()
            }
