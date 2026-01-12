# src/security/tests/test_security.py
"""
Security layer test suite.
"""
import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock
from datetime import datetime, timedelta

from ..config import SecurityConfig, SecurityEnvironment
from ..authentication.authentication_manager import AuthenticationManager
from ..authorization.rbac import RoleBasedAccessControl, Permission, Role
from ..data_protection.pii_detection import PIIDetector, PIIType
from ..data_protection.data_masking import DataMasker, MaskingStrategy
from ..compliance.audit_logger import AuditLogger, AuditEventType, AuditSeverity
from ..compliance.regulatory_checks import RegulatoryChecker, Regulation


class TestSecurityConfig:
    """Test security configuration"""

    def test_config_loading(self):
        """Test that config loads correctly"""
        config = SecurityConfig(
            azure_ad_tenant_id="test-tenant",
            azure_ad_client_id="test-client",
            azure_ad_client_secret="test-secret",
            jwt_secret_key="test-jwt-key",
            encryption_key="test-encryption-key",
        )

        assert config.environment == SecurityEnvironment.DEVELOPMENT
        assert config.azure_ad_tenant_id == "test-tenant"
        assert config.pii_detection_enabled == True


class TestAuthentication:
    """Test authentication functionality"""

    @pytest.fixture
    def auth_manager(self):
        """Create authentication manager"""
        config = SecurityConfig(
            azure_ad_tenant_id="test",
            azure_ad_client_id="test",
            azure_ad_client_secret="test",
            jwt_secret_key="test",
            encryption_key="test",
        )
        return AuthenticationManager()

    @pytest.mark.asyncio
    async def test_api_key_auth(self):
        """Test API key authentication"""
        # This would test API key generation and validation
        pass


class TestRBAC:
    """Test Role-Based Access Control"""

    @pytest.fixture
    def rbac(self):
        """Create RBAC instance"""
        return RoleBasedAccessControl()

    def test_role_assignment(self, rbac):
        """Test role assignment"""
        user_id = "test-user-123"
        role = Role.CUSTOMER

        # Assign role
        success = rbac.assign_role_to_user(user_id, role)
        assert success == True

        # Check assigned roles
        roles = rbac.get_user_roles(user_id)
        assert role in roles

        # Check permissions
        permissions = rbac.get_user_permissions(user_id)
        assert Permission.VIEW_ACCOUNT_BALANCE in permissions

    def test_permission_check(self, rbac):
        """Test permission checking"""
        user_id = "test-user-456"
        rbac.assign_role_to_user(user_id, Role.CUSTOMER_SERVICE)

        # Check for permission
        has_permission = rbac.has_permission(user_id, Permission.VIEW_CUSTOMER_ACCOUNTS)
        assert has_permission == True

        # Check for permission not in role
        has_permission = rbac.has_permission(user_id, Permission.MANAGE_USERS)
        assert has_permission == False


class TestPIIDetection:
    """Test PII detection"""

    @pytest.fixture
    def detector(self):
        """Create PII detector"""
        return PIIDetector()

    def test_ssn_detection(self, detector):
        """Test SSN detection"""
        text = "My SSN is 123-45-6789"
        entities = detector.detect(text)

        assert len(entities) > 0
        assert entities[0].type == PIIType.SSN
        assert entities[0].value == "123-45-6789"

    def test_email_detection(self, detector):
        """Test email detection"""
        text = "Contact me at test@example.com"
        entities = detector.detect(text)

        assert len(entities) > 0
        assert entities[0].type == PIIType.EMAIL
        assert entities[0].value == "test@example.com"

    def test_credit_card_detection(self, detector):
        """Test credit card detection"""
        text = "Card number: 4111-1111-1111-1111"
        entities = detector.detect(text)

        assert len(entities) > 0
        assert entities[0].type == PIIType.CREDIT_CARD


class TestDataMasking:
    """Test data masking"""

    @pytest.fixture
    def masker(self):
        """Create data masker"""
        return DataMasker()

    def test_ssn_masking(self, masker):
        """Test SSN masking"""
        ssn = "123-45-6789"
        masked = masker._apply_masking_strategy(ssn, PIIType.SSN, MaskingStrategy.PARTIAL)

        # Should show only last 4 digits
        assert masked.endswith("6789")
        assert "***-**" in masked

    def test_email_masking(self, masker):
        """Test email masking"""
        email = "john.doe@example.com"
        masked = masker._apply_masking_strategy(email, PIIType.EMAIL, MaskingStrategy.PARTIAL)

        # Should mask local part
        assert "@example.com" in masked
        assert "***" in masked


class TestAuditLogging:
    """Test audit logging"""

    @pytest.fixture
    def audit_logger(self):
        """Create audit logger"""
        return AuditLogger()

    def test_log_event(self, audit_logger):
        """Test logging an event"""
        # This would test audit logging functionality
        pass


class TestRegulatoryCompliance:
    """Test regulatory compliance checks"""

    @pytest.fixture
    def checker(self):
        """Create regulatory checker"""
        return RegulatoryChecker()

    def test_gdpr_compliance(self, checker):
        """Test GDPR compliance checks"""
        results = checker.run_compliance_check(Regulation.GDPR)

        assert len(results) > 0
        # All checks should pass in test environment
        assert all(r.is_compliant for r in results)

    def test_aml_compliance(self, checker):
        """Test AML compliance checks"""
        results = checker.run_compliance_check(Regulation.AML)

        assert len(results) > 0
        assert all(r.is_compliant for r in results)


class TestIntegration:
    """Test security components integration"""

    @pytest.fixture
    def security_manager(self):
        """Create security manager"""
        from ..security_manager import SecurityManager

        return SecurityManager()

    @pytest.mark.asyncio
    async def test_full_flow(self, security_manager):
        """Test complete security flow"""
        # This would test authentication -> authorization -> data protection
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
