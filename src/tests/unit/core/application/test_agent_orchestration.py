# tests/unit/core/application/test_agent_orchestration.py
"""
Unit tests for agent orchestration service.
"""
import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock
from typing import List


class TestAgentOrchestration:
    """Test suite for agent orchestration service."""

    @pytest.mark.asyncio
    async def test_sequential_orchestration(self, mock_semantic_kernel):
        """Test sequential agent orchestration."""
        from src.core.application.services.agent_orchestration import SequentialOrchestrator

        # Mock agents
        mock_agent1 = AsyncMock()
        mock_agent1.process.return_value = {"result": "Agent 1 response"}

        mock_agent2 = AsyncMock()
        mock_agent2.process.return_value = {"result": "Agent 2 response"}

        orchestrator = SequentialOrchestrator(mock_semantic_kernel)
        orchestrator.add_agent("agent1", mock_agent1)
        orchestrator.add_agent("agent2", mock_agent2)

        # Execute orchestration
        context = {"query": "Test query", "customer_id": "CUST-001"}
        result = await orchestrator.orchestrate(context)

        # Verify both agents were called
        mock_agent1.process.assert_called_once_with(context)
        mock_agent2.process.assert_called_once()

        # Verify result contains both responses
        assert "agent1" in result
        assert "agent2" in result
        assert result["agent1"]["result"] == "Agent 1 response"

    @pytest.mark.asyncio
    async def test_parallel_orchestration(self, mock_semantic_kernel):
        """Test parallel agent orchestration."""
        from src.core.application.services.agent_orchestration import ParallelOrchestrator

        # Create mock agents with different processing times
        async def slow_agent(context):
            await asyncio.sleep(0.1)
            return {"result": "Slow agent response"}

        async def fast_agent(context):
            return {"result": "Fast agent response"}

        orchestrator = ParallelOrchestrator(mock_semantic_kernel)

        # Add agents
        mock_slow_agent = AsyncMock()
        mock_slow_agent.process = slow_agent

        mock_fast_agent = AsyncMock()
        mock_fast_agent.process = fast_agent

        orchestrator.add_agent("slow_agent", mock_slow_agent)
        orchestrator.add_agent("fast_agent", mock_fast_agent)

        # Execute parallel orchestration
        context = {"query": "Parallel test"}
        start_time = asyncio.get_event_loop().time()
        result = await orchestrator.orchestrate(context)
        end_time = asyncio.get_event_loop().time()

        # Verify parallel execution (should be ~0.1s, not 0.2s)
        execution_time = end_time - start_time
        assert execution_time < 0.15  # With some overhead

        # Verify both agents completed
        assert "slow_agent" in result
        assert "fast_agent" in result

    @pytest.mark.asyncio
    async def test_conditional_orchestration(self, mock_semantic_kernel):
        """Test conditional agent routing based on context."""
        from src.core.application.services.agent_orchestration import ConditionalOrchestrator

        # Mock routing function
        def route_agent(context):
            if "fraud" in context.get("query", "").lower():
                return ["fraud_detection_agent"]
            elif "balance" in context.get("query", "").lower():
                return ["account_agent"]
            return ["default_agent"]

        orchestrator = ConditionalOrchestrator(mock_semantic_kernel, routing_function=route_agent)

        # Mock agents
        mock_fraud_agent = AsyncMock()
        mock_fraud_agent.process.return_value = {"fraud_score": 0.8}

        mock_account_agent = AsyncMock()
        mock_account_agent.process.return_value = {"balance": 1500.75}

        orchestrator.add_agent("fraud_detection_agent", mock_fraud_agent)
        orchestrator.add_agent("account_agent", mock_account_agent)

        # Test fraud query routing
        fraud_context = {"query": "I think there's fraud on my account"}
        fraud_result = await orchestrator.orchestrate(fraud_context)
        mock_fraud_agent.process.assert_called_once()

        # Test balance query routing
        balance_context = {"query": "What's my account balance?"}
        balance_result = await orchestrator.orchestrate(balance_context)
        mock_account_agent.process.assert_called_once()

    @pytest.mark.asyncio
    async def test_orchestration_error_handling(self, mock_semantic_kernel):
        """Test error handling in orchestration."""
        from src.core.application.services.agent_orchestration import SequentialOrchestrator
        from src.core.application.services.agent_orchestration import OrchestrationError

        orchestrator = SequentialOrchestrator(mock_semantic_kernel)

        # Mock agent that raises exception
        mock_error_agent = AsyncMock()
        mock_error_agent.process.side_effect = Exception("Agent failed")

        orchestrator.add_agent("error_agent", mock_error_agent)

        # Should raise OrchestrationError
        with pytest.raises(OrchestrationError):
            await orchestrator.orchestrate({"query": "test"})

        # Verify error context is preserved
        orchestrator.set_error_handler(lambda e, c: {"error": str(e), "context": c})
        result = await orchestrator.orchestrate({"query": "test"})
        assert "error" in result
        assert "Agent failed" in result["error"]
