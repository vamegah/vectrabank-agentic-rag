# API Documentation Generator
"""Generate OpenAPI documentation for VectraBank API"""
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi


def generate_openapi_schema(app: FastAPI) -> dict:
    """Generate OpenAPI schema"""
    
    openapi_schema = get_openapi(
        title="VectraBank Agentic RAG API",
        version="1.0.0",
        description="""
# VectraBank Multi-Agent Banking API

Enterprise-grade multi-agent RAG system for banking applications.

## Features

- **Multi-Agent System**: Specialized agents for different banking domains
- **Semantic Kernel**: Microsoft Semantic Kernel integration
- **RAG Pipeline**: Complete retrieval-augmented generation
- **Azure Integration**: Azure OpenAI, AI Search, Cosmos DB, Redis
- **State Management**: Persistent conversation history
- **Performance**: <2s response time, 70%+ cache hit ratio

## Authentication

All endpoints require authentication via Bearer token:

```
Authorization: Bearer YOUR_TOKEN
```

## Rate Limiting

- 60 requests per minute per user
- 1000 requests per hour per user

## Response Format

All responses follow this structure:

```json
{
  "status": "success",
  "data": {},
  "message": "Operation completed",
  "request_id": "uuid"
}
```

## Error Codes

- 400: Bad Request
- 401: Unauthorized
- 403: Forbidden
- 404: Not Found
- 429: Too Many Requests
- 500: Internal Server Error
        """,
        routes=app.routes,
        tags=[
            {
                "name": "chat",
                "description": "Chat and conversation endpoints"
            },
            {
                "name": "agents",
                "description": "Agent management endpoints"
            },
            {
                "name": "health",
                "description": "Health and monitoring endpoints"
            }
        ]
    )
    
    # Add security scheme
    openapi_schema["components"]["securitySchemes"] = {
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT"
        }
    }
    
    # Add security to all endpoints
    for path in openapi_schema["paths"].values():
        for operation in path.values():
            operation["security"] = [{"BearerAuth": []}]
    
    return openapi_schema


def save_openapi_spec(app: FastAPI, filename: str = "openapi.json"):
    """Save OpenAPI spec to file"""
    import json
    
    schema = generate_openapi_schema(app)
    
    with open(filename, "w") as f:
        json.dump(schema, f, indent=2)
    
    print(f"OpenAPI spec saved to {filename}")


if __name__ == "__main__":
    from src.api.main import app
    save_openapi_spec(app)
