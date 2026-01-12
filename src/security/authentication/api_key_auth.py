# API key authentication
# src/security/authentication/api_key_auth.py
"""
API Key authentication for service-to-service communication.
Suitable for machine-to-machine authentication.
"""
import hashlib
import secrets
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from cachetools import TTLCache
import sqlite3
from pathlib import Path
import json

from openai import AuthenticationError

from security.authentication.azure_ad_auth import AzureADAuthentication
from ..config import get_security_config, SecurityConfig


class APIKeyAuthentication:
    """API Key authentication manager"""

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or get_security_config()
        self.api_key_cache = TTLCache(maxsize=1000, ttl=self.config.api_key_cache_ttl)
        self.init_database()

    def init_database(self):
        """Initialize API key database"""
        db_path = Path("data/security/api_keys.db")
        db_path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(str(db_path))
        self.cursor = self.conn.cursor()

        # Create API keys table
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_hash TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                owner TEXT NOT NULL,
                roles TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP,
                last_used_at TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                rate_limit_per_minute INTEGER DEFAULT 100,
                metadata TEXT
            )
        """
        )

        # Create usage logging table
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS api_key_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                key_hash TEXT NOT NULL,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                endpoint TEXT NOT NULL,
                status_code INTEGER,
                response_time_ms INTEGER,
                user_agent TEXT,
                ip_address TEXT
            )
        """
        )

        self.conn.commit()

    def generate_api_key(
        self, name: str, owner: str, roles: list, expires_in_days: int = 365, metadata: Dict = None
    ) -> Tuple[str, str]:
        """
        Generate a new API key

        Args:
            name: Key name/description
            owner: Owner identifier
            roles: List of roles
            expires_in_days: Key validity in days
            metadata: Additional metadata

        Returns:
            Tuple of (key_id, plaintext_key)
        """
        # Generate random key
        plaintext_key = secrets.token_urlsafe(32)

        # Create hash for storage
        key_hash = hashlib.sha256(plaintext_key.encode()).hexdigest()

        # Calculate expiration
        expires_at = datetime.now(timezone.utc) + timedelta(days=expires_in_days)

        # Store in database
        self.cursor.execute(
            """
            INSERT INTO api_keys 
            (key_hash, name, owner, roles, expires_at, metadata)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (
                key_hash,
                name,
                owner,
                json.dumps(roles),
                expires_at.isoformat(),
                json.dumps(metadata or {}),
            ),
        )

        self.conn.commit()

        # Return key ID and plaintext key
        key_id = self.cursor.lastrowid

        return str(key_id), plaintext_key

    async def authenticate_with_api_key(self, api_key: str) -> Dict[str, Any]:
        """
        Authenticate using API key

        Args:
            api_key: Plaintext API key

        Returns:
            Dict containing authentication result
        """
        # Check cache first
        cache_key = f"api_key_{api_key}"
        if cache_key in self.api_key_cache:
            return self.api_key_cache[cache_key]

        # Hash the provided key
        key_hash = hashlib.sha256(api_key.encode()).hexdigest()

        # Query database
        self.cursor.execute(
            """
            SELECT id, name, owner, roles, expires_at, is_active, 
                   rate_limit_per_minute, metadata
            FROM api_keys 
            WHERE key_hash = ? 
            AND (expires_at IS NULL OR expires_at > ?)
            AND is_active = 1
        """,
            (key_hash, datetime.now(timezone.utc).isoformat()),
        )

        result = self.cursor.fetchone()

        if not result:
            raise AuthenticationError("Invalid or expired API key")

        # Update last used timestamp
        self.cursor.execute(
            """
            UPDATE api_keys 
            SET last_used_at = ? 
            WHERE id = ?
        """,
            (datetime.now(timezone.utc).isoformat(), result[0]),
        )
        self.conn.commit()

        # Prepare authentication result
        auth_result = {
            "key_id": result[0],
            "name": result[1],
            "owner": result[2],
            "roles": json.loads(result[3]),
            "expires_at": result[4],
            "rate_limit": result[6],
            "metadata": json.loads(result[7]) if result[7] else {},
            "auth_method": "api_key",
        }

        # Cache the result
        self.api_key_cache[cache_key] = auth_result

        return auth_result

    def revoke_api_key(self, key_id: str) -> bool:
        """
        Revoke an API key

        Args:
            key_id: Key ID to revoke

        Returns:
            True if successful
        """
        self.cursor.execute(
            """
            UPDATE api_keys 
            SET is_active = 0 
            WHERE id = ?
        """,
            (key_id,),
        )

        self.conn.commit()
        return self.cursor.rowcount > 0

    def log_api_key_usage(
        self,
        key_hash: str,
        endpoint: str,
        status_code: int,
        response_time_ms: int,
        user_agent: str = None,
        ip_address: str = None,
    ):
        """
        Log API key usage for monitoring and rate limiting

        Args:
            key_hash: Hashed API key
            endpoint: API endpoint accessed
            status_code: HTTP status code
            response_time_ms: Response time in milliseconds
            user_agent: User agent string
            ip_address: Client IP address
        """
        self.cursor.execute(
            """
            INSERT INTO api_key_usage 
            (key_hash, endpoint, status_code, response_time_ms, user_agent, ip_address)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
            (key_hash, endpoint, status_code, response_time_ms, user_agent, ip_address),
        )

        self.conn.commit()

    def get_usage_stats(self, key_id: str, hours: int = 24) -> Dict[str, Any]:
        """
        Get API key usage statistics

        Args:
            key_id: Key ID
            hours: Time window in hours

        Returns:
            Usage statistics
        """
        # Get key hash
        self.cursor.execute("SELECT key_hash FROM api_keys WHERE id = ?", (key_id,))
        result = self.cursor.fetchone()

        if not result:
            return {}

        key_hash = result[0]

        # Calculate time window
        time_window = datetime.now(timezone.utc) - timedelta(hours=hours)

        # Get usage stats
        self.cursor.execute(
            """
            SELECT 
                COUNT(*) as total_requests,
                AVG(response_time_ms) as avg_response_time,
                SUM(CASE WHEN status_code >= 400 THEN 1 ELSE 0 END) as error_count,
                COUNT(DISTINCT endpoint) as unique_endpoints
            FROM api_key_usage 
            WHERE key_hash = ? 
            AND timestamp > ?
        """,
            (key_hash, time_window.isoformat()),
        )

        stats = self.cursor.fetchone()

        return {
            "total_requests": stats[0] or 0,
            "avg_response_time": stats[1] or 0,
            "error_count": stats[2] or 0,
            "unique_endpoints": stats[3] or 0,
        }


class AuthenticationManager:
    """Unified authentication manager supporting multiple methods"""

    def __init__(self):
        self.config = get_security_config()
        self.azure_ad_auth = AzureADAuthentication(self.config)
        self.api_key_auth = APIKeyAuthentication(self.config)

    async def authenticate(self, request_headers: Dict[str, str]) -> Dict[str, Any]:
        """
        Authenticate request using supported methods

        Args:
            request_headers: HTTP request headers

        Returns:
            Authentication result
        """
        # Try Azure AD Bearer token first
        auth_header = request_headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]  # Remove "Bearer " prefix
            return await self.azure_ad_auth.authenticate_with_token(token)

        # Try API key
        api_key = request_headers.get(self.config.api_key_header_name)
        if api_key:
            return await self.api_key_auth.authenticate_with_api_key(api_key)

        raise AuthenticationError("No valid authentication method found")
