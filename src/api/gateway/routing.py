# API Gateway routing
from typing import Dict, Any, Optional, Callable
from abc import ABC, abstractmethod
import asyncio
from datetime import datetime, timedelta
import hashlib


class Router(ABC):
    """Abstract base class for routing strategies"""

    @abstractmethod
    async def route(self, request: Dict[str, Any], available_agents: list) -> str:
        """Route request to appropriate agent"""
        pass


class ContentBasedRouter(Router):
    """Route based on request content analysis"""

    def __init__(self, routing_rules: Dict[str, Callable]):
        self.routing_rules = routing_rules

    async def route(self, request: Dict[str, Any], available_agents: list) -> str:
        """Route based on content analysis"""

        message = request.get("message", "").lower()
        context = request.get("context", {})

        # Check routing rules
        for pattern, agent_type in self.routing_rules.items():
            if callable(agent_type):
                result = agent_type(message, context)
                if result:
                    return result
            elif pattern in message:
                return agent_type

        # Default routing based on keywords
        keywords = {
            "account": "account_agent",
            "transaction": "transaction_agent",
            "loan": "loan_agent",
            "fraud": "fraud_detection_agent",
            "balance": "account_agent",
            "transfer": "transaction_agent",
            "payment": "transaction_agent",
            "interest": "account_agent",
            "complain": "customer_service_agent",
            "help": "customer_service_agent",
        }

        for keyword, agent_type in keywords.items():
            if keyword in message:
                return agent_type

        # Fallback to coordinator
        return "coordinator_agent"


class LoadAwareRouter(Router):
    """Route based on agent load and availability"""

    def __init__(self, load_threshold: float = 0.8):
        self.load_threshold = load_threshold

    async def route(self, request: Dict[str, Any], available_agents: list) -> str:
        """Route to least loaded agent"""

        if not available_agents:
            raise ValueError("No agents available")

        # Filter agents by capability
        capable_agents = []
        for agent in available_agents:
            if self._can_handle(agent, request):
                capable_agents.append(agent)

        if not capable_agents:
            # Fallback to coordinator
            return "coordinator_agent"

        # Find least loaded agent
        least_loaded = min(
            capable_agents, key=lambda a: a.get("current_load", 0) / a.get("max_capacity", 1)
        )

        # Check if load is acceptable
        load_ratio = least_loaded.get("current_load", 0) / least_loaded.get("max_capacity", 1)
        if load_ratio > self.load_threshold:
            # Try to find alternative
            for agent in capable_agents:
                if agent["agent_id"] != least_loaded["agent_id"]:
                    alt_load = agent.get("current_load", 0) / agent.get("max_capacity", 1)
                    if alt_load <= self.load_threshold:
                        return agent["agent_id"]

        return least_loaded["agent_id"]

    def _can_handle(self, agent: Dict[str, Any], request: Dict[str, Any]) -> bool:
        """Check if agent can handle the request"""
        agent_type = agent.get("agent_type", "")
        message = request.get("message", "").lower()

        # Simple capability matching
        capabilities = {
            "account_agent": ["account", "balance", "statement", "interest"],
            "transaction_agent": ["transfer", "payment", "transaction", "send"],
            "loan_agent": ["loan", "mortgage", "credit", "borrow"],
            "fraud_detection_agent": ["fraud", "suspicious", "unauthorized", "hack"],
            "customer_service_agent": ["help", "complain", "issue", "problem"],
        }

        if agent_type in capabilities:
            keywords = capabilities[agent_type]
            for keyword in keywords:
                if keyword in message:
                    return True

        return False


