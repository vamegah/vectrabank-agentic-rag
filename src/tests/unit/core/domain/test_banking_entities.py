# tests/unit/core/domain/test_banking_entities.py
"""
Unit tests for banking domain entities.
"""
import pytest
from datetime import datetime
from decimal import Decimal


class TestBankingEntities:
    """Test suite for banking entities."""

    def test_customer_entity_creation(self, banking_customer):
        """Test customer entity creation and validation."""
        from src.core.domain.entities.banking_entities import Customer

        customer = Customer(**banking_customer)

        assert customer.customer_id == "CUST-001"
        assert customer.name == "John Doe"
        assert customer.kyc_status == "VERIFIED"
        assert len(customer.accounts) == 2

    def test_customer_email_validation(self):
        """Test customer email validation."""
        from src.core.domain.entities.banking_entities import Customer

        # Valid email
        customer_data = {
            "customer_id": "CUST-002",
            "name": "Test User",
            "email": "valid@email.com",
            "accounts": [],
            "kyc_status": "PENDING",
        }
        customer = Customer(**customer_data)
        assert customer.email == "valid@email.com"

        # Invalid email should raise error
        customer_data["email"] = "invalid-email"
        with pytest.raises(ValueError):
            Customer(**customer_data)

    def test_account_entity_operations(self, bank_account_data):
        """Test account entity operations."""
        from src.core.domain.entities.banking_entities import BankAccount

        account = BankAccount(**bank_account_data)

        # Test deposit
        initial_balance = account.balance
        deposit_amount = Decimal("1000.50")
        account.deposit(deposit_amount)
        assert account.balance == initial_balance + deposit_amount

        # Test withdrawal
        withdrawal_amount = Decimal("500.25")
        account.withdraw(withdrawal_amount)
        assert account.balance == initial_balance + deposit_amount - withdrawal_amount

        # Test insufficient funds
        with pytest.raises(ValueError, match="Insufficient funds"):
            account.withdraw(Decimal("20000.00"))

    def test_transaction_entity(self, banking_transaction):
        """Test transaction entity."""
        from src.core.domain.entities.banking_entities import Transaction

        transaction = Transaction(**banking_transaction)

        assert transaction.transaction_id == "TXN-001"
        assert transaction.type == "DEBIT"
        assert transaction.amount == Decimal("250.50")
        assert transaction.status == "COMPLETED"

        # Test transaction categorization
        transaction.categorize("ONLINE_SHOPPING")
        assert transaction.category == "ONLINE_SHOPPING"

    @pytest.mark.parametrize(
        "risk_profile,expected_limit",
        [
            ("LOW", 5000),
            ("MODERATE", 10000),
            ("HIGH", 20000),
        ],
    )
    def test_customer_risk_limits(self, risk_profile, expected_limit):
        """Test customer risk-based transaction limits."""
        from src.core.domain.entities.banking_entities import Customer

        customer_data = {
            "customer_id": "CUST-003",
            "name": "Risk Test",
            "email": "risk@test.com",
            "accounts": [],
            "risk_profile": risk_profile,
            "kyc_status": "VERIFIED",
        }

        customer = Customer(**customer_data)
        assert customer.get_transaction_limit() == expected_limit
