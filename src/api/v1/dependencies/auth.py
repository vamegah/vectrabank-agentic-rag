# Auth dependency
from typing import Optional, Dict, Any
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import os

from src.security.authentication.azure_ad_auth import AzureADAuthentication
from src.api.v1.schemas.responses import ErrorResponse
from src.core.infrastructure.cache.redis_client import RedisCacheClient

# Security scheme
security_scheme = HTTPBearer(auto_error=False)


class AuthService:
    """Authentication and authorization service"""

    def __init__(self):
        self.redis_cache = RedisCacheClient()
        self.azure_ad_auth = AzureADAuthentication()
        self.api_keys = self._load_api_keys()

    def _load_api_keys(self) -> Dict[str, Dict[str, Any]]:
        """Load API keys from environment/config"""
        api_keys = {}
        # In production, load from Azure Key Vault or secure storage
        env_keys = os.getenv("API_KEYS", "")
        for key_entry in env_keys.split(";"):
            if key_entry:
                parts = key_entry.split(":")
                if len(parts) == 3:
                    api_keys[parts[0]] = {
                        "client_id": parts[0],
                        "client_name": parts[1],
                        "scopes": parts[2].split(","),
                    }
        return api_keys

    async def authenticate_user(
        self, credentials: Optional[HTTPAuthorizationCredentials] = None
    ) -> Dict[str, Any]:
        """Authenticate user using multiple methods"""

        # 1. Try Azure AD Bearer token
        if credentials and credentials.scheme.lower() == "bearer":
            return await self._authenticate_azure_ad(credentials.credentials)

        # 2. Try API Key
        if credentials and credentials.scheme.lower() == "apikey":
            return await self._authenticate_api_key(credentials.credentials)

        # 3. Check for API key in query parameters (for development)
        # Note: In production, always use Authorization header

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication credentials"
        )

    async def _authenticate_azure_ad(self, token: str) -> Dict[str, Any]:
        """Authenticate using Azure AD token"""
        try:
            # Validate token with Azure AD
            decoded_token = await self.azure_ad_auth.validate_token(token)

            # Check token expiration
            exp = decoded_token.get("exp")
            if exp and datetime.fromtimestamp(exp, timezone.utc) < datetime.now(timezone.utc()):
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired"
                )

            # Extract user information
            user_info = {
                "user_id": decoded_token.get("oid", decoded_token.get("sub")),
                "email": decoded_token.get("email", decoded_token.get("preferred_username")),
                "name": decoded_token.get("name"),
                "roles": decoded_token.get("roles", []),
                "scopes": decoded_token.get("scp", "").split(" "),
                "auth_method": "azure_ad",
            }

            # Cache user info
            cache_key = f"user:{user_info['user_id']}"
            await self.redis_cache.set(cache_key, user_info, expire=300)  # 5 minutes

            return user_info

        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Authentication failed: {str(e)}"
            )

    async def _authenticate_api_key(self, api_key: str) -> Dict[str, Any]:
        """Authenticate using API key"""
        if api_key not in self.api_keys:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")

        api_key_info = self.api_keys[api_key]

        return {
            "user_id": api_key_info["client_id"],
            "client_name": api_key_info["client_name"],
            "roles": ["api_client"],
            "scopes": api_key_info["scopes"],
            "auth_method": "api_key",
        }

    def authorize(self, user: Dict[str, Any], required_scopes: list = None) -> bool:
        """Authorize user based on roles and scopes"""
        if not required_scopes:
            return True

        user_scopes = user.get("scopes", [])
        user_roles = user.get("roles", [])

        # Check if user has any of the required scopes
        if required_scopes and not any(scope in user_scopes for scope in required_scopes):
            return False

        return True


# Dependency injection functions
async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> Dict[str, Any]:
    """FastAPI dependency to get current user"""
    auth_service = AuthService()
    user = await auth_service.authenticate_user(credentials)
    return user


async def verify_api_key(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
) -> Dict[str, Any]:
    """FastAPI dependency to verify API key"""
    auth_service = AuthService()

    if not credentials or credentials.scheme.lower() != "apikey":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key required")

    user = await auth_service._authenticate_api_key(credentials.credentials)
    return user


async def require_roles(required_roles: list):
    """Role-based access control dependency"""

    async def role_checker(user: Dict[str, Any] = Depends(get_current_user)):
        user_roles = user.get("roles", [])

        if not any(role in user_roles for role in required_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions"
            )

        return user

    return role_checker


async def require_scopes(required_scopes: list):
    """Scope-based access control dependency"""

    async def scope_checker(user: Dict[str, Any] = Depends(get_current_user)):
        auth_service = AuthService()

        if not auth_service.authorize(user, required_scopes):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient scopes")

        return user

    return scope_checker


# Rate limiting decorator (simplified version)
def rate_limit(requests_per_minute: int = 60):
    """Rate limiting decorator"""

    async def rate_limiter(user: Dict[str, Any] = Depends(get_current_user)):
        user_id = user.get("user_id")
        cache_key = f"rate_limit:{user_id}"

        auth_service = AuthService()
        redis = auth_service.redis_cache

        # Get current count
        current_count = await redis.get(cache_key)
        if current_count is None:
            current_count = 0
            await redis.set(cache_key, 1, expire=60)
        else:
            current_count = int(current_count)
            if current_count >= requests_per_minute:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="Rate limit exceeded"
                )
            await redis.incr(cache_key)

        return user

    return rate_limiter
