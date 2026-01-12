# Router agent
"""
Router Agent for intelligent routing of queries to appropriate specialized agents.
"""
from typing import Dict, List, Any, Optional, Tuple
import re
from datetime import datetime, timezone
from collections import defaultdict

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent
import logging

logger = logging.getLogger(__name__)


class RoutingRule(BaseModel):
    """Rule for routing queries to agents."""

    rule_id: str
    pattern: str  # Regex pattern or keyword
    target_agent_id: str
    priority: int = 1
    confidence_threshold: float = 0.8
    context_requirements: Optional[List[str]] = None
    fallback_agent_id: Optional[str] = None
    enabled: bool = True


class RoutingDecision(BaseModel):
    """Result of routing decision."""

    target_agent_id: str
    confidence: float
    rule_matched: str
    reasoning: str
    alternatives: List[Tuple[str, float]] = []  # (agent_id, confidence)


class RouterAgent(RAGAgent):
    """
    Router agent for intelligent query routing.

    Responsibilities:
    - Analyze incoming queries
    - Match queries to routing rules
    - Select appropriate specialized agents
    - Load balancing between agents
    - Fallback routing
    """

    def __init__(
        self,
        agent_id: str = "router_001",
        name: str = "Intelligent Router",
        description: str = "Routes banking queries to appropriate specialized agents",
        **kwargs,
    ):
        """
        Initialize Router Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.ROUTER,
            name=name,
            description=description,
            capabilities=[AgentCapability.DECISION_MAKING, AgentCapability.VALIDATION],
            **kwargs,
        )

        # Routing configuration
        self.routing_rules: Dict[str, RoutingRule] = {}
        self.agent_capabilities: Dict[str, List[str]] = {}
        self.agent_load: Dict[str, Dict[str, Any]] = defaultdict(
            lambda: {"requests": 0, "active": 0, "response_times": [], "last_used": None}
        )

        # Initialize default routing rules
        self._initialize_default_rules()

    def _initialize_default_rules(self):
        """Initialize default routing rules for banking."""
        default_rules = [
            # Account-related queries
            RoutingRule(
                rule_id="account_balance",
                pattern=r"(?i)(balance|account.*balance|how much.*account)",
                target_agent_id="account_agent",
                priority=1,
                confidence_threshold=0.9,
            ),
            RoutingRule(
                rule_id="account_statement",
                pattern=r"(?i)(statement|account.*statement|transaction.*history)",
                target_agent_id="account_agent",
                priority=1,
            ),
            # Transaction-related queries
            RoutingRule(
                rule_id="transaction_inquiry",
                pattern=r"(?i)(transaction|transfer|send.*money|payment)",
                target_agent_id="transaction_agent",
                priority=1,
            ),
            RoutingRule(
                rule_id="fraud_concern",
                pattern=r"(?i)(fraud|unauthorized|suspicious|stolen.*card)",
                target_agent_id="fraud_detection_agent",
                priority=2,  # Higher priority for fraud
            ),
            # Loan-related queries
            RoutingRule(
                rule_id="loan_application",
                pattern=r"(?i)(loan|mortgage|borrow|interest.*rate)",
                target_agent_id="loan_agent",
                priority=1,
            ),
            # Investment queries
            RoutingRule(
                rule_id="investment_advice",
                pattern=r"(?i)(invest|investment|portfolio|stock|bond)",
                target_agent_id="investment_agent",
                priority=1,
            ),
            # Customer support
            RoutingRule(
                rule_id="general_support",
                pattern=r"(?i)(help|support|assistance|question|issue)",
                target_agent_id="support_agent",
                priority=3,  # Lower priority
                fallback_agent_id="query_handler_agent",
            ),
            # FAQ and policy queries
            RoutingRule(
                rule_id="faq_query",
                pattern=r"(?i)(what is|how to|can i|policy|procedure)",
                target_agent_id="faq_agent",
                priority=2,
            ),
            # KYC and compliance
            RoutingRule(
                rule_id="kyc_query",
                pattern=r"(?i)(kyc|verification|identity|document.*upload)",
                target_agent_id="kyc_agent",
                priority=1,
            ),
            # Fallback rule (should be last)
            RoutingRule(
                rule_id="fallback",
                pattern=".*",
                target_agent_id="query_handler_agent",
                priority=10,  # Lowest priority
                confidence_threshold=0.0,
            ),
        ]

        for rule in default_rules:
            self.add_routing_rule(rule)

    def add_routing_rule(self, rule: RoutingRule):
        """
        Add a routing rule.

        Args:
            rule: Routing rule to add
        """
        self.routing_rules[rule.rule_id] = rule
        logger.info(f"Added routing rule: {rule.rule_id} -> {rule.target_agent_id}")

    def register_agent_capability(self, agent_id: str, capabilities: List[str]):
        """
        Register agent capabilities.

        Args:
            agent_id: Agent identifier
            capabilities: List of capability strings
        """
        self.agent_capabilities[agent_id] = capabilities
        logger.info(f"Registered capabilities for agent {agent_id}: {capabilities}")

    async def route_query(
        self,
        query: str,
        context: Optional[AgentContext] = None,
        available_agents: Optional[List[str]] = None,
    ) -> RoutingDecision:
        """
        Route a query to the most appropriate agent.

        Args:
            query: User query
            context: Agent context
            available_agents: List of available agent IDs

        Returns:
            RoutingDecision with target agent and confidence
        """
        logger.debug(f"Routing query: {query[:100]}...")

        # Normalize query
        normalized_query = query.lower().strip()

        # Get available agents (filter if provided)
        agents_to_consider = available_agents or list(self.agent_capabilities.keys())

        # Evaluate routing rules
        rule_matches = []
        for rule_id, rule in self.routing_rules.items():
            if not rule.enabled:
                continue

            if rule.target_agent_id not in agents_to_consider:
                continue

            # Check if rule pattern matches
            if self._matches_pattern(normalized_query, rule.pattern):
                confidence = self._calculate_match_confidence(normalized_query, rule)

                # Check confidence threshold
                if confidence >= rule.confidence_threshold:
                    rule_matches.append(
                        {
                            "rule_id": rule_id,
                            "agent_id": rule.target_agent_id,
                            "confidence": confidence,
                            "priority": rule.priority,
                        }
                    )

        if rule_matches:
            # Sort by priority (lower is higher priority), then confidence
            rule_matches.sort(key=lambda x: (x["priority"], -x["confidence"]))

            best_match = rule_matches[0]
            alternatives = [
                (match["agent_id"], match["confidence"])
                for match in rule_matches[1:4]  # Top 3 alternatives
            ]

            # Apply load balancing
            final_agent_id = self._apply_load_balancing(best_match["agent_id"], alternatives)

            reasoning = f"Matched rule '{best_match['rule_id']}' with confidence {best_match['confidence']:.2f}"

            return RoutingDecision(
                target_agent_id=final_agent_id,
                confidence=best_match["confidence"],
                rule_matched=best_match["rule_id"],
                reasoning=reasoning,
                alternatives=alternatives,
            )

        # No rule matched, use fallback
        fallback_agent = self._find_fallback_agent(agents_to_consider)

        return RoutingDecision(
            target_agent_id=fallback_agent,
            confidence=0.1,
            rule_matched="fallback",
            reasoning="No specific rule matched, using fallback agent",
            alternatives=[],
        )

    def _matches_pattern(self, query: str, pattern: str) -> bool:
        """
        Check if query matches pattern.

        Args:
            query: Normalized query
            pattern: Pattern to match

        Returns:
            bool: True if matches
        """
        try:
            if pattern == ".*":
                return True

            # Try regex match
            if pattern.startswith("(?i)"):
                # Case-insensitive regex
                return bool(re.search(pattern, query, re.IGNORECASE))
            else:
                # Simple string contains (for backward compatibility)
                return pattern in query
        except re.error:
            # Fallback to simple contains
            return pattern.lower() in query

    def _calculate_match_confidence(self, query: str, rule: RoutingRule) -> float:
        """
        Calculate confidence score for a rule match.

        Args:
            query: Normalized query
            rule: Routing rule

        Returns:
            Confidence score between 0 and 1
        """
        # Base confidence from pattern matching
        if rule.pattern == ".*":
            base_confidence = 0.1  # Fallback rule
        else:
            # Calculate match strength
            pattern_words = set(re.findall(r"\b\w+\b", rule.pattern.lower()))
            query_words = set(re.findall(r"\b\w+\b", query.lower()))

            if not pattern_words:
                base_confidence = 0.5
            else:
                # Jaccard similarity
                intersection = len(pattern_words.intersection(query_words))
                union = len(pattern_words.union(query_words))
                base_confidence = intersection / union if union > 0 else 0

        # Adjust based on rule priority (higher priority = higher confidence)
        priority_adjustment = 1.0 / max(rule.priority, 1)

        # Apply context requirements if any
        context_factor = 1.0
        if rule.context_requirements:
            # This would check if context has required data
            # For now, assume context is available
            context_factor = 0.9

        final_confidence = min(base_confidence * priority_adjustment * context_factor, 1.0)

        return round(final_confidence, 2)

    def _apply_load_balancing(
        self, primary_agent: str, alternatives: List[Tuple[str, float]]
    ) -> str:
        """
        Apply load balancing between agents.

        Args:
            primary_agent: Primary agent from routing
            alternatives: Alternative agents with confidence

        Returns:
            Selected agent ID
        """
        # Check if primary agent is overloaded
        primary_load = self.agent_load[primary_agent]

        if primary_load["active"] > 10:  # Threshold for overload
            # Find least loaded alternative with similar confidence
            for agent_id, confidence in alternatives:
                if confidence > 0.7:  # Minimum confidence for alternative
                    agent_load = self.agent_load[agent_id]
                    if agent_load["active"] < 5:  # Prefer less loaded agents
                        logger.info(f"Load balancing: switched from {primary_agent} to {agent_id}")
                        return agent_id

        return primary_agent

    def _find_fallback_agent(self, available_agents: List[str]) -> str:
        """Find a fallback agent."""
        # Look for agents with "general" or "query_handler" capabilities
        for agent_id in available_agents:
            capabilities = self.agent_capabilities.get(agent_id, [])
            if "general_query" in capabilities or "fallback" in capabilities:
                return agent_id

        # Return first available agent
        return available_agents[0] if available_agents else "query_handler_agent"

    def update_agent_load(
        self, agent_id: str, request_started: bool = True, response_time: Optional[float] = None
    ):
        """
        Update agent load statistics.

        Args:
            agent_id: Agent identifier
            request_started: Whether a request started or ended
            response_time: Response time in seconds (if request ended)
        """
        load_info = self.agent_load[agent_id]

        if request_started:
            load_info["active"] += 1
            load_info["requests"] += 1
        else:
            load_info["active"] = max(0, load_info["active"] - 1)

            if response_time is not None:
                load_info["response_times"].append(response_time)
                # Keep only last 100 response times
                if len(load_info["response_times"]) > 100:
                    load_info["response_times"] = load_info["response_times"][-100:]

        load_info["last_used"] = datetime.now(timezone.utc)

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process incoming query and route to appropriate agent.

        Args:
            message: AgentMessage to process

        Returns:
            AgentResponse with routing decision or direct response
        """
        start_time = datetime.now(timezone.utc)

        try:
            content = message.content

            if isinstance(content, dict):
                query = content.get("query", "")
                direct_response = content.get("direct_response", False)

                if not query:
                    return AgentResponse(
                        success=False,
                        error="Query is required in message content",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Make routing decision
                routing_decision = await self.route_query(
                    query, message.context, available_agents=list(self.agent_capabilities.keys())
                )

                # Update load for target agent
                self.update_agent_load(routing_decision.target_agent_id, request_started=True)

                execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

                if direct_response:
                    # Return routing decision directly
                    return AgentResponse(
                        success=True,
                        data={
                            "routing_decision": routing_decision.dict(),
                            "query": query,
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        },
                        agent_id=self.agent_id,
                        execution_time=execution_time,
                        next_actions=["forward_to_agent"],
                    )
                else:
                    # This would forward to the target agent
                    # For now, return the decision
                    return AgentResponse(
                        success=True,
                        data={
                            "routed_to": routing_decision.target_agent_id,
                            "confidence": routing_decision.confidence,
                            "reasoning": routing_decision.reasoning,
                        },
                        agent_id=self.agent_id,
                        execution_time=execution_time,
                        next_actions=[],
                    )
            else:
                # Assume content is the query string
                query = str(content)
                routing_decision = await self.route_query(query, message.context)

                execution_time = (datetime.utcnow() - start_time).total_seconds()

                return AgentResponse(
                    success=True,
                    data={
                        "routed_to": routing_decision.target_agent_id,
                        "confidence": routing_decision.confidence,
                        "reasoning": routing_decision.reasoning,
                    },
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=[],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_routing_stats(self) -> Dict[str, Any]:
        """Get routing statistics."""
        total_requests = sum(info["requests"] for info in self.agent_load.values())
        active_agents = sum(1 for info in self.agent_load.values() if info["active"] > 0)

        agent_stats = {}
        for agent_id, load_info in self.agent_load.items():
            if load_info["response_times"]:
                avg_response_time = sum(load_info["response_times"]) / len(
                    load_info["response_times"]
                )
            else:
                avg_response_time = 0

            agent_stats[agent_id] = {
                "total_requests": load_info["requests"],
                "active_requests": load_info["active"],
                "avg_response_time": avg_response_time,
                "last_used": load_info["last_used"],
            }

        return {
            "total_routing_requests": total_requests,
            "active_agents": active_agents,
            "rules_count": len(self.routing_rules),
            "agent_stats": agent_stats,
        }

    def list_routing_rules(self) -> List[Dict[str, Any]]:
        """List all routing rules."""
        return [
            {
                "rule_id": rule.rule_id,
                "pattern": rule.pattern,
                "target_agent": rule.target_agent_id,
                "priority": rule.priority,
                "confidence_threshold": rule.confidence_threshold,
                "enabled": rule.enabled,
            }
            for rule in self.routing_rules.values()
        ]
