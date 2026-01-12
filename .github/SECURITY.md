# Security Policy

## Reporting a Vulnerability

We take the security of VectraBank seriously. If you believe you've found a security vulnerability, please follow these steps:

### Responsible Disclosure
1. **DO NOT** disclose the vulnerability publicly
2. Email security@vectrabank.example.com with:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fixes (if any)
3. We will acknowledge receipt within 24 hours
4. We will investigate and provide updates regularly
5. We will coordinate public disclosure timing

### Scope
The following are in scope for vulnerability reporting:
- The main VectraBank Agentic RAG application
- API endpoints
- Authentication/authorization mechanisms
- Data storage and transmission
- Dependency vulnerabilities affecting our stack

### Out of Scope
- Security issues in dependencies that don't affect VectraBank
- Theoretical vulnerabilities without proof-of-concept
- Social engineering attacks
- Physical security breaches

## Security Updates

We regularly update dependencies and conduct security scans:
- Weekly dependency updates
- Automated security scanning in CI/CD
- Regular penetration testing
- Compliance with banking security standards

## Supported Versions

We provide security updates for the following versions:

| Version | Supported          |
| ------- | ------------------ |
| 2.x.x   | ✅ Active support  |
| 1.x.x   | ⚠️ Security fixes only |
| < 1.0.0 | ❌ Not supported   |

## Security Best Practices

### For Developers
- Never commit secrets or credentials
- Use environment variables for configuration
- Follow principle of least privilege
- Regular security training

### For Deployment
- Use HTTPS everywhere
- Implement rate limiting
- Regular security patching
- Monitor security logs

## Contact

**Security Team:** security@vectrabank.example.com  
**PGP Key:** [Link to public key]  
**Response Time:** 24-48 hours for initial response

## Acknowledgments

We thank security researchers who help us keep VectraBank secure. Responsible disclosures will be acknowledged in our security advisories.
