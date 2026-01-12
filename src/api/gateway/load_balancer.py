# Load balancer
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod
import asyncio
import random
import time
from datetime import datetime, timedelta, timezone
import statistics


class LoadBalancer(ABC):
    """Abstract base class for load balancing strategies"""

    @abstractmethod
    async def select_agent(self, agents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select an agent based on load balancing strategy"""
        pass


class RoundRobinLoadBalancer(LoadBalancer):
    """Round-robin load balancing"""

    def __init__(self):
        self.current_index = 0
        self._lock = asyncio.Lock()

    async def select_agent(self, agents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select next agent in rotation"""
        if not agents:
            raise ValueError("No agents available")

        async with self._lock:
            agent = agents[self.current_index]
            self.current_index = (self.current_index + 1) % len(agents)
            return agent


class RandomLoadBalancer(LoadBalancer):
    """Random load balancing"""

    async def select_agent(self, agents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select random agent"""
        if not agents:
            raise ValueError("No agents available")

        return random.choice(agents)


class LeastConnectionsLoadBalancer(LoadBalancer):
    """Least connections load balancing"""

    async def select_agent(self, agents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select agent with fewest active connections"""
        if not agents:
            raise ValueError("No agents available")

        return min(agents, key=lambda a: a.get("current_load", 0))


class WeightedRoundRobinLoadBalancer(LoadBalancer):
    """Weighted round-robin load balancing"""

    def __init__(self, weights: Optional[Dict[str, int]] = None):
        self.weights = weights or {}
        self.current_weights = {}
        self._lock = asyncio.Lock()

    async def select_agent(self, agents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select agent using weighted round-robin"""
        if not agents:
            raise ValueError("No agents available")

        async with self._lock:
            # Initialize weights
            for agent in agents:
                agent_id = agent["agent_id"]
                if agent_id not in self.current_weights:
                    self.current_weights[agent_id] = self.weights.get(agent_id, 1)

            # Find agent with maximum current weight
            selected_agent = max(agents, key=lambda a: self.current_weights[a["agent_id"]])

            # Reduce weight of selected agent
            self.current_weights[selected_agent["agent_id"]] -= sum(
                self.current_weights.values()
            ) // len(agents)

            # Add original weights to all agents
            for agent_id in self.current_weights:
                self.current_weights[agent_id] += self.weights.get(agent_id, 1)

            return selected_agent


class AdaptiveLoadBalancer(LoadBalancer):
    """Adaptive load balancing based on response time and success rate"""

    def __init__(self, history_size: int = 100):
        self.history_size = history_size
        self.agent_history: Dict[str, List[Dict[str, Any]]] = {}
        self._lock = asyncio.Lock()

    async def select_agent(self, agents: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Select agent based on historical performance"""
        if not agents:
            raise ValueError("No agents available")

        async with self._lock:
            # Calculate score for each agent
            scores = []
            for agent in agents:
                agent_id = agent["agent_id"]
                history = self.agent_history.get(agent_id, [])

                if not history:
                    # No history, use default score
                    score = 1.0
                else:
                    # Calculate score based on recent performance
                    recent_history = history[-10:]  # Last 10 requests

                    # Calculate success rate
                    success_rate = sum(1 for h in recent_history if h.get("success", False)) / len(
                        recent_history
                    )

                    # Calculate average response time
                    response_times = [h.get("response_time", 1000) for h in recent_history]
                    avg_response_time = statistics.mean(response_times) if response_times else 1000

                    # Normalize response time (lower is better)
                    response_score = max(0, 1 - (avg_response_time / 5000))

                    # Combine scores
                    score = success_rate * 0.7 + response_score * 0.3

                scores.append((agent, score))

            # Select agent with highest score
            selected_agent, _ = max(scores, key=lambda x: x[1])
            return selected_agent

    async def record_result(self, agent_id: str, success: bool, response_time: float):
        """Record result for agent"""
        async with self._lock:
            if agent_id not in self.agent_history:
                self.agent_history[agent_id] = []

            self.agent_history[agent_id].append(
                {"timestamp": time.time(), "success": success, "response_time": response_time}
            )

            # Trim history
            if len(self.agent_history[agent_id]) > self.history_size:
                self.agent_history[agent_id] = self.agent_history[agent_id][-self.history_size :]


class LoadBalancerManager:
    """Manage multiple load balancers"""

    def __init__(self):
        self.load_balancers: Dict[str, LoadBalancer] = {}
        self.default_balancer = RoundRobinLoadBalancer()

    def get_balancer(
        self, service_type: str, strategy: str = "round_robin", **kwargs
    ) -> LoadBalancer:
        """Get or create load balancer for service type"""
        key = f"{service_type}:{strategy}"

        if key not in self.load_balancers:
            if strategy == "random":
                balancer = RandomLoadBalancer()
            elif strategy == "least_connections":
                balancer = LeastConnectionsLoadBalancer()
            elif strategy == "weighted_round_robin":
                balancer = WeightedRoundRobinLoadBalancer(**kwargs)
            elif strategy == "adaptive":
                balancer = AdaptiveLoadBalancer(**kwargs)
            else:  # round_robin
                balancer = RoundRobinLoadBalancer()

            self.load_balancers[key] = balancer

        return self.load_balancers[key]

    async def select_agent(
        self,
        service_type: str,
        agents: List[Dict[str, Any]],
        strategy: str = "round_robin",
        **kwargs,
    ) -> Dict[str, Any]:
        """Select agent using specified strategy"""
        balancer = self.get_balancer(service_type, strategy, **kwargs)
        return await balancer.select_agent(agents)


class HealthCheckManager:
    """Manage agent health checks"""

    def __init__(self, check_interval: int = 30):
        self.check_interval = check_interval
        self.agent_status: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    async def check_agent_health(self, agent: Dict[str, Any]) -> bool:
        """Check if agent is healthy"""
        try:
            # In production, this would make an actual health check request
            # For now, simulate based on agent status
            status = agent.get("status", "unknown")
            load = agent.get("current_load", 0)
            capacity = agent.get("max_capacity", 1)

            # Simple health check logic
            is_healthy = status == "active" and load < capacity * 0.9  # Not overloaded

            async with self._lock:
                self.agent_status[agent["agent_id"]] = {
                    "healthy": is_healthy,
                    "last_check": datetime.now(timezone.utc),
                    "load": load,
                    "capacity": capacity,
                }

            return is_healthy

        except Exception:
            return False

    async def filter_healthy_agents(self, agents: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Filter out unhealthy agents"""
        healthy_agents = []

        for agent in agents:
            agent_id = agent["agent_id"]

            # Check if we have recent health status
            if agent_id in self.agent_status:
                status = self.agent_status[agent_id]
                last_check = status["last_check"]

                # If check is recent, use cached status
                if datetime.now(timezone.utc) - last_check < timedelta(seconds=self.check_interval):
                    if status["healthy"]:
                        healthy_agents.append(agent)
                    continue

            # Perform health check
            is_healthy = await self.check_agent_health(agent)
            if is_healthy:
                healthy_agents.append(agent)

        return healthy_agents

    def get_health_status(self) -> Dict[str, Dict[str, Any]]:
        """Get health status of all checked agents"""
        return self.agent_status.copy()
