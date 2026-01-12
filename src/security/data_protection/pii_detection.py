# PII detection
# src/security/data_protection/pii_detection.py
"""
Personally Identifiable Information (PII) detection.
Identifies sensitive data in text and structured data.
"""
import re
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum
import logging
from dataclasses import dataclass
from ..config import SecurityPolicy, get_security_config


class PIIType(str, Enum):
    """PII data types"""

    SSN = "ssn"
    CREDIT_CARD = "credit_card"
    BANK_ACCOUNT = "bank_account"
    EMAIL = "email"
    PHONE = "phone"
    PASSPORT = "passport"
    DRIVER_LICENSE = "driver_license"
    DATE_OF_BIRTH = "date_of_birth"
    ADDRESS = "address"
    IP_ADDRESS = "ip_address"


@dataclass
class PIIEntity:
    """PII entity detection result"""

    type: PIIType
    value: str
    start: int
    end: int
    confidence: float
    context: Optional[str] = None


class PIIDetector:
    """
    PII Detection engine using regex patterns and contextual analysis

    Detects:
    - Social Security Numbers
    - Credit Card Numbers
    - Bank Account Numbers
    - Email Addresses
    - Phone Numbers
    - Passport Numbers
    - Driver License Numbers
    - Dates of Birth
    - Physical Addresses
    - IP Addresses
    """

    def __init__(self):
        self.config = get_security_config()
        self.policy = SecurityPolicy()
        self.logger = logging.getLogger(__name__)

        # Compile regex patterns
        self.patterns = self._compile_patterns()

        # Contextual keywords that indicate PII
        self.context_keywords = {
            PIIType.SSN: ["ssn", "social security", "tax id", "tin"],
            PIIType.CREDIT_CARD: ["credit card", "card number", "cc#", "visa", "mastercard"],
            PIIType.BANK_ACCOUNT: ["account number", "routing number", "aba", "iban", "swift"],
            PIIType.EMAIL: ["email", "e-mail", "contact"],
            PIIType.PHONE: ["phone", "mobile", "cell", "telephone"],
            PIIType.DATE_OF_BIRTH: ["dob", "birth date", "born on", "age"],
            PIIType.ADDRESS: ["address", "street", "city", "state", "zip"],
        }

    def _compile_patterns(self) -> Dict[PIIType, re.Pattern]:
        """Compile regex patterns for PII detection"""
        patterns = {
            PIIType.SSN: re.compile(r"\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b"),
            PIIType.CREDIT_CARD: re.compile(
                r"\b(?:\d[ -]*?){13,16}\b|"
                r"\b(?:4[0-9]{12}(?:[0-9]{3})?|"  # Visa
                r"5[1-5][0-9]{14}|"  # MasterCard
                r"3[47][0-9]{13}|"  # American Express
                r"3(?:0[0-5]|[68][0-9])[0-9]{11}|"  # Diners Club
                r"6(?:011|5[0-9]{2})[0-9]{12}|"  # Discover
                r"(?:2131|1800|35\d{3})\d{11})\b"  # JCB
            ),
            PIIType.BANK_ACCOUNT: re.compile(r"\b\d{8,17}\b"),
            PIIType.EMAIL: re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
            PIIType.PHONE: re.compile(
                r"\b(?:\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"
            ),
            PIIType.PASSPORT: re.compile(r"\b[A-Z]{1,2}\d{6,9}\b|\b\d{9}\b"),
            PIIType.DRIVER_LICENSE: re.compile(r"\b[A-Z]{1,2}\d{6,8}\b|\b\d{7,9}\b"),
            PIIType.DATE_OF_BIRTH: re.compile(
                r"\b(?:0[1-9]|1[0-2])[/-](?:0[1-9]|[12]\d|3[01])[/-](?:19|20)\d{2}\b|"
                r"\b(?:19|20)\d{2}[-/](?:0[1-9]|1[0-2])[-/](?:0[1-9]|[12]\d|3[01])\b"
            ),
            PIIType.ADDRESS: re.compile(
                r"\b\d+\s+[A-Za-z\s]+(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln)\b",
                re.IGNORECASE,
            ),
            PIIType.IP_ADDRESS: re.compile(
                r"\b(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\."
                r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\."
                r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\."
                r"(?:25[0-5]|2[0-4][0-9]|[01]?[0-9][0-9]?)\b"
            ),
        }

        return patterns

    def detect(self, text: str, context: Optional[str] = None) -> List[PIIEntity]:
        """
        Detect PII in text

        Args:
            text: Text to analyze
            context: Optional context for better detection

        Returns:
            List of detected PII entities
        """
        if not self.config.pii_detection_enabled:
            return []

        detected_entities = []

        for pii_type, pattern in self.patterns.items():
            matches = pattern.finditer(text)

            for match in matches:
                value = match.group()
                confidence = self._calculate_confidence(pii_type, value, text, context)

                # Only include high-confidence matches
                if confidence >= 0.7:
                    entity = PIIEntity(
                        type=pii_type,
                        value=value,
                        start=match.start(),
                        end=match.end(),
                        confidence=confidence,
                        context=self._extract_context(text, match.start(), match.end()),
                    )
                    detected_entities.append(entity)

        # Remove overlapping entities (keep higher confidence)
        detected_entities = self._remove_overlaps(detected_entities)

        return detected_entities

    def _calculate_confidence(
        self, pii_type: PIIType, value: str, text: str, context: Optional[str]
    ) -> float:
        """
        Calculate confidence score for PII detection

        Args:
            pii_type: Type of PII
            value: Detected value
            text: Full text
            context: Contextual information

        Returns:
            Confidence score between 0 and 1
        """
        base_confidence = 0.5

        # Check Luhn algorithm for credit cards
        if pii_type == PIIType.CREDIT_CARD and self._is_valid_credit_card(value):
            base_confidence += 0.3

        # Check SSN validation
        if pii_type == PIIType.SSN and self._is_valid_ssn(value):
            base_confidence += 0.2

        # Contextual analysis
        if context:
            context_lower = context.lower()
            if any(keyword in context_lower for keyword in self.context_keywords.get(pii_type, [])):
                base_confidence += 0.2

        # Positional context in text
        if pii_type in [PIIType.SSN, PIIType.CREDIT_CARD, PIIType.BANK_ACCOUNT]:
            # These often appear near labels
            preceding_text = text[max(0, text.find(value) - 50) : text.find(value)].lower()
            if any(
                keyword in preceding_text for keyword in self.context_keywords.get(pii_type, [])
            ):
                base_confidence += 0.1

        return min(base_confidence, 1.0)

    def _is_valid_credit_card(self, number: str) -> bool:
        """
        Validate credit card number using Luhn algorithm

        Args:
            number: Credit card number

        Returns:
            True if valid
        """
        # Remove non-digits
        digits = "".join(filter(str.isdigit, number))

        if len(digits) < 13 or len(digits) > 19:
            return False

        # Luhn algorithm
        total = 0
        reverse_digits = digits[::-1]

        for i, digit in enumerate(reverse_digits):
            n = int(digit)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n

        return total % 10 == 0

    def _is_valid_ssn(self, ssn: str) -> bool:
        """
        Validate SSN format and ranges

        Args:
            ssn: Social Security Number

        Returns:
            True if valid format
        """
        # Remove dashes and spaces
        clean_ssn = "".join(filter(str.isdigit, ssn))

        if len(clean_ssn) != 9:
            return False

        # Check area number (first 3 digits)
        area = int(clean_ssn[:3])

        # Invalid area numbers
        invalid_areas = {000, 666}
        if area in invalid_areas or area > 899:
            return False

        # Check group number (middle 2 digits)
        group = int(clean_ssn[3:5])
        if group == 00:
            return False

        # Check serial number (last 4 digits)
        serial = int(clean_ssn[5:])
        if serial == 0000:
            return False

        return True

    def _extract_context(self, text: str, start: int, end: int, window: int = 50) -> str:
        """
        Extract context around detected PII

        Args:
            text: Full text
            start: Start position
            end: End position
            window: Context window size

        Returns:
            Context string
        """
        context_start = max(0, start - window)
        context_end = min(len(text), end + window)

        context = text[context_start:context_end]

        # Add ellipsis if context is truncated
        if context_start > 0:
            context = "..." + context
        if context_end < len(text):
            context = context + "..."

        return context

    def _remove_overlaps(self, entities: List[PIIEntity]) -> List[PIIEntity]:
        """
        Remove overlapping entities, keeping higher confidence ones

        Args:
            entities: List of detected entities

        Returns:
            Filtered list
        """
        if not entities:
            return []

        # Sort by start position
        entities.sort(key=lambda e: e.start)

        filtered = []
        current = entities[0]

        for entity in entities[1:]:
            if entity.start < current.end:
                # Overlap detected, keep higher confidence
                if entity.confidence > current.confidence:
                    current = entity
            else:
                filtered.append(current)
                current = entity

        filtered.append(current)

        return filtered

    def detect_in_structure(self, data: Any, path: str = "") -> List[Dict[str, Any]]:
        """
        Detect PII in structured data (dict, list, etc.)

        Args:
            data: Structured data
            path: Current path in structure

        Returns:
            List of detection results
        """
        results = []

        if isinstance(data, dict):
            for key, value in data.items():
                current_path = f"{path}.{key}" if path else key

                # Check if key indicates PII
                key_lower = key.lower()
                for pii_type, keywords in self.context_keywords.items():
                    if any(keyword in key_lower for keyword in keywords):
                        if isinstance(value, str):
                            detected = self.detect(value, key)
                            for entity in detected:
                                results.append(
                                    {
                                        "path": current_path,
                                        "key": key,
                                        "type": entity.type.value,
                                        "value": entity.value,
                                        "confidence": entity.confidence,
                                    }
                                )

                # Recursively check nested structures
                if isinstance(value, (dict, list)):
                    results.extend(self.detect_in_structure(value, current_path))

        elif isinstance(data, list):
            for i, item in enumerate(data):
                current_path = f"{path}[{i}]"
                if isinstance(item, (dict, list, str)):
                    results.extend(self.detect_in_structure(item, current_path))

        elif isinstance(data, str):
            detected = self.detect(data)
            for entity in detected:
                results.append(
                    {
                        "path": path,
                        "key": "content",
                        "type": entity.type.value,
                        "value": entity.value,
                        "confidence": entity.confidence,
                    }
                )

        return results

    def create_pii_report(self, data: Any) -> Dict[str, Any]:
        """
        Create comprehensive PII detection report

        Args:
            data: Data to analyze

        Returns:
            PII report
        """
        detected = self.detect_in_structure(data)

        report = {
            "pii_detected": len(detected) > 0,
            "total_entities": len(detected),
            "entities_by_type": {},
            "risk_level": "low",
            "entities": detected,
        }

        # Count by type
        for entity in detected:
            pii_type = entity["type"]
            report["entities_by_type"][pii_type] = report["entities_by_type"].get(pii_type, 0) + 1

        # Calculate risk level
        high_risk_types = {PIIType.SSN.value, PIIType.CREDIT_CARD.value, PIIType.BANK_ACCOUNT.value}

        high_risk_count = sum(1 for entity in detected if entity["type"] in high_risk_types)

        if high_risk_count > 3:
            report["risk_level"] = "high"
        elif high_risk_count > 0:
            report["risk_level"] = "medium"

        return report
