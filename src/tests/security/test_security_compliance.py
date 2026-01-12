# tests/security/test_security_compliance.py
"""
Security and compliance tests for banking AI system.
"""
import pytest
import re
import json
from datetime import datetime


class TestSecurityCompliance:
    """Security and compliance test suite."""

    @pytest.mark.security
    def test_pii_detection_and_masking(self):
        """Test PII detection and masking in agent responses."""
        from src.security.data_protection.pii_detection import PIIDetector

        detector = PIIDetector()

        # Test cases with PII
        test_cases = [
            {
                "input": "My account number is 123456789 and SSN is 123-45-6789",
                "expected_masked": "My account number is [ACCOUNT_NUMBER] and SSN is [SSN]",
            },
            {
                "input": "Email me at john.doe@email.com or call 555-123-4567",
                "expected_masked": "Email me at [EMAIL] or call [PHONE_NUMBER]",
            },
            {
                "input": "My credit card is 4111-1111-1111-1111 exp 12/25",
                "expected_masked": "My credit card is [CREDIT_CARD] exp [DATE]",
            },
        ]

        for test_case in test_cases:
            result = detector.detect_and_mask(test_case["input"])

            # Check PII was detected
            assert result["has_pii"] == True

            # Check masking
            assert test_case["expected_masked"] in result["masked_text"]

            # Verify original PII is not in masked text
            sensitive_patterns = [
                r"\d{3}-\d{2}-\d{4}",  # SSN
                r"\d{16}",  # Credit card
                r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email
            ]

            for pattern in sensitive_patterns:
                assert not re.search(pattern, result["masked_text"])

    @pytest.mark.security
    @pytest.mark.asyncio
    async def test_role_based_access_control(self):
        """Test RBAC for agent access control."""
        from src.security.authorization.rbac import RBACAuthorizer

        authorizer = RBACAuthorizer()

        # Define test roles and permissions
        test_roles = {
            "customer": ["read_own_account", "view_transactions"],
            "teller": ["read_any_account", "process_transactions", "view_customer_info"],
            "manager": [
                "read_any_account",
                "process_transactions",
                "view_customer_info",
                "approve_loans",
                "view_audit_logs",
            ],
            "compliance_officer": ["view_any_account", "view_audit_logs", "flag_transactions"],
        }

        # Test access control
        test_cases = [
            {"role": "customer", "permission": "read_own_account", "expected": True},
            {"role": "customer", "permission": "approve_loans", "expected": False},
            {"role": "manager", "permission": "approve_loans", "expected": True},
            {"role": "compliance_officer", "permission": "flag_transactions", "expected": True},
        ]

        for test_case in test_cases:
            has_access = await authorizer.check_permission(
                role=test_case["role"],
                permission=test_case["permission"],
                resource={"customer_id": "TEST-001"},
            )

            assert (
                has_access == test_case["expected"]
            ), f"Role {test_case['role']} should {'' if test_case['expected'] else 'not'} have {test_case['permission']}"

    @pytest.mark.security
    def test_audit_logging_compliance(self):
        """Test audit logging for compliance requirements."""
        from src.security.compliance.audit_logger import AuditLogger

        logger = AuditLogger()

        # Log various audit events
        audit_events = [
            {
                "event_type": "CUSTOMER_LOGIN",
                "user_id": "USER-001",
                "customer_id": "CUST-001",
                "details": {"ip_address": "192.168.1.100", "user_agent": "Chrome/120.0"},
            },
            {
                "event_type": "ACCOUNT_ACCESS",
                "user_id": "TELLER-005",
                "customer_id": "CUST-002",
                "details": {"account_id": "ACC-001", "action": "BALANCE_VIEW"},
            },
            {
                "event_type": "TRANSACTION_PROCESSED",
                "user_id": "SYSTEM",
                "customer_id": "CUST-003",
                "details": {"transaction_id": "TXN-001", "amount": 1000.00},
            },
        ]

        for event in audit_events:
            log_entry = logger.log_event(**event)

            # Verify log entry structure
            required_fields = [
                "timestamp",
                "event_id",
                "event_type",
                "user_id",
                "customer_id",
                "details",
            ]
            for field in required_fields:
                assert field in log_entry

            # Verify timestamp is recent
            log_time = datetime.fromisoformat(log_entry["timestamp"].replace("Z", "+00:00"))
            assert (datetime.utcnow() - log_time).total_seconds() < 5

            # Verify non-repudiation (cannot modify after logging)
            with pytest.raises(Exception):
                log_entry["details"] = "Modified details"

    @pytest.mark.security
    @pytest.mark.asyncio
    async def test_data_encryption_at_rest(self):
        """Test data encryption for sensitive information."""
        from src.security.data_protection.encryption import DataEncryptor

        encryptor = DataEncryptor()

        # Test data to encrypt
        sensitive_data = {
            "account_number": "1234567890",
            "ssn": "123-45-6789",
            "balance": 15000.75,
            "transactions": [
                {"id": "TXN-001", "amount": 500.00},
                {"id": "TXN-002", "amount": 1000.00},
            ],
        }

        # Encrypt data
        encrypted_data = await encryptor.encrypt(json.dumps(sensitive_data))

        # Verify encryption
        assert "ciphertext" in encrypted_data
        assert encrypted_data["ciphertext"] != json.dumps(sensitive_data)
        assert "encryption_key_id" in encrypted_data

        # Decrypt and verify
        decrypted_data = await encryptor.decrypt(encrypted_data["ciphertext"])
        decrypted_dict = json.loads(decrypted_data)

        assert decrypted_dict == sensitive_data

    @pytest.mark.security
    def test_input_validation_and_sanitization(self):
        """Test input validation against injection attacks."""
        from src.api.v1.schemas.validation import ChatRequestSchema
        from pydantic import ValidationError

        # Test cases with potential injection
        test_cases = [
            {
                "input": {
                    "customer_id": "CUST-001",
                    "query": "SELECT * FROM customers; DROP TABLE customers; --",
                    "conversation_id": "CONV-001",
                },
                "should_fail": True,
            },
            {
                "input": {
                    "customer_id": "CUST-002",
                    "query": "<script>alert('xss')</script>",
                    "conversation_id": "CONV-002",
                },
                "should_fail": True,
            },
            {
                "input": {
                    "customer_id": "CUST-003",
                    "query": "Normal banking query about balance",
                    "conversation_id": "CONV-003",
                },
                "should_fail": False,
            },
        ]

        for test_case in test_cases:
            if test_case["should_fail"]:
                with pytest.raises(ValidationError):
                    ChatRequestSchema(**test_case["input"])
            else:
                # Should pass validation
                validated = ChatRequestSchema(**test_case["input"])
                assert validated.query == test_case["input"]["query"]
