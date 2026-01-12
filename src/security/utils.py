# src/security/utils.py
"""
Security utility functions.
"""
import hashlib
import secrets
import string
import re
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta, timezone
import jwt


def generate_secure_password(length: int = 16) -> str:
    """
    Generate a secure random password

    Args:
        length: Password length

    Returns:
        Secure password
    """
    # Define character sets
    lowercase = string.ascii_lowercase
    uppercase = string.ascii_uppercase
    digits = string.digits
    symbols = "!@#$%^&*()_+-=[]{}|;:,.<>?"

    # Ensure at least one of each type
    password = [
        secrets.choice(lowercase),
        secrets.choice(uppercase),
        secrets.choice(digits),
        secrets.choice(symbols),
    ]

    # Fill remaining length with random choices from all sets
    all_chars = lowercase + uppercase + digits + symbols
    password.extend(secrets.choice(all_chars) for _ in range(length - 4))

    # Shuffle the password
    secrets.SystemRandom().shuffle(password)

    return "".join(password)


def calculate_password_strength(password: str) -> Dict[str, Any]:
    """
    Calculate password strength

    Args:
        password: Password to check

    Returns:
        Password strength analysis
    """
    score = 0
    feedback = []

    # Length check
    if len(password) >= 12:
        score += 2
    elif len(password) >= 8:
        score += 1
    else:
        feedback.append("Password should be at least 8 characters long")

    # Character variety checks
    if re.search(r"[a-z]", password):
        score += 1
    else:
        feedback.append("Add lowercase letters")

    if re.search(r"[A-Z]", password):
        score += 1
    else:
        feedback.append("Add uppercase letters")

    if re.search(r"[0-9]", password):
        score += 1
    else:
        feedback.append("Add numbers")

    if re.search(r"[!@#$%^&*()_+\-=\[\]{}|;:,.<>?]", password):
        score += 1
    else:
        feedback.append("Add special characters")

    # Common patterns to avoid
    weak_patterns = [
        r"123456",
        r"password",
        r"qwerty",
        r"admin",
        r"welcome",
        r"123456789",
        r"12345678",
        r"12345",
        r"1234",
    ]

    for pattern in weak_patterns:
        if pattern.lower() in password.lower():
            score -= 2
            feedback.append(f"Avoid common pattern: {pattern}")
            break

    # Sequential characters check
    if re.search(r"(.)\1{2,}", password):
        score -= 1
        feedback.append("Avoid repeating characters")

    # Determine strength level
    if score >= 5:
        strength = "strong"
    elif score >= 3:
        strength = "medium"
    else:
        strength = "weak"

    return {"score": score, "strength": strength, "feedback": feedback, "length": len(password)}


def hash_password(password: str, salt: Optional[str] = None) -> tuple:
    """
    Hash password using PBKDF2

    Args:
        password: Plaintext password
        salt: Optional salt

    Returns:
        Tuple of (hash, salt)
    """
    if salt is None:
        salt = secrets.token_hex(16)

    # Use PBKDF2 with SHA-256
    key = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100000  # Number of iterations
    )

    return key.hex(), salt


def verify_password(password: str, stored_hash: str, salt: str) -> bool:
    """
    Verify password against stored hash

    Args:
        password: Password to verify
        stored_hash: Stored hash
        salt: Salt used for hash

    Returns:
        True if password matches
    """
    new_hash, _ = hash_password(password, salt)
    return secrets.compare_digest(new_hash, stored_hash)


def generate_jwt_token(
    payload: Dict[str, Any], secret_key: str, expires_minutes: int = 30, algorithm: str = "HS256"
) -> str:
    """
    Generate JWT token

    Args:
        payload: Token payload
        secret_key: Secret key for signing
        expires_minutes: Token expiry in minutes
        algorithm: Signing algorithm

    Returns:
        JWT token
    """
    # Add expiration
    expire = datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)
    payload.update({"exp": expire})

    # Generate token
    token = jwt.encode(payload, secret_key, algorithm=algorithm)

    return token


def verify_jwt_token(
    token: str, secret_key: str, algorithms: List[str] = ["HS256"]
) -> Dict[str, Any]:
    """
    Verify JWT token

    Args:
        token: JWT token
        secret_key: Secret key for verification
        algorithms: Allowed algorithms

    Returns:
        Decoded payload
    """
    try:
        payload = jwt.decode(token, secret_key, algorithms=algorithms, options={"verify_exp": True})
        return payload
    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except jwt.InvalidTokenError as e:
        raise ValueError(f"Invalid token: {e}")


def sanitize_input(input_string: str) -> str:
    """
    Sanitize user input to prevent injection attacks

    Args:
        input_string: Input string

    Returns:
        Sanitized string
    """
    # Remove potentially dangerous characters
    sanitized = re.sub(r'[<>"\']', "", input_string)

    # Limit length
    max_length = 1000
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]

    return sanitized.strip()


def validate_email(email: str) -> bool:
    """
    Validate email address format

    Args:
        email: Email address

    Returns:
        True if valid
    """
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, email))


def validate_phone(phone: str) -> bool:
    """
    Validate phone number format

    Args:
        phone: Phone number

    Returns:
        True if valid
    """
    # Remove all non-digit characters
    digits = re.sub(r"\D", "", phone)

    # Check length (US numbers are 10 digits)
    return len(digits) == 10


def generate_csrf_token() -> str:
    """
    Generate CSRF token

    Returns:
        CSRF token
    """
    return secrets.token_urlsafe(32)


def verify_csrf_token(token: str, stored_token: str) -> bool:
    """
    Verify CSRF token

    Args:
        token: Token to verify
        stored_token: Stored token

    Returns:
        True if tokens match
    """
    return secrets.compare_digest(token, stored_token)


class RateLimiter:
    """Simple rate limiter"""

    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self.requests = {}  # ip -> list of timestamps

    def is_allowed(self, ip: str) -> bool:
        """
        Check if request is allowed

        Args:
            ip: IP address

        Returns:
            True if allowed
        """
        now = datetime.now(timezone.utc)
        minute_ago = now - timedelta(minutes=1)

        # Clean old requests
        if ip in self.requests:
            self.requests[ip] = [
                timestamp for timestamp in self.requests[ip] if timestamp > minute_ago
            ]

        # Check rate limit
        if ip not in self.requests:
            self.requests[ip] = []

        if len(self.requests[ip]) >= self.requests_per_minute:
            return False

        # Add current request
        self.requests[ip].append(now)

        return True

    def get_remaining(self, ip: str) -> int:
        """
        Get remaining requests

        Args:
            ip: IP address

        Returns:
            Number of remaining requests
        """
        now = datetime.utcnow()
        minute_ago = now - timedelta(minutes=1)

        if ip not in self.requests:
            return self.requests_per_minute

        # Count requests in last minute
        recent_requests = [timestamp for timestamp in self.requests[ip] if timestamp > minute_ago]

        return max(0, self.requests_per_minute - len(recent_requests))
