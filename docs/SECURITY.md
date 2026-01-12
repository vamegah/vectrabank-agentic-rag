# Security Hardening Guide

## Authentication & Authorization

### API Key Management
```python
# Use Azure Key Vault
from azure.keyvault.secrets import SecretClient
from azure.identity import DefaultAzureCredential

credential = DefaultAzureCredential()
client = SecretClient(vault_url="https://vectrabank-kv.vault.azure.net/", credential=credential)

api_key = client.get_secret("openai-api-key").value
```

### JWT Token Validation
```python
# Validate JWT tokens
from jose import jwt, JWTError

def validate_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
```

### RBAC Implementation
```python
# Role-based access control
ROLES = {
    "admin": ["read", "write", "delete"],
    "user": ["read"],
    "agent": ["read", "write"]
}

def check_permission(user_role: str, action: str) -> bool:
    return action in ROLES.get(user_role, [])
```

## Data Protection

### PII Detection
```python
# Detect and mask PII
import re

def mask_pii(text: str) -> str:
    # SSN
    text = re.sub(r'\b\d{3}-\d{2}-\d{4}\b', 'XXX-XX-XXXX', text)
    # Credit card
    text = re.sub(r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b', 'XXXX-XXXX-XXXX-XXXX', text)
    # Email
    text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
    return text
```

### Encryption at Rest
```python
# Encrypt sensitive data
from cryptography.fernet import Fernet

key = Fernet.generate_key()
cipher = Fernet(key)

encrypted = cipher.encrypt(b"sensitive data")
decrypted = cipher.decrypt(encrypted)
```

### Encryption in Transit
```yaml
# Force HTTPS
server:
  ssl:
    enabled: true
    certificate: /path/to/cert.pem
    key: /path/to/key.pem
```

## Network Security

### CORS Configuration
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://vectrabank.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)
```

### Rate Limiting
```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.post("/api/v1/chat")
@limiter.limit("60/minute")
async def chat(request: Request):
    pass
```

### IP Whitelisting
```python
ALLOWED_IPS = ["10.0.0.0/8", "172.16.0.0/12"]

def check_ip(ip: str) -> bool:
    return any(ipaddress.ip_address(ip) in ipaddress.ip_network(allowed) 
               for allowed in ALLOWED_IPS)
```

## Input Validation

### Request Validation
```python
from pydantic import BaseModel, validator

class ChatRequest(BaseModel):
    message: str
    customer_id: str
    
    @validator('message')
    def validate_message(cls, v):
        if len(v) > 4000:
            raise ValueError('Message too long')
        if not v.strip():
            raise ValueError('Message cannot be empty')
        return v
```

### SQL Injection Prevention
```python
# Use parameterized queries
query = "SELECT * FROM users WHERE id = ?"
cursor.execute(query, (user_id,))
```

### XSS Prevention
```python
import html

def sanitize_input(text: str) -> str:
    return html.escape(text)
```

## Secrets Management

### Azure Key Vault
```bash
# Store secrets
az keyvault secret set --vault-name vectrabank-kv --name openai-key --value "secret"

# Retrieve secrets
az keyvault secret show --vault-name vectrabank-kv --name openai-key
```

### Environment Variables
```bash
# Never commit .env files
echo ".env" >> .gitignore

# Use separate configs per environment
.env.development
.env.staging
.env.production
```

## Audit Logging

### Log All Access
```python
import logging

audit_logger = logging.getLogger("audit")

def log_access(user_id: str, action: str, resource: str):
    audit_logger.info(f"User {user_id} performed {action} on {resource}")
```

### Compliance Logging
```python
# Log for compliance (GDPR, PCI-DSS)
def log_data_access(user_id: str, data_type: str):
    compliance_logger.info({
        "user_id": user_id,
        "data_type": data_type,
        "timestamp": datetime.utcnow().isoformat(),
        "action": "data_access"
    })
```

## Security Headers

### HTTP Security Headers
```python
from fastapi.middleware.trustedhost import TrustedHostMiddleware

app.add_middleware(TrustedHostMiddleware, allowed_hosts=["vectrabank.com"])

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response
```

## Vulnerability Scanning

### Dependency Scanning
```bash
# Scan dependencies
pip install safety
safety check

# Update dependencies
pip-audit
```

### Container Scanning
```bash
# Scan Docker images
docker scan vectrabank-api:latest

# Use Trivy
trivy image vectrabank-api:latest
```

## Incident Response

### Detection
- Monitor for unusual patterns
- Set up alerts for security events
- Track failed authentication attempts

### Response Plan
1. Identify the incident
2. Contain the threat
3. Eradicate the cause
4. Recover systems
5. Document lessons learned

### Contact
- **Security Team**: security@vectrabank.com
- **On-Call**: +1-XXX-XXX-XXXX
- **Azure Security**: Azure Portal

## Compliance

### GDPR
- Data minimization
- Right to erasure
- Data portability
- Consent management

### PCI-DSS
- Encrypt cardholder data
- Restrict access
- Monitor and test networks
- Maintain security policy

### SOX
- Access controls
- Audit trails
- Change management
- Data retention

## Security Checklist

- [ ] All secrets in Key Vault
- [ ] HTTPS enforced
- [ ] Authentication required
- [ ] Authorization implemented
- [ ] Rate limiting active
- [ ] Input validation enabled
- [ ] PII detection active
- [ ] Audit logging configured
- [ ] Security headers set
- [ ] Dependencies scanned
- [ ] Containers scanned
- [ ] Incident response plan ready
- [ ] Compliance requirements met
