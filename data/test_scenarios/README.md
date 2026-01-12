# Test conversation scenarios
# Test Scenarios

Test scenarios for evaluating the VectraBank multi-agent system.

## Directory Structure
test_scenarios/
├── functional/
│ ├── account_management/
│ ├── transaction_processing/
│ ├── fraud_detection/
│ └── customer_service/
├── performance/
│ ├── load_tests/
│ ├── stress_tests/
│ └── endurance_tests/
├── security/
│ ├── authentication_tests/
│ ├── authorization_tests/
│ └── data_protection_tests/
├── integration/
│ ├── api_integration/
│ ├── agent_coordination/
│ └── system_integration/
└── regression/
├── smoke_tests/
├── sanity_tests/
└── full_regression/


## Test File Format

### JSON Format
```json
{
  "test_id": "ACC-001",
  "name": "Check Balance - Happy Path",
  "description": "Customer successfully checks account balance",
  "category": "functional",
  "priority": "high",
  "prerequisites": ["customer_has_account", "account_has_balance"],
  "steps": [
    {
      "step": 1,
      "action": "customer_requests",
      "input": "What's my checking account balance?",
      "expected_agent": "verification_agent"
    },
    {
      "step": 2, 
      "action": "agent_responds",
      "expected_output_contains": ["verify", "identity", "account"],
      "next_agent": "balance_agent"
    }
  ],
  "expected_results": {
    "response_time": "<5000ms",
    "accuracy": ">95%",
    "customer_satisfaction": ">=4/5"
  }
}

Running Tests
Use the test runner script:

bash
python scripts/monitoring/run_tests.py --scenario functional/account_management
Adding New Tests
Create test file in appropriate category

Follow naming convention: [category]_[number].json

Include prerequisites and expected results

Add to test registry