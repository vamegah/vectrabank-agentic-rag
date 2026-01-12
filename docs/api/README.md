
## Step 5: API Documentation (`docs/api/README.md`)

```markdown
# VectraBank API Documentation

## Overview
VectraBank provides a comprehensive REST API for interacting with the multi-agent banking assistant system. All API endpoints require authentication and support versioning.

## Base URL
https://api.vectrabank.com/v1

## Authentication
All API requests require authentication using OAuth 2.0 Bearer tokens obtained from Azure Active Directory.

### Getting an Access Token
```bash
curl -X POST \
  https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'client_id={client_id}&client_secret={client_secret}&scope=api://{api_client_id}/.default&grant_type=client_credentials'
Using the Access Token
bash
curl -X GET \
  https://api.vectrabank.com/v1/health \
  -H 'Authorization: Bearer {access_token}' \
  -H 'Content-Type: application/json'
Rate Limiting
Standard Tier: 100 requests per minute per API key

Premium Tier: 1000 requests per minute per API key

Enterprise: Custom limits based on agreement

Headers included in response:

http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1609459200
Error Handling
All errors follow the same JSON structure:

json
{
  "error": {
    "code": "invalid_request",
    "message": "The request was invalid",
    "details": [
      {
        "field": "query_text",
        "issue": "Field is required"
      }
    ],
    "correlation_id": "corr_123456789",
    "timestamp": "2024-01-15T10:30:00Z"
  }
}
Common Error Codes
Code	Description	HTTP Status
invalid_request	Request validation failed	400
authentication_failed	Invalid or missing credentials	401
insufficient_permissions	User lacks required permissions	403
resource_not_found	Requested resource doesn't exist	404
rate_limit_exceeded	Too many requests	429
internal_error	Server-side error	500
service_unavailable	Service temporarily unavailable	503
Endpoints
1. Chat API
POST /chat/completions
Submit a banking query to the multi-agent system.

Request:

json
{
  "session_id": "session_abc123",
  "query_text": "What's my account balance and recent transactions?",
  "channel": "web",
  "customer_context": {
    "customer_id": "cust_123456",
    "preferences": {
      "language": "en",
      "currency": "USD"
    }
  },
  "agent_preferences": {
    "primary_agent": "account_agent",
    "supporting_agents": ["transaction_agent", "faq_agent"],
    "retrieval_mode": "hybrid"
  },
  "metadata": {
    "device_info": {
      "platform": "web",
      "browser": "chrome"
    },
    "location": {
      "country": "US",
      "timezone": "America/New_York"
    }
  }
}
Response:

json
{
  "response_id": "resp_789012",
  "session_id": "session_abc123",
  "response_text": "Your current account balance is $12,345.67. Here are your recent transactions...",
  "agent_interactions": [
    {
      "agent_id": "account_agent",
      "agent_type": "account",
      "action": "balance_retrieval",
      "timestamp": "2024-01-15T10:30:00Z",
      "confidence": 0.95
    },
    {
      "agent_id": "transaction_agent",
      "agent_type": "transaction",
      "action": "transaction_history",
      "timestamp": "2024-01-15T10:30:01Z",
      "confidence": 0.92
    }
  ],
  "sources": [
    {
      "type": "account_statement",
      "document_id": "stmt_202401",
      "relevance": 0.89,
      "citation": "Monthly statement Jan 2024, page 2"
    }
  ],
  "suggested_actions": [
    {
      "action": "view_detailed_statement",
      "label": "View Detailed Statement",
      "url": "/statements/2024-01"
    },
    {
      "action": "transfer_funds",
      "label": "Transfer Funds",
      "url": "/transfer"
    }
  ],
  "metadata": {
    "processing_time_ms": 1250,
    "agents_used": 2,
    "retrieval_sources": 3,
    "confidence_score": 0.93
  }
}
2. Agent Management API
GET /agents
List all available agents in the system.

Query Parameters:

status (optional): Filter by agent status (active, inactive, maintenance)

type (optional): Filter by agent type (customer_service, operations, compliance)

page (optional): Page number for pagination (default: 1)

limit (optional): Items per page (default: 20, max: 100)

Response:

json
{
  "agents": [
    {
      "agent_id": "agent_account_001",
      "name": "Account Management Agent",
      "type": "customer_service",
      "description": "Handles account-related queries including balances, statements, and account details",
      "status": "active",
      "capabilities": [
        "balance_retrieval",
        "statement_generation",
        "account_details"
      ],
      "performance_metrics": {
        "avg_response_time_ms": 850,
        "success_rate": 0.98,
        "total_queries_handled": 12500
      },
      "health": {
        "cpu_usage": 45.2,
        "memory_usage": 67.8,
        "last_heartbeat": "2024-01-15T10:29:30Z"
      },
      "created_at": "2024-01-01T00:00:00Z",
      "updated_at": "2024-01-15T10:00:00Z"
    }
  ],
  "pagination": {
    "total": 42,
    "page": 1,
    "limit": 20,
    "pages": 3
  }
}
GET /agents/{agent_id}/metrics
Get performance metrics for a specific agent.

