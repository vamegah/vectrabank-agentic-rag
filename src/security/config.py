# src/security/config.py
"""
Security configuration management for VectraBank.
Handles environment-specific security settings.
"""
import os
from typing import Dict, Any, Optional
from pydantic import Field, SecretStr
from enum import Enum

from pydantic_settings import BaseSettings


class SecurityEnvironment(str, Enum):
    """Security environment types"""

    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class SecurityConfig(BaseSettings):
    """Security configuration model"""

    # Environment
    environment: SecurityEnvironment = Field(
        default=SecurityEnvironment.DEVELOPMENT, env="SECURITY_ENVIRONMENT"
    )

    # Azure AD Configuration
    azure_ad_tenant_id: str = Field(..., env="AZURE_AD_TENANT_ID")
    azure_ad_client_id: str = Field(..., env="AZURE_AD_CLIENT_ID")
    azure_ad_client_secret: SecretStr = Field(..., env="AZURE_AD_CLIENT_SECRET")
    azure_ad_instance: str = Field(
        default="https://login.microsoftonline.com", env="AZURE_AD_INSTANCE"
    )

    # JWT Configuration
    jwt_secret_key: SecretStr = Field(..., env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")
    jwt_access_token_expire_minutes: int = Field(default=30, env="JWT_ACCESS_TOKEN_EXPIRE_MINUTES")

    # API Key Configuration
    api_key_header_name: str = Field(default="X-API-Key", env="API_KEY_HEADER")
    api_key_cache_ttl: int = Field(default=300, env="API_KEY_CACHE_TTL")

    # Encryption Configuration
    encryption_key: SecretStr = Field(..., env="ENCRYPTION_KEY")
    encryption_algorithm: str = Field(default="AES-GCM", env="ENCRYPTION_ALGORITHM")

    # PII Configuration
    pii_detection_enabled: bool = Field(default=True, env="PII_DETECTION_ENABLED")
    pii_masking_enabled: bool = Field(default=True, env="PII_MASKING_ENABLED")

    # Compliance Configuration
    audit_log_enabled: bool = Field(default=True, env="AUDIT_LOG_ENABLED")
    regulatory_compliance_mode: str = Field(default="GDPR", env="REGULATORY_COMPLIANCE_MODE")

    # Rate Limiting
    rate_limit_enabled: bool = Field(default=True, env="RATE_LIMIT_ENABLED")
    rate_limit_requests_per_minute: int = Field(default=100, env="RATE_LIMIT_REQUESTS_PER_MINUTE")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


class SecurityPolicy:
    """Security policy definitions for VectraBank"""

    # Role definitions
    ROLES = {
        "customer": {
            "permissions": [
                "view_account_balance",
                "view_transaction_history",
                "initiate_transfer",
                "view_statements",
            ]
        },
        "customer_service": {
            "permissions": [
                "view_customer_accounts",
                "assist_with_transactions",
                "reset_customer_password",
                "view_customer_profile",
            ]
        },
        "fraud_analyst": {
            "permissions": [
                "view_all_transactions",
                "flag_suspicious_activity",
                "freeze_accounts",
                "view_audit_logs",
            ]
        },
        "admin": {
            "permissions": ["manage_users", "configure_system", "view_all_data", "manage_agents"]
        },
    }

    # PII Data Types for detection
    PII_PATTERNS = {
        "ssn": r"\b\d{3}[-]?\d{2}[-]?\d{4}\b",
        "credit_card": r"\b(?:\d[ -]*?){13,16}\b",
        "bank_account": r"\b\d{8,17}\b",
        "phone": r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    }

    # Data classification levels
    DATA_CLASSIFICATION = {"public": 1, "internal": 2, "confidential": 3, "restricted": 4}


# Global security configuration instance
security_config: Optional[SecurityConfig] = None


def get_security_config() -> SecurityConfig:
    """Get or create security configuration"""
    global security_config
    if security_config is None:
        security_config = SecurityConfig()
    return security_config
