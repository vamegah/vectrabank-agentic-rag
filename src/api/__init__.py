from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
from fastapi.openapi.utils import get_openapi
import os

from src.api.v1.endpoints import chat_router, agents_router, monitoring_router
from src.api.v1.middleware.logging import LoggingMiddleware
from src.api.v1.middleware.authentication import AuthenticationMiddleware
from src.api.v1.middleware.rate_limiting import RateLimitingMiddleware
from src.core.infrastructure.cache.redis_client import RedisCache


def create_application() -> FastAPI:
    """Create and configure FastAPI application"""

    # Determine environment
    environment = os.getenv("ENVIRONMENT", "development")
    debug = environment == "development"

    # Create FastAPI app
    app = FastAPI(
        title="VectraBank Agentic RAG API",
        description="Enterprise-grade multi-agent RAG system for banking applications",
        version="1.0.0",
        docs_url=None if debug else None,  # Disable docs in production
        redoc_url=None if debug else None,
        debug=debug,
    )

    # Configure CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Add custom middleware
    if not debug:
        # Production middleware
        redis_cache = RedisCache()

        # Rate limiting middleware
        app.add_middleware(
            RateLimitingMiddleware,
            redis_cache=redis_cache,
            default_limit=100,
            default_window=60,
            limits_by_path={
                "/v1/chat": {"limit": 60, "window": 60},
                "/v1/agents": {"limit": 30, "window": 60},
                "/v1/monitoring": {"limit": 10, "window": 60},
            },
        )

        # Authentication middleware
        app.add_middleware(AuthenticationMiddleware)

    # Logging middleware (always enabled)
    app.add_middleware(LoggingMiddleware)

    # Include routers
    app.include_router(chat_router)
    app.include_router(agents_router)
    app.include_router(monitoring_router)

    # Custom OpenAPI schema
    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema

        openapi_schema = get_openapi(
            title="VectraBank Agentic RAG API",
            version="1.0.0",
            description="""
            # VectraBank Agentic RAG API
            
            ## Overview
            Enterprise-grade multi-agent RAG system for banking applications.
            
            ## Authentication
            - Azure AD Bearer tokens
            - API Key authentication
            
            ## Rate Limiting
            - Chat endpoints: 60 requests per minute
            - Agent endpoints: 30 requests per minute
            - Monitoring endpoints: 10 requests per minute
            
            ## Error Codes
            - 400: Bad Request
            - 401: Unauthorized
            - 403: Forbidden
            - 404: Not Found
            - 429: Too Many Requests
            - 500: Internal Server Error
            """,
            routes=app.routes,
        )

        # Add security schemes
        openapi_schema["components"]["securitySchemes"] = {
            "AzureAD": {
                "type": "oauth2",
                "flows": {
                    "authorizationCode": {
                        "authorizationUrl": "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
                        "tokenUrl": "https://login.microsoftonline.com/common/oauth2/v2.0/token",
                        "scopes": {
                            "api://vectrabank-api/chat.access": "Access chat features",
                            "api://vectrabank-api/agents.manage": "Manage agents",
                            "api://vectrabank-api/monitoring.view": "View monitoring data",
                        },
                    }
                },
            },
            "APIKey": {"type": "apiKey", "in": "header", "name": "X-API-Key"},
        }

        # Add global security
        openapi_schema["security"] = [{"AzureAD": []}, {"APIKey": []}]

        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi

    # Custom docs endpoints (only in development)
    if debug:

        @app.get("/docs", include_in_schema=False)
        async def custom_swagger_ui_html():
            return get_swagger_ui_html(
                openapi_url=app.openapi_url,
                title="VectraBank API - Swagger UI",
                oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
                swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
                swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
                swagger_favicon_url="https://fastapi.tiangolo.com/img/favicon.png",
            )

        @app.get("/redoc", include_in_schema=False)
        async def redoc_html():
            return get_redoc_html(
                openapi_url=app.openapi_url,
                title="VectraBank API - ReDoc",
                redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@next/bundles/redoc.standalone.js",
                with_google_fonts=False,
            )

    # Root endpoint
    @app.get("/", include_in_schema=False)
    async def root():
        return {
            "message": "VectraBank Agentic RAG API",
            "version": "1.0.0",
            "environment": environment,
            "docs": "/docs" if debug else None,
            "health": "/v1/monitoring/health",
        }

    # Health check endpoint (for load balancers)
    @app.get("/health", include_in_schema=False)
    async def health():
        return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}

    return app


# Create application instance
app = create_application()

if __name__ == "__main__":
    import uvicorn

    # Get configuration
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    workers = int(os.getenv("WORKERS", "4"))

    # Run server
    uvicorn.run(
        "src.api:app",
        host=host,
        port=port,
        workers=workers,
        reload=os.getenv("ENVIRONMENT") == "development",
    )
