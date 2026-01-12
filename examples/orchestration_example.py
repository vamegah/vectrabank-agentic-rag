"""
Example usage of the orchestration layer for VectraBank
"""

import asyncio
import logging
from datetime import datetime

from src.orchestration.engines.workflow_engine import WorkflowEngine
from src.orchestration.engines.state_coordinator import SharedStateManager
from src.orchestration.engines.error_handler import ErrorHandler

from src.orchestration.patterns.sequential_orchestration import SequentialOrchestrator
from src.orchestration.patterns.parallel_orchestration import ParallelOrchestrator
from src.orchestration.patterns.fan_out_fan_in import FanOutFanInOrchestrator
from src.orchestration.patterns.saga_pattern import SagaOrchestrator

from src.orchestration.workflows.customer_onboarding import (
    CustomerOnboardingWorkflow,
    CustomerOnboardingInput,
)
from src.orchestration.workflows.loan_application import (
    LoanApplicationWorkflow,
    LoanApplicationInput,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ExampleAgent:
    """Example agent for demonstration"""

    def __init__(self, name: str):
        self.name = name

    async def execute(self, input_data: dict) -> dict:
        """Execute agent logic"""
        logger.info(f"Agent {self.name} executing with input: {input_data}")
        await asyncio.sleep(0.1)  # Simulate processing
        return {"result": f"Processed by {self.name}", "timestamp": datetime.utcnow().isoformat()}


async def demonstrate_workflow_engine():
    """Demonstrate workflow engine functionality"""
    logger.info("\n=== Demonstrating Workflow Engine ===")

    # Create workflow engine
    workflow_engine = WorkflowEngine()

    # Create some example agents
    agents = {
        "validation_agent": ExampleAgent("validation_agent"),
        "kyc_agent": ExampleAgent("kyc_agent"),
        "account_agent": ExampleAgent("account_agent"),
    }

    workflow_engine.agent_registry = agents

    # Create a simple workflow definition
    from src.orchestration.engines.workflow_engine import WorkflowDefinition, WorkflowStep

    workflow_def = WorkflowDefinition(
        workflow_id="demo_workflow",
        name="Demo Banking Workflow",
        steps=[
            WorkflowStep(
                step_id="step1",
                agent_name="validation_agent",
                agent_config={"mode": "strict"},
                timeout_seconds=10,
            ),
            WorkflowStep(
                step_id="step2",
                agent_name="kyc_agent",
                agent_config={"check_type": "standard"},
                timeout_seconds=10,
                depends_on=["step1"],
            ),
            WorkflowStep(
                step_id="step3",
                agent_name="account_agent",
                agent_config={"account_type": "checking"},
                timeout_seconds=10,
                depends_on=["step2"],
            ),
        ],
    )

    # Register workflow
    await workflow_engine.register_workflow(workflow_def)

    # Execute workflow
    instance = await workflow_engine.execute_workflow(
        "demo_workflow", {"customer_data": {"name": "John Doe", "email": "john@example.com"}}
    )

    logger.info(f"Workflow instance created: {instance.instance_id}")
    logger.info(f"Workflow status: {instance.status.value}")

    # Monitor completion
    while True:
        instance = await workflow_engine.get_workflow_status(instance.instance_id)
        if not instance or instance.status.value in ["completed", "failed", "cancelled"]:
            break
        await asyncio.sleep(1)

    if instance:
        logger.info(f"Workflow completed with status: {instance.status.value}")
        logger.info(f"Output data: {instance.output_data}")


async def demonstrate_sequential_orchestration():
    """Demonstrate sequential orchestration"""
    logger.info("\n=== Demonstrating Sequential Orchestration ===")

    workflow_engine = WorkflowEngine()
    sequential_orchestrator = SequentialOrchestrator(workflow_engine)

    # Create agents for sequential execution
    agents = [ExampleAgent("agent1"), ExampleAgent("agent2"), ExampleAgent("agent3")]

    # Execute agents sequentially
    result = await sequential_orchestrator.execute_agents_sequentially(
        agents, {"initial_data": "test"}, {"context": "demo"}
    )

    logger.info(f"Sequential execution result: {result}")


async def demonstrate_parallel_orchestration():
    """Demonstrate parallel orchestration"""
    logger.info("\n=== Demonstrating Parallel Orchestration ===")

    workflow_engine = WorkflowEngine()
    parallel_orchestrator = ParallelOrchestrator(workflow_engine)

    # Create agents for parallel execution
    agents = [
        ExampleAgent("parallel_agent1"),
        ExampleAgent("parallel_agent2"),
        ExampleAgent("parallel_agent3"),
        ExampleAgent("parallel_agent4"),
        ExampleAgent("parallel_agent5"),
    ]

    # Execute agents in parallel
    result = await parallel_orchestrator.execute_agents_parallel(
        agents, {"input_data": "parallel_test"}, max_concurrent=3
    )

    logger.info(f"Parallel execution completed")
    logger.info(f"Successful agents: {result['successful_agents']}")
    logger.info(f"Failed agents: {result['failed_agents']}")


async def demonstrate_banking_workflows():
    """Demonstrate banking workflows"""
    logger.info("\n=== Demonstrating Banking Workflows ===")

    workflow_engine = WorkflowEngine()

    # Create customer onboarding workflow
    onboarding_workflow = CustomerOnboardingWorkflow(workflow_engine)

    # Prepare onboarding input
    onboarding_input = CustomerOnboardingInput(
        customer_data={
            "first_name": "Jane",
            "last_name": "Smith",
            "email": "jane.smith@example.com",
            "phone": "+1234567890",
            "address": {
                "street": "123 Main St",
                "city": "New York",
                "state": "NY",
                "zip_code": "10001",
                "country": "USA",
            },
            "date_of_birth": "1985-05-15",
            "ssn": "123-45-6789",
        },
        identity_documents=[
            {"type": "id_proof", "number": "DL1234567", "state": "NY", "expiry_date": "2028-12-31"},
            {
                "type": "address_proof",
                "document": "utility_bill",
                "address": "123 Main St, New York, NY 10001",
            },
        ],
        initial_deposit=1000.00,
        requested_account_types=["checking", "savings"],
        source_channel="online",
        marketing_preferences={"email_marketing": True, "sms_alerts": True, "postal_mail": False},
    )

    logger.info("Customer onboarding workflow prepared")
    logger.info(
        f"Customer: {onboarding_input.customer_data['first_name']} {onboarding_input.customer_data['last_name']}"
    )

    # Create loan application workflow
    loan_workflow = LoanApplicationWorkflow(workflow_engine)

    # Prepare loan application input
    loan_input = LoanApplicationInput(
        applicant_data={
            "first_name": "John",
            "last_name": "Doe",
            "email": "john.doe@example.com",
            "annual_income": 75000,
            "employment_status": "employed",
            "employment_years": 5,
        },
        loan_details={"loan_type": "personal", "purpose": "home_improvement"},
        supporting_documents=[
            {"type": "pay_stub", "period": "last_month"},
            {"type": "tax_return", "year": 2023},
        ],
        requested_amount=15000.00,
        loan_term_months=36,
        purpose_of_loan="home_improvement",
    )

    logger.info("Loan application workflow prepared")
    logger.info(f"Loan amount: ${loan_input.requested_amount:,.2f}")
    logger.info(f"Loan term: {loan_input.loan_term_months} months")


async def demonstrate_saga_pattern():
    """Demonstrate saga pattern for distributed transactions"""
    logger.info("\n=== Demonstrating Saga Pattern ===")

    workflow_engine = WorkflowEngine()
    saga_orchestrator = SagaOrchestrator(workflow_engine)

    # Create a saga definition for fund transfer
    from src.orchestration.patterns.saga_pattern import SagaDefinition, SagaStep, SagaStepType

    saga_def = SagaDefinition(
        saga_id="fund_transfer_saga",
        name="Fund Transfer Saga",
        description="Saga for secure fund transfer between accounts",
        steps=[
            SagaStep(
                step_id="validate_accounts",
                name="Validate Source and Destination Accounts",
                step_type=SagaStepType.TRANSACTION,
                agent_name="account_validation_agent",
                agent_config={"validation_level": "strict"},
            ),
            SagaStep(
                step_id="check_funds",
                name="Check Available Funds",
                step_type=SagaStepType.TRANSACTION,
                agent_name="balance_check_agent",
                agent_config={"minimum_balance": 0},
                depends_on=["validate_accounts"],
            ),
            SagaStep(
                step_id="debit_source",
                name="Debit Source Account",
                step_type=SagaStepType.TRANSACTION,
                agent_name="debit_agent",
                agent_config={"transaction_type": "debit"},
                depends_on=["check_funds"],
                compensation_step_id="credit_source_compensation",
            ),
            SagaStep(
                step_id="credit_destination",
                name="Credit Destination Account",
                step_type=SagaStepType.TRANSACTION,
                agent_name="credit_agent",
                agent_config={"transaction_type": "credit"},
                depends_on=["debit_source"],
                compensation_step_id="debit_destination_compensation",
            ),
            SagaStep(
                step_id="send_notification",
                name="Send Transaction Notification",
                step_type=SagaStepType.NOTIFICATION,
                agent_name="notification_agent",
                agent_config={"channels": ["email", "sms"]},
                depends_on=["credit_destination"],
            ),
        ],
        compensation_policy="backward",
    )

    # Register saga
    await saga_orchestrator.register_saga(saga_def)

    logger.info(f"Saga registered: {saga_def.name}")
    logger.info(f"Number of steps: {len(saga_def.steps)}")

    # Demonstrate compensation steps
    for step in saga_def.steps:
        if step.compensation_step_id:
            logger.info(f"Step '{step.name}' has compensation: {step.compensation_step_id}")


async def demonstrate_error_handling():
    """Demonstrate error handling and recovery"""
    logger.info("\n=== Demonstrating Error Handling ===")

    from src.orchestration.engines.error_handler import ErrorHandler, ErrorContext

    error_handler = ErrorHandler()

    # Create an error context
    context = ErrorContext(
        workflow_id="demo_workflow",
        agent_id="validation_agent",
        step_id="step1",
        retry_count=0,
        input_data={"test": "data"},
        timestamp=datetime.utcnow(),
    )

    # Simulate an error
    test_error = Exception("Simulated timeout error: connection failed")

    # Handle error
    recovery_result = await error_handler.handle_error(test_error, context)

    logger.info(f"Error handled with recovery action: {recovery_result.get('action')}")
    logger.info(f"Recovery status: {recovery_result.get('status')}")


async def main():
    """Main demonstration function"""
    logger.info("Starting VectraBank Orchestration Layer Demonstration")
    logger.info("=" * 60)

    # Run demonstrations
    await demonstrate_workflow_engine()
    await demonstrate_sequential_orchestration()
    await demonstrate_parallel_orchestration()
    await demonstrate_saga_pattern()
    await demonstrate_error_handling()
    await demonstrate_banking_workflows()

    logger.info("\n" + "=" * 60)
    logger.info("Orchestration Layer Demonstration Completed")


if __name__ == "__main__":
    asyncio.run(main())
