# src/security/__init__.py
"""
VectraBank Security Layer

This module provides comprehensive security features for the banking multi-agent system.
Includes authentication, authorization, data protection, and compliance.
"""

__version__ = "1.0.0"
__all__ = [
    "AuthenticationManager",
    "AuthorizationManager",
    "DataProtectionManager",
    "ComplianceManager",
]

from .authentication.azure_ad_auth import AzureADAuthentication
from .authorization.rbac import RoleBasedAccessControl
from .data_protection.pii_detection import PIIDetector
from .compliance.audit_logger import AuditLogger
