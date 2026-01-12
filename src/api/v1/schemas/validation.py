# Validation schemas
import re
from typing import Any, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel, validator


class MessageValidator:
    """Validator for chat messages and queries"""

    @staticmethod
    def validate_message_length(message: str, max_length: int = 1000) -> str:
        if len(message) > max_length:
            raise ValueError(f"Message exceeds maximum length of {max_length} characters")
        return message

    @staticmethod
    def sanitize_message(message: str) -> str:
        """Remove potentially harmful content"""
        # Remove SQL injection attempts
        sql_patterns = [r"(\-\-)|(\bDROP\b)|(\bDELETE\b)|(\bINSERT\b)|(\bUPDATE\b)"]
        for pattern in sql_patterns:
            message = re.sub(pattern, "", message, flags=re.IGNORECASE)

        # Remove script tags
        message = re.sub(r"<script.*?>.*?</script>", "", message, flags=re.IGNORECASE)

        # Escape HTML entities
        html_entities = {"<": "&lt;", ">": "&gt;", "&": "&amp;", '"': "&quot;", "'": "&#39;"}
        for char, entity in html_entities.items():
            message = message.replace(char, entity)

        return message

    @staticmethod
    def validate_customer_id(customer_id: str) -> str:
        """Validate customer ID format"""
        if not customer_id:
            raise ValueError("Customer ID cannot be empty")

        # Basic format validation (adjust based on your ID format)
        if not re.match(r"^CUST\d{8}$", customer_id):
            raise ValueError("Invalid customer ID format")

        return customer_id


class AgentQueryValidator:
    """Validator for agent queries"""

    @staticmethod
    def validate_agent_type(agent_type: str) -> str:
        valid_types = [
            "coordinator",
            "customer_service",
            "account",
            "transaction",
            "fraud_detection",
            "compliance",
            "document_retrieval",
            "policy",
        ]

        if agent_type.lower() not in valid_types:
            raise ValueError(f"Invalid agent type. Must be one of: {valid_types}")

        return agent_type.lower()

    @staticmethod
    def validate_timeout(timeout: int) -> int:
        if not (5 <= timeout <= 300):
            raise ValueError("Timeout must be between 5 and 300 seconds")
        return timeout


class FinancialDataValidator:
    """Validator for financial data"""

    @staticmethod
    def validate_account_number(account_number: str) -> str:
        """Validate account number format"""
        if not account_number:
            raise ValueError("Account number cannot be empty")

        # Remove spaces and dashes
        account_number = re.sub(r"[-\s]", "", account_number)

        # Basic validation (adjust based on your bank's format)
        if not re.match(r"^\d{8,16}$", account_number):
            raise ValueError("Invalid account number format")

        return account_number

    @staticmethod
    def validate_amount(amount: float) -> float:
        if amount <= 0:
            raise ValueError("Amount must be positive")
        if amount > 1000000:  # Adjust based on your limits
            raise ValueError("Amount exceeds maximum limit")
        return round(amount, 2)

    @staticmethod
    def validate_currency(currency: str) -> str:
        valid_currencies = ["USD", "EUR", "GBP", "JPY", "CAD"]
        if currency.upper() not in valid_currencies:
            raise ValueError(f"Invalid currency. Must be one of: {valid_currencies}")
        return currency.upper()


class RequestContextValidator:
    """Validator for request context"""

    @staticmethod
    def validate_context(context: dict) -> dict:
        """Validate and sanitize request context"""
        if not isinstance(context, dict):
            raise ValueError("Context must be a dictionary")

        # Remove any PII from context if present
        pii_fields = ["ssn", "password", "credit_card", "pin"]
        for field in pii_fields:
            context.pop(field, None)

        # Limit context size
        if len(str(context)) > 10000:
            raise ValueError("Context too large")

        return context


# Pydantic validators for use in models
class BankingValidators:
    """Collection of banking-specific validators"""

    @classmethod
    @validator("customer_id")
    def validate_customer_id(cls, v):
        return MessageValidator.validate_customer_id(v)

    @classmethod
    @validator("amount")
    def validate_amount(cls, v):
        return FinancialDataValidator.validate_amount(v)

    @classmethod
    @validator("account_number")
    def validate_account_number(cls, v):
        return FinancialDataValidator.validate_account_number(v)

    @classmethod
    @validator("context")
    def validate_context(cls, v):
        return RequestContextValidator.validate_context(v)
