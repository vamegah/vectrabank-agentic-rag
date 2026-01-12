# Authentication middleware
from typing import Optional, Dict, Any
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp
import jwt

from src.api.v1.dependencies.auth import AuthService


class AuthenticationMiddleware(BaseHTTPMiddleware):
    """Middleware for JWT token validation and user extraction"""

    def __init__(self, app: ASGIApp, exempt_paths: list = None):
        super().__init__(app)
        self.exempt_paths = exempt_paths or [
            "/health",
            "/docs",
            "/redoc",
            "/openapi.json",
            "/v1/auth/token",
            "/v1/auth/login",
        ]
        self.auth_service = AuthService()

    async def dispatch(self, request: Request, call_next):
        # Skip authentication for exempt paths
        if any(request.url.path.startswith(path) for path in self.exempt_paths):
            return await call_next(request)

        try:
            # Extract token from header
            auth_header = request.headers.get("Authorization")

            if not auth_header:
                # Check for API key in header
                api_key = request.headers.get("X-API-Key")
                if api_key:
                    user = await self.auth_service._authenticate_api_key(api_key)
                    request.state.user = user
                    return await call_next(request)

                raise HTTPException(status_code=401, detail="Authentication required")

            # Validate token and extract user
            scheme, token = auth_header.split()
            if scheme.lower() != "bearer":
                raise HTTPException(status_code=401, detail="Invalid authentication scheme")

            user = await self.auth_service._authenticate_azure_ad(token)
            request.state.user = user

            # Check authorization for the requested path
            if not self._is_authorized(user, request):
                raise HTTPException(status_code=403, detail="Insufficient permissions")

            return await call_next(request)

        except HTTPException:
            raise
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Authentication error: {str(e)}")

    def _is_authorized(self, user: Dict[str, Any], request: Request) -> bool:
        """Check if user is authorized for the requested path"""

        # Extract required role/scopes from route
        required_scopes = self._get_required_scopes(request)

        if not required_scopes:
            return True

        # Check user scopes
        user_scopes = user.get("scopes", [])
        user_roles = user.get("roles", [])

        # If user has admin role, allow all
        if "admin" in user_roles or "administrator" in user_roles:
            return True

        # Check if user has any required scope
        for scope in required_scopes:
            if scope in user_scopes:
                return True

        return False

    def _get_required_scopes(self, request: Request) -> list:
        """Extract required scopes from route metadata"""

        # This would typically come from route dependencies
        # For simplicity, we'll define path-based scopes here
        # In production, use route metadata or a configuration

        path_scopes = {
            "/v1/chat": ["chat.access"],
            "/v1/agents": ["agents.manage", "agents.view"],
            "/v1/monitoring": ["monitoring.view", "admin"],
            "/v1/admin": ["admin"],
        }

        for path_prefix, scopes in path_scopes.items():
            if request.url.path.startswith(path_prefix):
                return scopes

        return []


class PermissionMiddleware(BaseHTTPMiddleware):
    """Middleware for fine-grained permission checking"""

    def __init__(self, app: ASGIApp, permission_service):
        super().__init__(app)
        self.permission_service = permission_service

    async def dispatch(self, request: Request, call_next):
        # Skip for exempt paths
        if request.url.path in ["/health", "/docs", "/redoc"]:
            return await call_next(request)

        # Check if user exists (set by AuthenticationMiddleware)
        if not hasattr(request.state, "user"):
            raise HTTPException(status_code=401, detail="Authentication required")

        user = request.state.user

        # Check permissions
        action = self._map_method_to_action(request.method)
        resource = request.url.path

        is_allowed = await self.permission_service.check_permission(
            user["user_id"], action, resource
        )

        if not is_allowed:
            raise HTTPException(status_code=403, detail="Permission denied")

        return await call_next(request)

    def _map_method_to_action(self, method: str) -> str:
        """Map HTTP method to action"""
        mapping = {
            "GET": "read",
            "POST": "create",
            "PUT": "update",
            "DELETE": "delete",
            "PATCH": "update",
        }
        return mapping.get(method, "read")
