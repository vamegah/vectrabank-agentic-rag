# Azure AD authentication
# src/security/authentication/azure_ad_auth.py
"""
Azure Active Directory authentication implementation.
Integrates with Microsoft Identity Platform for enterprise-grade authentication.
"""
import jwt
import requests
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
from cachetools import TTLCache
import msal
from ..config import get_security_config, SecurityConfig


class AzureADAuthentication:
    """Azure AD authentication manager"""

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or get_security_config()
        self.token_cache = TTLCache(maxsize=1000, ttl=300)
        self.public_keys_cache = TTLCache(maxsize=1, ttl=3600)

        # Initialize MSAL application
        self.msal_app = msal.ConfidentialClientApplication(
            client_id=self.config.azure_ad_client_id,
            client_credential=self.config.azure_ad_client_secret.get_secret_value(),
            authority=f"{self.config.azure_ad_instance}/{self.config.azure_ad_tenant_id}",
        )

    async def authenticate_with_token(self, token: str) -> Dict[str, Any]:
        """
        Authenticate using Azure AD token

        Args:
            token: JWT token from Azure AD

        Returns:
            Dict containing user information and claims

        Raises:
            AuthenticationError: If token is invalid or expired
        """
        try:
            # Validate token signature and get claims
            claims = await self._validate_azure_ad_token(token)

            # Extract user information
            user_info = {
                "user_id": claims.get("oid", claims.get("sub")),
                "username": claims.get("preferred_username", ""),
                "email": claims.get("email", ""),
                "roles": claims.get("roles", []),
                "tenant_id": claims.get("tid"),
                "name": claims.get("name", ""),
                "authenticated_at": datetime.now(datetime.timezone.utc).isoformat(),
            }

            # Cache the authentication result
            cache_key = f"auth_{user_info['user_id']}"
            self.token_cache[cache_key] = user_info

            return user_info

        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Token has expired")
        except jwt.InvalidTokenError as e:
            raise AuthenticationError(f"Invalid token: {str(e)}")

    async def _validate_azure_ad_token(self, token: str) -> Dict[str, Any]:
        """
        Validate Azure AD token signature and claims

        Args:
            token: JWT token to validate

        Returns:
            Decoded claims if valid
        """
        # Get signing keys from Microsoft
        jwks_uri = (
            f"{self.config.azure_ad_instance}/{self.config.azure_ad_tenant_id}/discovery/v2.0/keys"
        )

        if jwks_uri not in self.public_keys_cache:
            response = requests.get(jwks_uri)
            jwks = response.json()
            self.public_keys_cache[jwks_uri] = jwks

        jwks = self.public_keys_cache[jwks_uri]

        # Decode token header to get kid
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")

        # Find the matching key
        key = None
        for jwk in jwks.get("keys", []):
            if jwk.get("kid") == kid:
                key = jwt.algorithms.RSAAlgorithm.from_jwk(jwk)
                break

        if not key:
            raise AuthenticationError("No matching key found for token")

        # Verify token
        decoded_token = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            audience=self.config.azure_ad_client_id,
            issuer=f"{self.config.azure_ad_instance}/{self.config.azure_ad_tenant_id}/v2.0",
        )

        return decoded_token

    async def get_access_token_for_resource(self, resource: str, scopes: list = None) -> str:
        """
        Get access token for a specific Azure resource

        Args:
            resource: Azure resource URL
            scopes: List of scopes

        Returns:
            Access token
        """
        scopes = scopes or [f"{resource}/.default"]

        # Try to get token from cache first
        cache_key = f"resource_{resource}"
        if cache_key in self.token_cache:
            return self.token_cache[cache_key]

        # Acquire token
        result = self.msal_app.acquire_token_for_client(scopes=scopes)

        if "access_token" in result:
            access_token = result["access_token"]
            self.token_cache[cache_key] = access_token
            return access_token

        raise AuthenticationError(f"Failed to acquire token: {result.get('error_description')}")

    def create_service_principal_token(self) -> Dict[str, Any]:
        """
        Create token for service principal authentication
        """
        result = self.msal_app.acquire_token_for_client(
            scopes=["https://graph.microsoft.com/.default"]
        )

        if "access_token" not in result:
            raise AuthenticationError("Failed to acquire service principal token")

        return {
            "token_type": result.get("token_type"),
            "access_token": result.get("access_token"),
            "expires_in": result.get("expires_in"),
        }


class AuthenticationError(Exception):
    """Custom authentication error"""

    pass
