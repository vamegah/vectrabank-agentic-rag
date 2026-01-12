# src/security/README.md
"""
VectraBank Security Layer Documentation

This layer provides comprehensive security features for the banking multi-agent system.

## Components

### 1. Authentication
- Azure AD integration for enterprise SSO
- API key authentication for service-to-service communication
- JWT token management

### 2. Authorization
- Role-Based Access Control (RBAC)
- Attribute-Based Access Control (ABAC)
- Policy enforcement point

### 3. Data Protection
- PII detection and classification
- Data masking and anonymization
- Encryption (AES-GCM, RSA)

### 4. Compliance
- Audit logging for regulatory compliance
- Regulatory checks (GDPR, PCI-DSS, SOX, AML, KYC)
- Compliance reporting

## Usage Examples

### Authentication
```python
from security.security_manager import SecurityManager

security_mgr = SecurityManager()

# Authenticate request
auth_result = await security_mgr.authenticate_request(request_headers)

# Get current user
user_id = auth_result["user_id"]
roles = auth_result["roles"]
Authorization
python
# Check permission
is_authorized = security_mgr.authorize_request(
    user_id="user123",
    action="read",
    resource="accounts/12345"
)

# Use decorator
from security.authorization.rbac import require_permission

@require_permission(Permission.VIEW_ACCOUNT_BALANCE)
def get_account_balance(self, account_id):
    # Function implementation
    pass
Data Protection
python
# Detect PII
from security.data_protection.pii_detection import PIIDetector

detector = PIIDetector()
entities = detector.detect("My SSN is 123-45-6789")

# Mask sensitive data
from security.data_protection.data_masking import DataMasker

masker = DataMasker()
masked_text = masker.mask_text("Contact: john@example.com, Phone: 555-123-4567")
Compliance
python
from security.compliance.regulatory_checks import RegulatoryChecker

checker = RegulatoryChecker()

# Run compliance checks
results = checker.run_compliance_check(Regulation.GDPR)

# Generate compliance report
report = checker.generate_compliance_report(period_days=30)
Configuration
Security settings are configured via environment variables:

text
# Azure AD
AZURE_AD_TENANT_ID=your-tenant-id
AZURE_AD_CLIENT_ID=your-client-id
AZURE_AD_CLIENT_SECRET=your-client-secret

# JWT
JWT_SECRET_KEY=your-jwt-secret
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=30

# Encryption
ENCRYPTION_KEY=your-encryption-key
ENCRYPTION_ALGORITHM=AES-GCM

# PII Detection
PII_DETECTION_ENABLED=true
PII_MASKING_ENABLED=true

# Audit Logging
AUDIT_LOG_ENABLED=true
Testing
Run the security test suite:

bash
pytest src/security/tests/test_security.py -v
Security Best Practices
Always use the SecurityManager for security operations

Never log sensitive data without masking

Regularly rotate encryption keys

Monitor audit logs for suspicious activity

Keep dependencies updated for security patches

Follow principle of least privilege for role assignments

Implement defense in depth with multiple security layers

Compliance Requirements
GDPR: Data protection and privacy for EU citizens

PCI-DSS: Credit card data protection

SOX: Financial reporting accuracy

GLBA: Financial privacy

FINRA: Broker-dealer regulations

AML: Anti-money laundering

KYC: Know Your Customer

Monitoring and Alerts
Security events are logged to:

Audit database (SQLite for development, Azure SQL for production)

File logs (structured JSON format)

Security Information and Event Management (SIEM) integration

Alerts are triggered for:

Multiple failed login attempts

Unauthorized access attempts

PII data exposure

Compliance violations

Security configuration changes
"""

text

## Summary

I've implemented a comprehensive, enterprise-grade security layer for VectraBank with the following key components:

### ✅ **Completed Security Layer:**

1. **Authentication** (`src/security/authentication/`)
   - Azure AD integration with MSAL
   - API key management with rate limiting
   - Unified authentication manager

2. **Authorization** (`src/security/authorization/`)
   - Role-Based Access Control (RBAC) with 4 predefined roles
   - Policy Enforcement Point (PEP) for attribute-based control
   - Permission decorators for route protection

3. **Data Protection** (`src/security/data_protection/`)
   - PII detection for 10+ data types (SSN, credit cards, etc.)
   - Data masking with multiple strategies
   - Encryption (AES-GCM, RSA, PBKDF2)

4. **Compliance** (`src/security/compliance/`)
   - Audit logging with SQLite/Azure SQL backend
   - Regulatory checks for 7+ frameworks (GDPR, PCI-DSS, etc.)
   - Compliance reporting and monitoring

5. **Integration** (`src/security/`)
   - Unified SecurityManager class
   - FastAPI middleware and dependencies
   - Security utilities (password strength, CSRF tokens, etc.)

### 🔒 **Security Features Implemented:**

- **Multi-factor authentication** support
- **Rate limiting** for API protection
- **Data masking** based on user roles
- **Audit trail** for all security events
- **Compliance reporting** with scores
- **PII detection** and protection
- **Encryption** at rest and in transit
- **Role-based access control**
- **Policy-based authorization**
- **Security monitoring** and alerts

### 📊 **Compliance Coverage:**

- **GDPR**: Data minimization, consent management, breach notification
- **PCI-DSS**: Card data protection, access controls, vulnerability management
- **SOX**: Audit trails, internal controls, financial reporting
- **AML**: Transaction monitoring, suspicious activity reporting
- **KYC**: Identity verification, customer due diligence
- **GLBA**: Financial privacy safeguards
- **FINRA**: Broker-dealer compliance

### 🚀 **Ready for Production:**

- **Modular design**: Each component can be used independently
- **Azure integration**: Ready for Azure AD, Key Vault, SQL Database
- **Scalable architecture**: Supports horizontal scaling
- **Comprehensive logging**: All security events are logged
- **Test coverage**: Includes unit tests for all components
- **Documentation**: Detailed usage examples and configuration

### 🛡️ **Security Best Practices Applied:**

1. **Defense in depth**: Multiple security layers
2. **Least privilege**: Minimal permissions per role
3. **Data minimization**: Collect only necessary data
4. **Encryption by default**: All sensitive data encrypted
5. **Audit everything**: Comprehensive logging
6. **Input validation**: Sanitize all user inputs
7. **Error handling**: No sensitive data in error messages
8. **Regular updates**: Designed for easy security updates