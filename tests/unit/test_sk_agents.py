# Unit Tests for SK Components
"""Unit tests for Semantic Kernel agents and plugins"""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from src.core.semantic_kernel import (
    KernelFactory,
    SKAgent,
    SKRouterAgent,
    SKCoordinatorAgent,
    AccountPlugin,
    TransactionPlugin
)


class TestKernelFactory:
    """Test Kernel Factory"""
    
    def test_create_kernel(self):
        """Test kernel creation"""
        with patch.dict('os.environ', {
            'AZURE_OPENAI_API_KEY': 'test_key',
            'AZURE_OPENAI_ENDPOINT': 'https://test.openai.azure.com/'
        }):
            kernel = KernelFactory.create_kernel()
            assert kernel is not None
    
    def test_kernel_singleton(self):
        """Test kernel is singleton"""
        with patch.dict('os.environ', {
            'AZURE_OPENAI_API_KEY': 'test_key',
            'AZURE_OPENAI_ENDPOINT': 'https://test.openai.azure.com/'
        }):
            kernel1 = KernelFactory.create_kernel()
            kernel2 = KernelFactory.create_kernel()
            assert kernel1 is kernel2


class TestAccountPlugin:
    """Test Account Plugin"""
    
    def test_get_account_balance(self):
        """Test get account balance function"""
        plugin = AccountPlugin()
        result = plugin.get_account_balance("acc_123", "cust_456")
        assert "acc_123" in result
        assert "balance" in result.lower()
    
    def test_get_account_info(self):
        """Test get account info function"""
        plugin = AccountPlugin()
        result = plugin.get_account_info("acc_123")
        assert "acc_123" in result


class TestTransactionPlugin:
    """Test Transaction Plugin"""
    
    def test_get_recent_transactions(self):
        """Test get recent transactions"""
        plugin = TransactionPlugin()
        result = plugin.get_recent_transactions("acc_123", 5)
        assert "acc_123" in result
        assert "5" in result
    
    def test_transfer_funds(self):
        """Test transfer funds"""
        plugin = TransactionPlugin()
        result = plugin.transfer_funds("acc_from", "acc_to", 100.0)
        assert "acc_from" in result
        assert "acc_to" in result
        assert "100" in result


@pytest.mark.asyncio
class TestSKAgent:
    """Test SK Agent"""
    
    async def test_agent_initialization(self):
        """Test agent initialization"""
        with patch('src.core.semantic_kernel.kernel_factory.KernelFactory.create_kernel'):
            agent = SKAgent("test_001", "Test Agent", "Test description")
            assert agent.agent_id == "test_001"
            assert agent.name == "Test Agent"
    
    async def test_process_message(self):
        """Test message processing"""
        with patch('src.core.semantic_kernel.kernel_factory.KernelFactory.create_kernel') as mock_kernel:
            mock_kernel.return_value.invoke_prompt = AsyncMock(return_value="Test response")
            
            agent = SKAgent("test_001", "Test Agent", "Test description")
            result = await agent.process("Test message")
            
            assert result["success"] is True
            assert "response" in result


@pytest.mark.asyncio
class TestSKRouterAgent:
    """Test SK Router Agent"""
    
    async def test_route_query(self):
        """Test query routing"""
        with patch('src.core.semantic_kernel.kernel_factory.KernelFactory.create_kernel'):
            router = SKRouterAgent()
            
            with patch.object(router, 'process', return_value={
                "success": True,
                "response": "account_agent"
            }):
                result = await router.route_query(
                    "What is my balance?",
                    ["account_agent", "loan_agent"]
                )
                
                assert "target_agent" in result
                assert result["target_agent"] in ["account_agent", "loan_agent", "support_agent"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
