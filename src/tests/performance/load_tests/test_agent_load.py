# tests/performance/load_tests/test_agent_load.py
"""
Load tests for agent performance under high traffic.
"""
import pytest
import asyncio
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import statistics
from locust import HttpUser, task, between, events
import json


class TestAgentLoadPerformance:
    """Load testing for agent system performance."""

    @pytest.fixture
    def load_test_config(self):
        """Load test configuration."""
        return {
            "base_url": "http://localhost:8000",
            "concurrent_users": [10, 50, 100, 200],
            "duration_per_test": 60,  # seconds
            "ramp_up_time": 10,  # seconds
            "acceptable_latency": {"p95": 2000, "p99": 5000},  # 2 seconds  # 5 seconds
        }

    @pytest.mark.performance
    @pytest.mark.slow
    def test_concurrent_customer_queries(self, load_test_config):
        """Test concurrent customer query handling."""
        import requests
        from threading import Thread
        import queue

        base_url = load_test_config["base_url"]
        results = []
        errors = []

        def make_request(query_data, result_queue, error_queue):
            """Make API request and record results."""
            try:
                start_time = time.time()
                response = requests.post(
                    f"{base_url}/api/v1/chat",
                    json=query_data,
                    headers={"Content-Type": "application/json"},
                    timeout=10,
                )
                end_time = time.time()

                result_queue.put(
                    {
                        "latency": (end_time - start_time) * 1000,  # Convert to ms
                        "status_code": response.status_code,
                        "success": response.status_code == 200,
                    }
                )
            except Exception as e:
                error_queue.put(str(e))

        # Test different user loads
        for num_users in load_test_config["concurrent_users"]:
            print(f"\nTesting with {num_users} concurrent users...")

            result_queue = queue.Queue()
            error_queue = queue.Queue()

            # Create test data
            test_queries = []
            for i in range(num_users):
                test_queries.append(
                    {
                        "customer_id": f"LOAD-TEST-{i}",
                        "query": "What's my account balance and recent transactions?",
                        "conversation_id": f"CONV-LOAD-{i}",
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

            # Execute concurrent requests
            threads = []
            start_time = time.time()

            for query_data in test_queries:
                thread = Thread(target=make_request, args=(query_data, result_queue, error_queue))
                threads.append(thread)
                thread.start()

            # Wait for all threads to complete
            for thread in threads:
                thread.join()

            end_time = time.time()

            # Collect results
            test_results = []
            while not result_queue.empty():
                test_results.append(result_queue.get())

            # Calculate metrics
            latencies = [r["latency"] for r in test_results]
            success_rate = sum(1 for r in test_results if r["success"]) / len(test_results) * 100

            metrics = {
                "concurrent_users": num_users,
                "total_time": end_time - start_time,
                "requests_per_second": num_users / (end_time - start_time),
                "avg_latency_ms": statistics.mean(latencies) if latencies else 0,
                "p95_latency_ms": (
                    statistics.quantiles(latencies, n=20)[18] if len(latencies) >= 20 else 0
                ),
                "p99_latency_ms": (
                    statistics.quantiles(latencies, n=100)[98] if len(latencies) >= 100 else 0
                ),
                "success_rate": success_rate,
                "error_count": error_queue.qsize(),
            }

            results.append(metrics)

            # Print summary
            print(f"  Success Rate: {success_rate:.2f}%")
            print(f"  Avg Latency: {metrics['avg_latency_ms']:.2f}ms")
            print(f"  P95 Latency: {metrics['p95_latency_ms']:.2f}ms")
            print(f"  RPS: {metrics['requests_per_second']:.2f}")

        # Generate performance report
        self.generate_performance_report(results, load_test_config)

        # Assert performance requirements
        for metric in results:
            assert (
                metric["success_rate"] >= 95
            ), f"Success rate below 95% for {metric['concurrent_users']} users"
            assert (
                metric["p95_latency_ms"] <= load_test_config["acceptable_latency"]["p95"]
            ), f"P95 latency too high for {metric['concurrent_users']} users"

    def generate_performance_report(self, results, config):
        """Generate performance test report."""
        report = {
            "timestamp": datetime.utcnow().isoformat(),
            "test_config": config,
            "results": results,
            "summary": self._analyze_results(results),
        }

        # Save report to file
        report_file = f"performance_report_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, "w") as f:
            json.dump(report, f, indent=2)

        print(f"\nPerformance report saved to: {report_file}")
        return report

    def _analyze_results(self, results):
        """Analyze performance results."""
        analysis = {"max_supported_users": 0, "bottleneck_detected": False, "recommendations": []}

        for result in results:
            if result["success_rate"] >= 95 and result["p95_latency_ms"] <= 2000:
                analysis["max_supported_users"] = result["concurrent_users"]

            # Detect bottlenecks
            if result["p95_latency_ms"] > 1000:
                analysis["bottleneck_detected"] = True
                analysis["recommendations"].append(
                    f"High latency detected at {result['concurrent_users']} users. "
                    f"Consider scaling agent instances or optimizing RAG retrieval."
                )

        return analysis

    @pytest.mark.performance
    @pytest.mark.asyncio
    async def test_agent_memory_usage(self):
        """Test memory usage under load."""
        import psutil
        import os
        import asyncio

        from src.agents.base.base_agent import BaseAgent
        from src.agents.specialized.customer_service.query_handler_agent import QueryHandlerAgent

        # Track memory usage
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss / 1024 / 1024  # MB

        # Create multiple agent instances
        agents = []
        for i in range(100):  # Create 100 agent instances
            agent = QueryHandlerAgent(agent_id=f"agent-{i}", model="gpt-4", temperature=0.1)
            agents.append(agent)

        # Simulate processing
        tasks = []
        for agent in agents:
            task = agent.process({"query": "Test query"})
            tasks.append(task)

        await asyncio.gather(*tasks)

        # Check final memory
        final_memory = process.memory_info().rss / 1024 / 1024
        memory_increase = final_memory - initial_memory

        print(f"\nMemory Usage Test:")
        print(f"  Initial: {initial_memory:.2f} MB")
        print(f"  Final: {final_memory:.2f} MB")
        print(f"  Increase: {memory_increase:.2f} MB")

        # Assert memory limits
        assert memory_increase < 500, f"Memory increase too high: {memory_increase} MB"

        # Cleanup
        del agents
        import gc

        gc.collect()


# Locust load test definition
class AgentLoadTest(HttpUser):
    """Locust load test for agent API."""

    wait_time = between(1, 3)

    def on_start(self):
        """Initialize test user."""
        self.customer_id = f"LOCUST-{self.user_id}"
        self.conversation_id = f"CONV-LOCUST-{self.user_id}"

    @task(3)
    def test_account_balance_query(self):
        """Test account balance queries."""
        payload = {
            "customer_id": self.customer_id,
            "query": "What's my current account balance?",
            "conversation_id": self.conversation_id,
        }

        with self.client.post(
            "/api/v1/chat",
            json=payload,
            headers={"Content-Type": "application/json"},
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Status: {response.status_code}")

    @task(2)
    def test_transaction_history_query(self):
        """Test transaction history queries."""
        payload = {
            "customer_id": self.customer_id,
            "query": "Show me my last 5 transactions",
            "conversation_id": self.conversation_id,
        }

        self.client.post("/api/v1/chat", json=payload)

    @task(1)
    def test_complex_financial_query(self):
        """Test complex financial queries."""
        payload = {
            "customer_id": self.customer_id,
            "query": "What investment options do I have for saving $10,000?",
            "conversation_id": self.conversation_id,
        }

        self.client.post("/api/v1/chat", json=payload)