class ContextAwareRouter(Router):
    """Route based on conversation context"""

    def __init__(self, context_window: int = 10):
        self.context_window = context_window
        self.conversation_history = {}

    async def route(self, request: Dict[str, Any], available_agents: list) -> str:
        """Route based on conversation context"""

        conversation_id = request.get("conversation_id")
        if conversation_id and conversation_id in self.conversation_history:
            # Get recent agents from conversation history
            history = self.conversation_history[conversation_id]
            recent_agents = history[-self.context_window :]

            # Find most common recent agent
            if recent_agents:
                from collections import Counter

                agent_counts = Counter(recent_agents)
                most_common = agent_counts.most_common(1)[0][0]

                # Check if agent is still available
                for agent in available_agents:
                    if agent["agent_id"] == most_common:
                        return most_common

        # Fallback to content-based routing
        content_router = ContentBasedRouter({})
        return await content_router.route(request, available_agents)

    def update_history(self, conversation_id: str, agent_id: str):
        """Update conversation history"""
        if conversation_id not in self.conversation_history:
            self.conversation_history[conversation_id] = []

        self.conversation_history[conversation_id].append(agent_id)

        # Trim history
        if len(self.conversation_history[conversation_id]) > self.context_window * 2:
            self.conversation_history[conversation_id] = self.conversation_history[conversation_id][
                -self.context_window :
            ]


class CompositeRouter(Router):
    """Combine multiple routing strategies"""

    def __init__(self, routers: list, weights: Optional[list] = None):
        self.routers = routers
        self.weights = weights or [1] * len(routers)

    async def route(self, request: Dict[str, Any], available_agents: list) -> str:
        """Combine routing decisions"""

        votes = {}

        # Get votes from all routers
        for router in self.routers:
            try:
                agent_id = await router.route(request, available_agents)
                votes[agent_id] = votes.get(agent_id, 0) + 1
            except Exception:
                continue

        if not votes:
            raise ValueError("No routing decisions could be made")

        # Return agent with most votes
        return max(votes.items(), key=lambda x: x[1])[0]


class IntelligentRouter(Router):
    """Intelligent router using ML for routing decisions"""

    def __init__(self, model_path: Optional[str] = None):
        self.model_path = model_path
        self.routing_model = self._load_model()
        self.fallback_router = ContentBasedRouter({})

    def _load_model(self):
        """Load ML model for routing"""
        # In production, load a trained model
        # For now, return a simple rule-based model
        return None

    async def route(self, request: Dict[str, Any], available_agents: list) -> str:
        """Route using ML model if available, otherwise fallback"""

        if self.routing_model:
            try:
                # Extract features
                features = self._extract_features(request)

                # Predict using model (simplified)
                prediction = self._predict(features)

                # Map prediction to agent
                agent_id = self._map_to_agent(prediction, available_agents)
                if agent_id:
                    return agent_id
            except Exception:
                pass

        # Fallback to rule-based routing
        return await self.fallback_router.route(request, available_agents)

    def _extract_features(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """Extract features for ML model"""
        message = request.get("message", "")

        features = {
            "length": len(message),
            "word_count": len(message.split()),
            "contains_account_keywords": any(
                kw in message.lower() for kw in ["account", "balance", "statement"]
            ),
            "contains_transaction_keywords": any(
                kw in message.lower() for kw in ["transfer", "payment", "send"]
            ),
            "contains_loan_keywords": any(
                kw in message.lower() for kw in ["loan", "mortgage", "credit"]
            ),
            "contains_fraud_keywords": any(
                kw in message.lower() for kw in ["fraud", "suspicious", "unauthorized"]
            ),
            "contains_help_keywords": any(
                kw in message.lower() for kw in ["help", "complain", "issue"]
            ),
            "is_question": message.endswith("?"),
            "has_numbers": any(char.isdigit() for char in message),
        }

        return features

    def _predict(self, features: Dict[str, Any]) -> str:
        """Predict agent type (simplified)"""
        # In production, use actual ML model
        # For now, use rule-based logic

        if features["contains_fraud_keywords"]:
            return "fraud_detection"
        elif features["contains_loan_keywords"]:
            return "loan"
        elif features["contains_transaction_keywords"]:
            return "transaction"
        elif features["contains_account_keywords"]:
            return "account"
        elif features["contains_help_keywords"]:
            return "customer_service"
        else:
            return "general"

    def _map_to_agent(self, prediction: str, available_agents: list) -> Optional[str]:
        """Map prediction to available agent"""
        for agent in available_agents:
            if agent.get("agent_type", "").startswith(prediction):
                return agent["agent_id"]
        return None