Response:

json
{
  "agent_id": "agent_account_001",
  "time_range": {
    "start": "2024-01-14T00:00:00Z",
    "end": "2024-01-15T00:00:00Z",
    "interval": "hourly"
  },
  "metrics": {
    "performance": {
      "avg_response_time_ms": 845,
      "p95_response_time_ms": 1200,
      "p99_response_time_ms": 1500,
      "success_rate": 0.981,
      "error_rate": 0.019,
      "queries_per_second": 2.5
    },
    "resource_utilization": {
      "avg_cpu_percent": 42.3,
      "avg_memory_mb": 512,
      "network_io_mbps": 10.2
    },
    "business_metrics": {
      "queries_handled": 21600,
      "unique_customers": 12500,
      "customer_satisfaction": 4.7
    }
  },
  "trends": {
    "response_time_trend": "improving",
    "success_rate_trend": "stable",
    "load_trend": "increasing"
  }
}
3. Session Management API
POST /sessions
Create a new chat session.

Request:

json
{
  "customer_id": "cust_123456",
  "channel": "mobile_app",
  "initial_context": {
    "preferred_language": "en",
    "timezone": "America/New_York",
    "device_type": "ios"
  },
  "session_ttl_minutes": 60
}
Response:

json
{
  "session_id": "session_abc123",
  "customer_id": "cust_123456",
  "created_at": "2024-01-15T10:30:00Z",
  "expires_at": "2024-01-15T11:30:00Z",
  "session_token": "sess_xyz789",
  "agent_configuration": {
    "default_agents": ["query_handler", "account_agent"],
    "retrieval_settings": {
      "max_documents": 5,
      "min_relevance": 0.7
    }
  }
}
GET /sessions/{session_id}/history
Get the conversation history for a session.

Query Parameters:

limit (optional): Number of messages to retrieve (default: 50, max: 1000)

before (optional): Get messages before this timestamp (ISO 8601)

Response:

json
{
  "session_id": "session_abc123",
  "customer_id": "cust_123456",
  "messages": [
    {
      "message_id": "msg_001",
      "role": "customer",
      "content": "What's my account balance?",
      "timestamp": "2024-01-15T10:30:00Z",
      "metadata": {
        "channel": "web",
        "device": "desktop"
      }
    },
    {
      "message_id": "msg_002",
      "role": "assistant",
      "content": "Your current balance is $12,345.67.",
      "timestamp": "2024-01-15T10:30:01Z",
      "metadata": {
        "agent_id": "agent_account_001",
        "confidence": 0.98,
        "sources": ["account_db"],
        "processing_time_ms": 850
      }
    }
  ],
  "summary": {
    "total_messages": 15,
    "session_duration_minutes": 45,
    "agents_involved": ["account_agent", "transaction_agent"],
    "topics_discussed": ["balance", "transactions", "fees"]
  }
}
4. RAG Management API
POST /rag/documents/upload
Upload a document to the knowledge base.

Request (multipart/form-data):

file: The document file (PDF, DOCX, TXT, HTML)

metadata: JSON string with document metadata

processing_strategy: immediate or scheduled

Metadata Example:

json
{
  "title": "VectraBank Savings Account Terms",
  "document_type": "policy",
  "category": "accounts",
  "effective_date": "2024-01-01",
  "expiry_date": "2024-12-31",
  "access_level": "public",
  "regulatory_references": ["REG_123", "REG_456"],
  "tags": ["savings", "interest", "fees", "terms"]
}
Response:

json
{
  "document_id": "doc_789012",
  "filename": "savings_account_terms.pdf",
  "status": "processing",
  "processing_job_id": "job_abc123",
  "estimated_completion_time": "2024-01-15T10:35:00Z",
  "chunks_generated": 0,
  "embeddings_generated": 0
}
GET /rag/documents/{document_id}/status
Check the processing status of a document.

Response:

json
{
  "document_id": "doc_789012",
  "filename": "savings_account_terms.pdf",
  "status": "completed",
  "processed_at": "2024-01-15T10:32:15Z",
  "processing_details": {
    "chunks_generated": 42,
    "embeddings_generated": 42,
    "processing_time_seconds": 135,
    "chunking_strategy": "semantic",
    "embedding_model": "text-embedding-ada-002"
  },
  "quality_metrics": {
    "avg_chunk_size_tokens": 256,
    "chunk_coherence_score": 0.89,
    "embedding_quality": 0.92
  }
}
POST /rag/search
Perform a semantic search on the knowledge base.

Request:

json
{
  "query": "What are the interest rates for savings accounts?",
  "filters": {
    "document_type": ["policy", "faq"],
    "category": ["accounts", "savings"],
    "effective_date": {
      "gte": "2024-01-01"
    }
  },
  "search_options": {
    "max_results": 10,
    "min_relevance_score": 0.7,
    "include_metadata": true,
    "include_content": true,
    "rerank": true
  }
}
Response:

