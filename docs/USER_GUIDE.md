# VectraBank User Guide

## Getting Started

### Prerequisites
- Python 3.11+
- Azure account with OpenAI access
- API credentials

### Installation

```bash
# Clone repository
git clone https://github.com/vectrabank/agentic-rag.git
cd vectrabank-agentic-rag

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials
```

### Quick Start

```bash
# Run tests
python run_tests.py all

# Start API
uvicorn src.api.main:app --reload

# Access API docs
open http://localhost:8000/docs
```

## Using the API

### Authentication

All requests require a Bearer token:

```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:8000/api/v1/chat/conversation
```

### Chat Endpoint

Send a banking query:

```bash
curl -X POST http://localhost:8000/api/v1/chat/conversation \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "message": "What is my account balance?",
    "customer_id": "cust_12345",
    "context": {}
  }'
```

Response:

```json
{
  "status": "success",
  "response": "Your current balance is $5,432.10",
  "conversation_id": "conv_001",
  "agent_type": "account_agent",
  "confidence_score": 0.95,
  "sources": [],
  "suggested_actions": ["View transactions", "Download statement"],
  "processing_time_ms": 850
}
```

### Multi-Turn Conversations

Continue a conversation:

```bash
curl -X POST http://localhost:8000/api/v1/chat/conversation \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -d '{
    "message": "Show me recent transactions",
    "customer_id": "cust_12345",
    "context": {
      "conversation_id": "conv_001"
    }
  }'
```

### Get Conversation History

```bash
curl -X GET http://localhost:8000/api/v1/chat/conversation/conv_001 \
  -H "Authorization: Bearer YOUR_TOKEN"
```

## Available Agents

### Account Agent
Handles account-related queries:
- Account balance
- Account information
- Statements

### Loan Agent
Handles loan queries:
- Loan eligibility
- Interest rates
- Application process

### Fraud Agent
Handles security queries:
- Suspicious activity
- Fraud reports
- Security alerts

### Document Agent
Handles policy queries:
- Banking policies
- Requirements
- FAQs

### Support Agent
Handles general queries:
- General assistance
- Product information
- Customer support

## Common Use Cases

### Check Account Balance

```json
{
  "message": "What is my account balance?",
  "customer_id": "cust_12345"
}
```

### Apply for Loan

```json
{
  "message": "I want to apply for a personal loan of $10,000",
  "customer_id": "cust_12345"
}
```

### Report Fraud

```json
{
  "message": "I see a suspicious transaction on my card",
  "customer_id": "cust_12345"
}
```

### Get Policy Information

```json
{
  "message": "What are the requirements for opening a savings account?",
  "customer_id": "cust_12345"
}
```

## Error Handling

### Common Errors

**401 Unauthorized**
```json
{
  "status": "error",
  "message": "Invalid or missing authentication token"
}
```

**429 Too Many Requests**
```json
{
  "status": "error",
  "message": "Rate limit exceeded. Please try again later."
}
```

**500 Internal Server Error**
```json
{
  "status": "error",
  "message": "An error occurred processing your request",
  "request_id": "uuid"
}
```

## Best Practices

### 1. Use Conversation IDs
Maintain conversation context by passing conversation_id:

```json
{
  "message": "...",
  "context": {
    "conversation_id": "conv_001"
  }
}
```

### 2. Handle Rate Limits
Implement exponential backoff for rate limit errors.

### 3. Cache Responses
Cache responses on client side when appropriate.

### 4. Provide Context
Include relevant context for better responses:

```json
{
  "message": "...",
  "context": {
    "customer_id": "cust_123",
    "account_type": "checking",
    "region": "US"
  }
}
```

### 5. Monitor Performance
Track response times and adjust timeout settings.

## Troubleshooting

### Slow Responses
- Check network connectivity
- Verify Azure services are operational
- Review cache hit ratio

### Authentication Errors
- Verify token is valid
- Check token expiration
- Ensure correct permissions

### Empty Responses
- Verify query is clear
- Check if relevant documents exist
- Review agent routing

## Support

- **Documentation**: https://docs.vectrabank.com
- **API Status**: https://status.vectrabank.com
- **Support Email**: support@vectrabank.com
- **GitHub Issues**: https://github.com/vectrabank/agentic-rag/issues

## Limits

- **Request Rate**: 60/minute, 1000/hour
- **Message Length**: 4000 characters
- **Conversation History**: 100 messages
- **Response Time**: <2 seconds (target)
