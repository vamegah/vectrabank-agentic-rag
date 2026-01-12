# src/security/middleware.py
"""
Security middleware for FastAPI integration.
Provides authentication and authorization middleware.
"""
from typing import Dict, Any, Optional, Callable
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import logging

from .security_manager import SecurityManager
from .config import get_security_config


security_manager = SecurityManager()
security_config = get_security_config()
logger = logging.getLogger(__name__)


class SecurityMiddleware:
    """Security middleware for FastAPI"""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Extract request information
        request = Request(scope, receive)

        try:
            # Check if endpoint requires authentication
            requires_auth = self._requires_authentication(request)

            if requires_auth:
                # Authenticate request
                auth_result = await self._authenticate_request(request)

                # Add authentication info to request state
                request.state.user_id = auth_result.get("user_id")
                request.state.user_roles = auth_result.get("roles", [])
                request.state.auth_method = auth_result.get("auth_method")

            # Process request
            await self.app(scope, receive, send)

        except HTTPException as e:
            # Re-raise HTTP exceptions
            raise e

        except Exception as e:
            logger.error(f"Security middleware error: {e}")
            raise HTTPException(status_code=500, detail="Internal server error")

    def _requires_authentication(self, request: Request) -> bool:
        """Check if endpoint requires authentication"""
        path = request.url.path

        # Public endpoints (no authentication required)
        public_endpoints = ["/docs", "/redoc", "/openapi.json", "/health", "/metrics"]

        # Check if path starts with any public endpoint
        return not any(path.startswith(endpoint) for endpoint in public_endpoints)

    async def _authenticate_request(self, request: Request) -> Dict[str, Any]:
        """Authenticate incoming request"""
        try:
            # Extract headers
            headers = dict(request.headers)

            # Authenticate
            auth_result = await security_manager.authenticate_request(headers)

            return auth_result

        except Exception as e:
            logger.warning(f"Authentication failed: {e}")
            raise HTTPException(
                status_code=401,
                detail="Authentication failed",
                headers={"WWW-Authenticate": "Bearer"},
            )


class SecurityDependencies:
    """Security dependencies for FastAPI route handlers"""

    @staticmethod
    async def get_current_user(request: Request) -> Dict[str, Any]:
        """Get current user from request"""
        user_id = getattr(request.state, "user_id", None)
        user_roles = getattr(request.state, "user_roles", [])
        auth_method = getattr(request.state, "auth_method", None)

        if not user_id:
            raise HTTPException(status_code=401, detail="Not authenticated")

        return {"user_id": user_id, "roles": user_roles, "auth_method": auth_method}

    @staticmethod
    async def require_permission(permission: str, resource: Optional[str] = None):
        """Dependency to require specific permission"""

        async def permission_checker(
            current_user: Dict = Depends(SecurityDependencies.get_current_user),
            request: Request = None,
        ):
            user_id = current_user["user_id"]

            # Determine resource from request if not provided
            if resource is None and request:
                resource_path = request.url.path
                # Convert path to resource format
                resource_parts = resource_path.strip("/").split("/")
                if len(resource_parts) >= 2:
                    resource_type = resource_parts[0]
                    resource_id = resource_parts[1] if len(resource_parts) > 1 else None
                    resource_to_check = (
                        f"{resource_type}/{resource_id}" if resource_id else resource_type
                    )
                else:
                    resource_to_check = resource_parts[0] if resource_parts else "root"
            else:
                resource_to_check = resource or "unknown"

            # Check authorization
            is_authorized = security_manager.authorize_request(
                user_id=user_id,
                action=permission,
                resource=resource_to_check,
                context={
                    "user_roles": current_user["roles"],
                    "request_path": request.url.path if request else None,
                    "request_method": request.method if request else None,
                },
            )

            if not is_authorized:
                raise HTTPException(
                    status_code=403,
                    detail=f"Permission denied: {permission} on {resource_to_check}",
                )

            return current_user

        return permission_checker

    @staticmethod
    async def require_role(role: str):
        """Dependency to require specific role"""

        async def role_checker(current_user: Dict = Depends(SecurityDependencies.get_current_user)):
            if role not in current_user["roles"]:
                raise HTTPException(status_code=403, detail=f"Role required: {role}")

            return current_user

        return role_checker

    @staticmethod
    async def protect_response_data(data: Any, protection_level: str = "standard"):
        """Dependency to protect response data"""

        async def data_protector(
            current_user: Dict = Depends(SecurityDependencies.get_current_user),
        ):
            protected_data = security_manager.protect_data(
                data=data,
                protection_level=protection_level,
                user_context={
                    "user_id": current_user["user_id"],
                    "role": current_user["roles"][0] if current_user["roles"] else "unknown",
                },
            )

            return protected_data

        return data_protector

    @staticmethod
    async def check_compliance(operation: str, data: Dict[str, Any]):
        """Dependency to check compliance"""

        async def compliance_checker(
            current_user: Dict = Depends(SecurityDependencies.get_current_user),
        ):
            compliance_result = security_manager.check_compliance(
                operation=operation,
                data=data,
                user_context={"user_id": current_user["user_id"], "roles": current_user["roles"]},
            )

            if not compliance_result.get("overall_compliant", True):
                raise HTTPException(
                    status_code=400, detail=f"Compliance check failed: {compliance_result}"
                )

            return compliance_result

        return compliance_checker


# FastAPI security scheme
security_scheme = HTTPBearer(
    bearerFormat="JWT",
    description="Enter JWT token or API key in X-API-Key header",
    auto_error=False,
)


async def get_security_context(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    request: Request = None,
) -> Dict[str, Any]:
    """
    Get security context for request

    This can be used as a dependency in FastAPI routes
    """
    if credentials:
        # JWT token authentication
        headers = {"Authorization": f"Bearer {credentials.credentials}"}
    elif request and request.headers.get("X-API-Key"):
        # API key authentication
        headers = {"X-API-Key": request.headers.get("X-API-Key")}
    else:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        # Authenticate request
        auth_result = await security_manager.authenticate_request(headers)

        # Add to request state for downstream use
        if request:
            request.state.user_id = auth_result.get("user_id")
            request.state.user_roles = auth_result.get("roles", [])
            request.state.auth_method = auth_result.get("auth_method")

        return auth_result

    except Exception as e:
        raise HTTPException(status_code=401, detail=str(e))