json
{
  "query": "What are the interest rates for savings accounts?",
  "total_results": 8,
  "results": [
    {
      "document_id": "doc_789012",
      "chunk_id": "chunk_001",
      "relevance_score": 0.92,
      "content": "The current interest rate for VectraBank Standard Savings Account is 2.5% APY...",
      "metadata": {
        "title": "VectraBank Savings Account Terms",
        "document_type": "policy",
        "category": "accounts",
        "page": 3,
        "section": "Interest Rates",
        "effective_date": "2024-01-01"
      },
      "highlights": [
        {
          "text": "interest rate",
          "score": 0.95,
          "offset": 15
        },
        {
          "text": "2.5% APY",
          "score": 0.93,
          "offset": 65
        }
      ]
    }
  ],
  "search_metadata": {
    "processing_time_ms": 245,
    "index_name": "banking_knowledge_v1",
    "vector_search_weight": 0.7,
    "keyword_search_weight": 0.3
  }
}
5. Monitoring API
GET /health
Get system health status.

Response:

json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00Z",
  "components": {
    "api_gateway": {
      "status": "healthy",
      "response_time_ms": 12
    },
    "coordinator_agent": {
      "status": "healthy",
      "queue_length": 5
    },
    "rag_service": {
      "status": "healthy",
      "index_health": "good"
    },
    "database": {
      "status": "healthy",
      "latency_ms": 45
    },
    "cache": {
      "status": "healthy",
      "hit_rate": 0.89
    }
  },
  "metrics": {
    "active_sessions": 1250,
    "requests_per_minute": 850,
    "error_rate": 0.012,
    "average_response_time_ms": 245
  }
}
GET /metrics
Get detailed system metrics.

Query Parameters:

metric (required): Metric name to retrieve

time_range (optional): Time range for metrics (1h, 24h, 7d, 30d)

granularity (optional): Data granularity (1m, 5m, 1h, 1d)

Response:

json
{
  "metric": "agent_response_time",
  "time_range": {
    "start": "2024-01-15T09:30:00Z",
    "end": "2024-01-15T10:30:00Z"
  },
  "granularity": "5m",
  "data": [
    {
      "timestamp": "2024-01-15T09:30:00Z",
      "value": 845,
      "agent_id": "agent_account_001"
    },
    {
      "timestamp": "2024-01-15T09:35:00Z",
      "value": 832,
      "agent_id": "agent_account_001"
    }
  ],
  "summary": {
    "min": 810,
    "max": 890,
    "avg": 845,
    "p95": 875,
    "p99": 890
  }
}
WebSocket API
Connection
text
wss://api.vectrabank.com/v1/ws/chat
Authentication
Include the access token in the query string:

text
wss://api.vectrabank.com/v1/ws/chat?token={access_token}
Messages
Client to Server
json
{
  "type": "query",
  "message_id": "msg_client_001",
  "session_id": "session_abc123",
  "query_text": "What's my balance?",
  "timestamp": "2024-01-15T10:30:00Z"
}
Server to Client
json
{
  "type": "response",
  "message_id": "msg_server_001",
  "response_text": "Your balance is $12,345.67.",
  "timestamp": "2024-01-15T10:30:01Z",
  "agent_id": "agent_account_001",
  "confidence": 0.98,
  "complete": true
}
Stream Updates
For long-running queries, the server sends incremental updates:

json
{
  "type": "update",
  "message_id": "msg_server_001",
  "update_type": "agent_assignment",
  "data": {
    "assigned_agent": "account_agent",
    "status": "processing"
  },
  "timestamp": "2024-01-15T10:30:00.500Z"
}
SDK Examples
Python SDK
python
from vectrabank import VectraBankClient

client = VectraBankClient(
    api_key="your_api_key",
    environment="production"
)

# Send a query
response = client.chat.send(
    session_id="session_123",
    query_text="What's my account balance?",
    customer_id="cust_123456"
)

print(f"Response: {response.response_text}")
print(f"Confidence: {response.metadata.confidence_score}")
JavaScript/TypeScript SDK
typescript
import { VectraBank } from '@vectrabank/sdk';

const client = new VectraBank({
  apiKey: 'your_api_key',
  environment: 'production'
});

// Send a query
const response = await client.chat.complete({
  sessionId: 'session_123',
  queryText: 'What\'s my account balance?',
  customerId: 'cust_123456'
});

console.log(`Response: ${response.responseText}`);
console.log(`Confidence: ${response.metadata.confidenceScore}`);
Testing
Postman Collection
Import our Postman collection:

text
https://api.vectrabank.com/docs/postman/collection.json
Mock Server
For development and testing, use our mock server:

text
https://sandbox.api.vectrabank.com/v1
Support
Documentation: https://docs.vectrabank.com

API Status: https://status.vectrabank.com

Support Email: api-support@vectrabank.com

Slack Community: https://vectrabank.slack.com

API Version: v1.0
Last Updated: [Current Date]