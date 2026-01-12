# Data masking
# src/security/data_protection/data_masking.py
"""
Data masking and anonymization for PII protection.
Implements various masking techniques for different data types.
"""
import re
from typing import Any, Dict, List, Optional, Union, Callable
from enum import Enum
import logging
from .pii_detection import PIIType, PIIDetector, PIIEntity
from ..config import get_security_config


class MaskingStrategy(str, Enum):
    """Data masking strategies"""

    FULL = "full"  # Replace with fixed value
    PARTIAL = "partial"  # Show only first/last characters
    HASH = "hash"  # Hash the value
    ENCRYPT = "encrypt"  # Encrypt the value
    REDACT = "redact"  # Remove completely


class DataMasker:
    """
    Data masking and anonymization engine

    Provides:
    - PII masking for different data types
    - Configurable masking strategies
    - Reversible masking (for authorized users)
    - Format-preserving masking
    """

    def __init__(self):
        self.config = get_security_config()
        self.pii_detector = PIIDetector()
        self.logger = logging.getLogger(__name__)

        # Default masking strategies by PII type
        self.default_strategies = {
            PIIType.SSN: MaskingStrategy.PARTIAL,
            PIIType.CREDIT_CARD: MaskingStrategy.PARTIAL,
            PIIType.BANK_ACCOUNT: MaskingStrategy.PARTIAL,
            PIIType.EMAIL: MaskingStrategy.PARTIAL,
            PIIType.PHONE: MaskingStrategy.PARTIAL,
            PIIType.PASSPORT: MaskingStrategy.FULL,
            PIIType.DRIVER_LICENSE: MaskingStrategy.FULL,
            PIIType.DATE_OF_BIRTH: MaskingStrategy.FULL,
            PIIType.ADDRESS: MaskingStrategy.PARTIAL,
            PIIType.IP_ADDRESS: MaskingStrategy.FULL,
        }

        # Masking configuration
        self.masking_config = {
            MaskingStrategy.FULL: {"replacement": "[REDACTED]", "preserve_format": False},
            MaskingStrategy.PARTIAL: {
                "visible_chars": 4,
                "mask_char": "*",
                "preserve_format": True,
            },
            MaskingStrategy.HASH: {
                "algorithm": "sha256",
                "salt": "vectrabank_salt",
                "preserve_format": False,
            },
            MaskingStrategy.REDACT: {"replacement": "", "preserve_format": False},
        }

    def mask_text(
        self, text: str, strategies: Optional[Dict[PIIType, MaskingStrategy]] = None
    ) -> str:
        """
        Mask PII in text

        Args:
            text: Text to mask
            strategies: Custom masking strategies

        Returns:
            Masked text
        """
        if not self.config.pii_masking_enabled:
            return text

        strategies = strategies or self.default_strategies

        # Detect PII in text
        entities = self.pii_detector.detect(text)

        # Sort entities by start position (reverse for safe replacement)
        entities.sort(key=lambda e: e.start, reverse=True)

        masked_text = text

        for entity in entities:
            strategy = strategies.get(entity.type, MaskingStrategy.FULL)
            masked_value = self._apply_masking_strategy(entity.value, entity.type, strategy)

            # Replace in text
            masked_text = masked_text[: entity.start] + masked_value + masked_text[entity.end :]

        return masked_text

    def _apply_masking_strategy(
        self, value: str, pii_type: PIIType, strategy: MaskingStrategy
    ) -> str:
        """
        Apply masking strategy to value

        Args:
            value: Value to mask
            pii_type: Type of PII
            strategy: Masking strategy

        Returns:
            Masked value
        """
        config = self.masking_config.get(strategy, {})

        if strategy == MaskingStrategy.FULL:
            return config["replacement"]

        elif strategy == MaskingStrategy.PARTIAL:
            visible_chars = config["visible_chars"]
            mask_char = config["mask_char"]

            # For different PII types, determine which parts to show
            if pii_type in [PIIType.SSN, PIIType.CREDIT_CARD, PIIType.BANK_ACCOUNT]:
                # Show last 4 digits
                return self._mask_partial(value, visible_chars, mask_char, show_last=True)
            elif pii_type in [PIIType.EMAIL]:
                # Show first part of email
                if "@" in value:
                    local, domain = value.split("@", 1)
                    masked_local = self._mask_partial(local, 2, mask_char, show_last=False)
                    return f"{masked_local}@{domain}"
            elif pii_type in [PIIType.PHONE]:
                # Show last 4 digits
                return self._mask_partial(value, visible_chars, mask_char, show_last=True)

            # Default: show last characters
            return self._mask_partial(value, visible_chars, mask_char, show_last=True)

        elif strategy == MaskingStrategy.HASH:
            import hashlib

            salt = config["salt"].encode()
            value_bytes = value.encode()

            if config["algorithm"] == "sha256":
                hash_obj = hashlib.sha256(salt + value_bytes)
            elif config["algorithm"] == "sha512":
                hash_obj = hashlib.sha512(salt + value_bytes)
            else:
                hash_obj = hashlib.md5(salt + value_bytes)

            return hash_obj.hexdigest()[:16]  # Return first 16 chars

        elif strategy == MaskingStrategy.REDACT:
            return config["replacement"]

        # Fallback to full masking
        return "[REDACTED]"

    def _mask_partial(
        self, value: str, visible_chars: int, mask_char: str, show_last: bool = True
    ) -> str:
        """
        Partially mask a value

        Args:
            value: Value to mask
            visible_chars: Number of visible characters
            mask_char: Character to use for masking
            show_last: Whether to show last characters

        Returns:
            Partially masked value
        """
        # Clean the value (remove non-alphanumeric)
        clean_value = re.sub(r"[^\w]", "", value)

        if len(clean_value) <= visible_chars:
            return mask_char * len(value)

        if show_last:
            # Show last n characters
            visible_part = clean_value[-visible_chars:]
            masked_part = mask_char * (len(clean_value) - visible_chars)

            # Try to preserve original format
            if len(value) == len(clean_value):
                return masked_part + visible_part
            else:
                # Need to reconstruct with separators
                result = ""
                clean_index = 0
                for char in value:
                    if char.isalnum():
                        if clean_index < len(clean_value) - visible_chars:
                            result += mask_char
                        else:
                            result += clean_value[clean_index]
                        clean_index += 1
                    else:
                        result += char
                return result
        else:
            # Show first n characters
            visible_part = clean_value[:visible_chars]
            masked_part = mask_char * (len(clean_value) - visible_chars)

            if len(value) == len(clean_value):
                return visible_part + masked_part
            else:
                result = ""
                clean_index = 0
                for char in value:
                    if char.isalnum():
                        if clean_index < visible_chars:
                            result += clean_value[clean_index]
                        else:
                            result += mask_char
                        clean_index += 1
                    else:
                        result += char
                return result

    def mask_structure(
        self,
        data: Any,
        strategies: Optional[Dict[PIIType, MaskingStrategy]] = None,
        mask_all: bool = False,
    ) -> Any:
        """
        Mask PII in structured data

        Args:
            data: Structured data to mask
            strategies: Custom masking strategies
            mask_all: Whether to mask all string fields

        Returns:
            Masked structured data
        """
        if not self.config.pii_masking_enabled:
            return data

        strategies = strategies or self.default_strategies

        if isinstance(data, dict):
            masked_dict = {}
            for key, value in data.items():
                # Check if key indicates sensitive data
                key_lower = key.lower()
                is_sensitive_key = any(
                    keyword in key_lower
                    for keywords in self.pii_detector.context_keywords.values()
                    for keyword in keywords
                )

                if mask_all or is_sensitive_key:
                    if isinstance(value, str):
                        masked_dict[key] = self.mask_text(value, strategies)
                    elif isinstance(value, (dict, list)):
                        masked_dict[key] = self.mask_structure(value, strategies, mask_all)
                    else:
                        masked_dict[key] = value
                else:
                    masked_dict[key] = self.mask_structure(value, strategies, mask_all)

            return masked_dict

        elif isinstance(data, list):
            return [self.mask_structure(item, strategies, mask_all) for item in data]

        elif isinstance(data, str) and mask_all:
            return self.mask_text(data, strategies)

        else:
            return data

    def create_reversible_mask(
        self, value: str, pii_type: PIIType, encryption_key: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create reversible mask (encryption-based)

        Args:
            value: Value to mask
            pii_type: Type of PII
            encryption_key: Encryption key

        Returns:
            Dictionary with masked value and metadata for reversal
        """
        from .encryption import EncryptionManager

        encryption_key = encryption_key or self.config.encryption_key.get_secret_value()
        encryption_mgr = EncryptionManager(encryption_key)

        # Encrypt the value
        encrypted_value = encryption_mgr.encrypt(value)

        # Create metadata
        metadata = {
            "type": pii_type.value,
            "original_length": len(value),
            "masked_value": self._apply_masking_strategy(value, pii_type, MaskingStrategy.PARTIAL),
            "encrypted_value": encrypted_value,
            "strategy": "reversible_encryption",
            "timestamp": self._get_timestamp(),
        }

        return metadata

    def reverse_mask(
        self, masked_data: Dict[str, Any], encryption_key: Optional[str] = None
    ) -> str:
        """
        Reverse a reversible mask

        Args:
            masked_data: Masked data dictionary
            encryption_key: Encryption key

        Returns:
            Original value
        """
        from .encryption import EncryptionManager

        if masked_data.get("strategy") != "reversible_encryption":
            raise ValueError("Not a reversible mask")

        encryption_key = encryption_key or self.config.encryption_key.get_secret_value()
        encryption_mgr = EncryptionManager(encryption_key)

        encrypted_value = masked_data["encrypted_value"]
        return encryption_mgr.decrypt(encrypted_value)

    def mask_for_display(self, data: Any, user_role: str) -> Any:
        """
        Mask data based on user role

        Args:
            data: Data to mask
            user_role: User role for access control

        Returns:
            Role-appropriately masked data
        """
        # Define masking rules by role
        role_masking_rules = {
            "customer": {
                "mask_own_pii": False,
                "mask_others_pii": True,
                "mask_sensitive_fields": True,
            },
            "customer_service": {
                "mask_own_pii": False,
                "mask_others_pii": False,
                "mask_sensitive_fields": False,
            },
            "fraud_analyst": {
                "mask_own_pii": False,
                "mask_others_pii": False,
                "mask_sensitive_fields": False,
            },
            "admin": {
                "mask_own_pii": False,
                "mask_others_pii": False,
                "mask_sensitive_fields": False,
            },
        }

        rules = role_masking_rules.get(user_role, role_masking_rules["customer"])

        # Apply masking based on rules
        # In a real implementation, this would be more sophisticated
        if rules["mask_others_pii"]:
            return self.mask_structure(data, mask_all=True)
        elif rules["mask_sensitive_fields"]:
            return self.mask_structure(data, mask_all=False)
        else:
            return data

    def _get_timestamp(self) -> str:
        """Get current timestamp in ISO format"""
        from datetime import datetime

        return datetime.utcnow().isoformat()
