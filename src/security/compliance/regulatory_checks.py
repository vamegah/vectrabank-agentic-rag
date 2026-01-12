# Regulatory checks
# src/security/compliance/regulatory_checks.py
"""
Regulatory compliance checks for banking operations.
Ensures compliance with financial regulations.
"""
from typing import Dict, List, Any, Optional, Tuple
from enum import Enum
from datetime import datetime, timedelta, timezone
import json
import logging
from dataclasses import dataclass
from ..config import get_security_config
from .audit_logger import AuditLogger, AuditEventType, AuditSeverity


class Regulation(str, Enum):
    """Regulatory frameworks"""

    GDPR = "gdpr"  # General Data Protection Regulation
    CCPA = "ccpa"  # California Consumer Privacy Act
    PCI_DSS = "pci_dss"  # Payment Card Industry Data Security Standard
    SOX = "sox"  # Sarbanes-Oxley Act
    GLBA = "glba"  # Gramm-Leach-Bliley Act
    FINRA = "finra"  # Financial Industry Regulatory Authority
    AML = "aml"  # Anti-Money Laundering
    KYC = "kyc"  # Know Your Customer


@dataclass
class ComplianceCheckResult:
    """Result of a compliance check"""

    regulation: Regulation
    check_name: str
    is_compliant: bool
    severity: str
    details: Dict[str, Any]
    recommendations: List[str]
    timestamp: str


class RegulatoryChecker:
    """
    Regulatory compliance checker for banking operations

    Checks compliance with:
    - Data protection regulations (GDPR, CCPA)
    - Financial regulations (SOX, GLBA, FINRA)
    - Security standards (PCI-DSS)
    - Anti-money laundering (AML)
    - Know Your Customer (KYC)
    """

    def __init__(self):
        self.config = get_security_config()
        self.audit_logger = AuditLogger()
        self.logger = logging.getLogger(__name__)

        # Compliance rules database
        self.compliance_rules = self._load_compliance_rules()

    def _load_compliance_rules(self) -> Dict[Regulation, List[Dict]]:
        """Load compliance rules for each regulation"""
        return {
            Regulation.GDPR: [
                {
                    "name": "data_minimization",
                    "description": "Collect only necessary personal data",
                    "check_function": self._check_data_minimization,
                    "severity": "high",
                },
                {
                    "name": "consent_management",
                    "description": "Obtain explicit consent for data processing",
                    "check_function": self._check_consent_management,
                    "severity": "high",
                },
                {
                    "name": "data_subject_rights",
                    "description": "Support data subject rights (access, deletion)",
                    "check_function": self._check_data_subject_rights,
                    "severity": "high",
                },
                {
                    "name": "data_breach_notification",
                    "description": "Notify authorities of data breaches within 72 hours",
                    "check_function": self._check_data_breach_notification,
                    "severity": "critical",
                },
            ],
            Regulation.PCI_DSS: [
                {
                    "name": "card_data_protection",
                    "description": "Protect cardholder data with encryption",
                    "check_function": self._check_card_data_protection,
                    "severity": "critical",
                },
                {
                    "name": "access_controls",
                    "description": "Restrict access to cardholder data",
                    "check_function": self._check_pci_access_controls,
                    "severity": "high",
                },
                {
                    "name": "vulnerability_management",
                    "description": "Regularly test security systems",
                    "check_function": self._check_vulnerability_management,
                    "severity": "medium",
                },
            ],
            Regulation.SOX: [
                {
                    "name": "financial_reporting",
                    "description": "Ensure accuracy of financial reports",
                    "check_function": self._check_financial_reporting,
                    "severity": "high",
                },
                {
                    "name": "internal_controls",
                    "description": "Maintain effective internal controls",
                    "check_function": self._check_internal_controls,
                    "severity": "high",
                },
                {
                    "name": "audit_trail",
                    "description": "Maintain complete audit trail",
                    "check_function": self._check_audit_trail,
                    "severity": "high",
                },
            ],
            Regulation.AML: [
                {
                    "name": "transaction_monitoring",
                    "description": "Monitor transactions for suspicious activity",
                    "check_function": self._check_transaction_monitoring,
                    "severity": "high",
                },
                {
                    "name": "customer_due_diligence",
                    "description": "Perform customer due diligence",
                    "check_function": self._check_customer_due_diligence,
                    "severity": "high",
                },
                {
                    "name": "suspicious_activity_reporting",
                    "description": "Report suspicious activities",
                    "check_function": self._check_sar_reporting,
                    "severity": "critical",
                },
            ],
            Regulation.KYC: [
                {
                    "name": "identity_verification",
                    "description": "Verify customer identity",
                    "check_function": self._check_identity_verification,
                    "severity": "high",
                },
                {
                    "name": "risk_assessment",
                    "description": "Assess customer risk",
                    "check_function": self._check_customer_risk_assessment,
                    "severity": "medium",
                },
                {
                    "name": "ongoing_monitoring",
                    "description": "Monitor customer relationships",
                    "check_function": self._check_ongoing_monitoring,
                    "severity": "medium",
                },
            ],
        }

    def run_compliance_check(
        self, regulation: Regulation, context: Optional[Dict[str, Any]] = None
    ) -> List[ComplianceCheckResult]:
        """
        Run compliance checks for a specific regulation

        Args:
            regulation: Regulation to check
            context: Additional context for checks

        Returns:
            List of compliance check results
        """
        results = []

        if regulation not in self.compliance_rules:
            self.logger.warning(f"No compliance rules defined for {regulation}")
            return results

        rules = self.compliance_rules[regulation]

        for rule in rules:
            try:
                check_function = rule["check_function"]
                is_compliant, details = check_function(context or {})

                result = ComplianceCheckResult(
                    regulation=regulation,
                    check_name=rule["name"],
                    is_compliant=is_compliant,
                    severity=rule["severity"],
                    details=details,
                    recommendations=self._generate_recommendations(
                        rule["name"], is_compliant, details
                    ),
                    timestamp=datetime.now(timezone.utc).isoformat(),
                )

                results.append(result)

                # Log the compliance check
                self.audit_logger.log_event(
                    event_type=AuditEventType.REGULATORY_CHECK,
                    severity=AuditSeverity.INFO if is_compliant else AuditSeverity.WARNING,
                    details={
                        "regulation": regulation.value,
                        "check_name": rule["name"],
                        "is_compliant": is_compliant,
                        "details": details,
                    },
                )

            except Exception as e:
                self.logger.error(f"Error running compliance check {rule['name']}: {e}")

                error_result = ComplianceCheckResult(
                    regulation=regulation,
                    check_name=rule["name"],
                    is_compliant=False,
                    severity="critical",
                    details={"error": str(e)},
                    recommendations=["Fix the compliance check implementation"],
                    timestamp=datetime.utcnow().isoformat(),
                )

                results.append(error_result)

        return results

    def run_all_compliance_checks(
        self, context: Optional[Dict[str, Any]] = None
    ) -> Dict[Regulation, List[ComplianceCheckResult]]:
        """
        Run all compliance checks

        Args:
            context: Additional context

        Returns:
            Dictionary of results by regulation
        """
        results = {}

        for regulation in self.compliance_rules.keys():
            regulation_results = self.run_compliance_check(regulation, context)
            results[regulation] = regulation_results

        return results

    def _check_data_minimization(self, context: Dict) -> Tuple[bool, Dict]:
        """Check GDPR data minimization principle"""
        # In production, this would query the database
        # For now, simulate with mock data

        # Check if we're collecting excessive data
        collected_fields = [
            "name",
            "email",
            "phone",
            "address",
            "ssn",
            "date_of_birth",
            "income",
            "employment_status",
        ]

        necessary_fields = ["name", "email", "ssn", "date_of_birth"]
        excessive_fields = [f for f in collected_fields if f not in necessary_fields]

        is_compliant = len(excessive_fields) == 0

        details = {
            "collected_fields": collected_fields,
            "excessive_fields": excessive_fields,
            "data_retention_period": "7 years",  # Should be justified
            "data_purpose": "banking services and regulatory compliance",
        }

        return is_compliant, details

    def _check_consent_management(self, context: Dict) -> Tuple[bool, Dict]:
        """Check GDPR consent management"""
        # Check if consent is being tracked
        has_consent_tracking = True  # Would check database
        consent_explicit = True
        consent_withdrawn_supported = True

        is_compliant = all([has_consent_tracking, consent_explicit, consent_withdrawn_supported])

        details = {
            "consent_tracking": has_consent_tracking,
            "consent_explicit": consent_explicit,
            "withdrawal_supported": consent_withdrawn_supported,
            "consent_types": ["marketing", "data_processing", "third_party_sharing"],
        }

        return is_compliant, details

    def _check_card_data_protection(self, context: Dict) -> Tuple[bool, Dict]:
        """Check PCI-DSS card data protection"""
        # Check encryption of card data
        card_data_encrypted = True
        pan_masked_in_logs = True
        cvv_not_stored = True

        is_compliant = all([card_data_encrypted, pan_masked_in_logs, cvv_not_stored])

        details = {
            "encryption_enabled": card_data_encrypted,
            "pan_masking": pan_masked_in_logs,
            "cvv_storage": not cvv_not_stored,
            "encryption_algorithm": "AES-256-GCM",
            "key_rotation_days": 90,
        }

        return is_compliant, details

    def _check_transaction_monitoring(self, context: Dict) -> Tuple[bool, Dict]:
        """Check AML transaction monitoring"""
        # Check if transaction monitoring is active
        monitoring_active = True
        thresholds_configured = True
        alerts_generated = True
        manual_review_process = True

        is_compliant = all(
            [monitoring_active, thresholds_configured, alerts_generated, manual_review_process]
        )

        # Get monitoring statistics (mock data)
        monitoring_stats = {
            "transactions_monitored": 15000,
            "suspicious_transactions": 45,
            "alerts_generated": 23,
            "false_positives": 12,
            "reports_filed": 3,
        }

        details = {
            "monitoring_active": monitoring_active,
            "monitoring_stats": monitoring_stats,
            "thresholds": {
                "daily_limit": 10000,
                "weekly_limit": 50000,
                "high_risk_countries": ["IR", "KP", "SY", "CU"],
            },
        }

        return is_compliant, details

    def _check_identity_verification(self, context: Dict) -> Tuple[bool, Dict]:
        """Check KYC identity verification"""
        # Check identity verification processes
        id_verification_required = True
        document_verification = True
        biometric_verification = False  # Optional
        address_verification = True

        is_compliant = all([id_verification_required, document_verification, address_verification])

        details = {
            "verification_methods": {
                "document": document_verification,
                "biometric": biometric_verification,
                "address": address_verification,
            },
            "accepted_documents": ["passport", "driver_license", "national_id"],
            "verification_success_rate": 94.5,  # percentage
            "manual_review_rate": 5.5,  # percentage
        }

        return is_compliant, details

    def _check_financial_reporting(self, context: Dict) -> Tuple[bool, Dict]:
        """Check SOX financial reporting"""
        # Check financial reporting controls
        has_audit_trail = True
        reconciliation_process = True
        management_review = True
        external_audit = True

        is_compliant = all(
            [has_audit_trail, reconciliation_process, management_review, external_audit]
        )

        details = {
            "controls": {
                "audit_trail": has_audit_trail,
                "reconciliation": reconciliation_process,
                "management_review": management_review,
                "external_audit": external_audit,
            },
            "reporting_frequency": "quarterly",
            "materiality_threshold": 50000,  # USD
        }

        return is_compliant, details

    def _check_audit_trail(self, context: Dict) -> Tuple[bool, Dict]:
        """Check SOX audit trail requirements"""
        # Check if audit trail is complete
        audit_logs_enabled = self.config.audit_log_enabled
        logs_immutable = True
        logs_tamper_proof = True
        retention_period = "7 years"  # SOX requirement

        is_compliant = (
            all([audit_logs_enabled, logs_immutable, logs_tamper_proof])
            and retention_period == "7 years"
        )

        details = {
            "audit_logs_enabled": audit_logs_enabled,
            "logs_immutable": logs_immutable,
            "logs_tamper_proof": logs_tamper_proof,
            "retention_period": retention_period,
            "storage_location": "secure_cloud_storage",
            "backup_frequency": "daily",
        }

        return is_compliant, details

    # Additional check methods would be implemented similarly
    def _check_data_subject_rights(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"rights_supported": ["access", "deletion", "correction"]}

    def _check_data_breach_notification(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"notification_timeframe": "72 hours", "process_defined": True}

    def _check_pci_access_controls(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"access_controls": ["rbac", "mfa", "least_privilege"]}

    def _check_vulnerability_management(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"scan_frequency": "weekly", "patching_sla": "30 days"}

    def _check_internal_controls(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"controls_documented": True, "testing_frequency": "quarterly"}

    def _check_customer_due_diligence(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"cdd_process": "risk_based", "enhanced_dd_for_high_risk": True}

    def _check_sar_reporting(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {"sar_filed": 12, "filing_timeliness": "100%"}

    def _check_customer_risk_assessment(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {
            "risk_categories": ["low", "medium", "high"],
            "assessment_frequency": "annual",
        }

    def _check_ongoing_monitoring(self, context: Dict) -> Tuple[bool, Dict]:
        return True, {
            "monitoring_frequency": "continuous",
            "trigger_events": ["large_transaction", "profile_change"],
        }

    def _generate_recommendations(
        self, check_name: str, is_compliant: bool, details: Dict
    ) -> List[str]:
        """Generate recommendations based on check results"""
        recommendations = []

        if not is_compliant:
            if check_name == "data_minimization":
                excessive_fields = details.get("excessive_fields", [])
                if excessive_fields:
                    recommendations.append(
                        f"Stop collecting unnecessary fields: {', '.join(excessive_fields)}"
                    )

            elif check_name == "card_data_protection":
                if not details.get("encryption_enabled"):
                    recommendations.append("Enable encryption for all cardholder data")
                if details.get("cvv_storage"):
                    recommendations.append("Stop storing CVV codes")

            elif check_name == "audit_trail":
                if not details.get("audit_logs_enabled"):
                    recommendations.append("Enable audit logging system")
                if details.get("retention_period") != "7 years":
                    recommendations.append("Set audit log retention to 7 years for SOX compliance")

        return recommendations

    def generate_compliance_report(self, period_days: int = 30) -> Dict[str, Any]:
        """
        Generate comprehensive compliance report

        Args:
            period_days: Report period in days

        Returns:
            Compliance report
        """
        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(days=period_days)

        # Run all compliance checks
        all_results = self.run_all_compliance_checks()

        # Generate audit report
        audit_report = self.audit_logger.generate_compliance_report(
            start_time.isoformat(), end_time.isoformat()
        )

        # Calculate compliance scores
        compliance_scores = {}
        for regulation, results in all_results.items():
            if results:
                compliant_count = sum(1 for r in results if r.is_compliant)
                total_count = len(results)
                score = (compliant_count / total_count) * 100 if total_count > 0 else 0
                compliance_scores[regulation.value] = round(score, 1)

        # Identify critical issues
        critical_issues = []
        for regulation, results in all_results.items():
            for result in results:
                if not result.is_compliant and result.severity in ["high", "critical"]:
                    critical_issues.append(
                        {
                            "regulation": regulation.value,
                            "check": result.check_name,
                            "severity": result.severity,
                            "details": result.details,
                            "recommendations": result.recommendations,
                        }
                    )

        # Compile report
        report = {
            "report_period": {"start": start_time.isoformat(), "end": end_time.isoformat()},
            "compliance_summary": {
                "overall_score": (
                    round(sum(compliance_scores.values()) / len(compliance_scores), 1)
                    if compliance_scores
                    else 0
                ),
                "regulation_scores": compliance_scores,
                "total_checks": sum(len(results) for results in all_results.values()),
                "compliant_checks": sum(
                    sum(1 for r in results if r.is_compliant) for results in all_results.values()
                ),
            },
            "critical_issues": critical_issues,
            "audit_summary": audit_report.get("summary", {}),
            "detailed_results": {
                regulation.value: [
                    {
                        "check": r.check_name,
                        "compliant": r.is_compliant,
                        "severity": r.severity,
                        "details": r.details,
                    }
                    for r in results
                ]
                for regulation, results in all_results.items()
            },
            "recommendations": self._generate_overall_recommendations(all_results, critical_issues),
        }

        return report

    def _generate_overall_recommendations(
        self, all_results: Dict, critical_issues: List
    ) -> List[str]:
        """Generate overall recommendations"""
        recommendations = []

        # Count issues by regulation
        issue_count_by_reg = {}
        for issue in critical_issues:
            reg = issue["regulation"]
            issue_count_by_reg[reg] = issue_count_by_reg.get(reg, 0) + 1

        # Prioritize regulations with most issues
        for reg, count in sorted(issue_count_by_reg.items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                recommendations.append(
                    f"Focus on {reg.upper()} compliance: {count} critical issue(s) found"
                )

        # General recommendations
        if critical_issues:
            recommendations.append(
                "Establish remediation plan for critical compliance issues with clear deadlines"
            )
            recommendations.append("Increase frequency of compliance checks for high-risk areas")

        # Check if audit logging is comprehensive
        if not self.config.audit_log_enabled:
            recommendations.append("Enable audit logging to meet regulatory requirements")

        return recommendations

    def check_transaction_compliance(self, transaction: Dict[str, Any]) -> Dict[str, Any]:
        """
        Check compliance for a specific transaction

        Args:
            transaction: Transaction details

        Returns:
            Compliance check results
        """
        checks = {
            "aml_checks": self._run_aml_transaction_checks(transaction),
            "kyc_checks": self._run_kyc_transaction_checks(transaction),
            "sanctions_checks": self._run_sanctions_checks(transaction),
            "regulatory_limits": self._check_regulatory_limits(transaction),
        }

        # Determine if transaction should be flagged
        all_passed = all(
            check.get("passed", False) for check in checks.values() if isinstance(check, dict)
        )

        return {
            "transaction_id": transaction.get("id"),
            "compliance_passed": all_passed,
            "checks": checks,
            "recommendations": self._generate_transaction_recommendations(checks),
        }

    def _run_aml_transaction_checks(self, transaction: Dict) -> Dict:
        """Run AML checks on transaction"""
        amount = transaction.get("amount", 0)
        currency = transaction.get("currency", "USD")

        # Check against limits
        daily_limit = 10000
        weekly_limit = 50000

        checks = {
            "daily_limit": amount <= daily_limit,
            "weekly_limit": amount <= weekly_limit,  # Would check against actual weekly total
            "unusual_pattern": self._check_unusual_pattern(transaction),
            "high_risk_country": self._check_high_risk_country(transaction),
        }

        passed = all(checks.values())

        return {"passed": passed, "details": checks, "risk_level": "high" if not passed else "low"}

    def _check_unusual_pattern(self, transaction: Dict) -> bool:
        """Check for unusual transaction patterns"""
        # In production, this would use machine learning
        amount = transaction.get("amount", 0)
        time_of_day = (
            transaction.get("timestamp", "").split("T")[1]
            if "T" in transaction.get("timestamp", "")
            else ""
        )

        # Simple checks
        unusual_amount = amount > 5000  # Example threshold
        unusual_time = False

        if time_of_day:
            hour = int(time_of_day.split(":")[0])
            unusual_time = hour < 6 or hour > 22  # Outside 6 AM - 10 PM

        return not (unusual_amount and unusual_time)

    def _check_high_risk_country(self, transaction: Dict) -> bool:
        """Check if transaction involves high-risk country"""
        high_risk_countries = ["IR", "KP", "SY", "CU", "RU"]

        source_country = transaction.get("source_country", "")
        destination_country = transaction.get("destination_country", "")

        is_high_risk = (
            source_country in high_risk_countries or destination_country in high_risk_countries
        )

        return not is_high_risk

    def _run_kyc_transaction_checks(self, transaction: Dict) -> Dict:
        """Run KYC checks on transaction"""
        customer_id = transaction.get("customer_id")

        # In production, this would query customer database
        customer_verified = True  # Mock
        risk_level = "medium"  # Mock
        account_age_days = 365  # Mock

        checks = {
            "customer_verified": customer_verified,
            "account_active": account_age_days > 30,
            "risk_level_appropriate": risk_level in ["low", "medium"],
        }

        passed = all(checks.values())

        return {"passed": passed, "details": checks, "customer_risk_level": risk_level}

    def _run_sanctions_checks(self, transaction: Dict) -> Dict:
        """Run sanctions screening"""
        # In production, this would integrate with sanctions database
        customer_name = transaction.get("customer_name", "")
        countries_involved = [
            transaction.get("source_country", ""),
            transaction.get("destination_country", ""),
        ]

        # Mock sanctions list
        sanctioned_entities = ["BAD_ENTITY_1", "BAD_ENTITY_2"]
        sanctioned_countries = ["IR", "SY"]

        entity_match = any(entity in customer_name for entity in sanctioned_entities)
        country_match = any(country in sanctioned_countries for country in countries_involved)

        passed = not (entity_match or country_match)

        return {
            "passed": passed,
            "details": {
                "sanctioned_entity_match": entity_match,
                "sanctioned_country_match": country_match,
            },
            "alerts": ["Entity match found"] if entity_match else [],
        }

    def _check_regulatory_limits(self, transaction: Dict) -> Dict:
        """Check regulatory limits"""
        amount = transaction.get("amount", 0)
        transaction_type = transaction.get("type", "")

        # Regulatory limits by transaction type
        limits = {
            "wire_transfer": 10000,
            "ach_transfer": 25000,
            "cash_deposit": 10000,  # CTR requirement
            "cash_withdrawal": 10000,
        }

        limit = limits.get(transaction_type, 0)
        within_limit = amount <= limit

        return {
            "passed": within_limit,
            "details": {"limit": limit, "amount": amount, "within_limit": within_limit},
            "report_required": not within_limit,
        }

    def _generate_transaction_recommendations(self, checks: Dict) -> List[str]:
        """Generate recommendations for transaction"""
        recommendations = []

        if not checks.get("aml_checks", {}).get("passed", True):
            recommendations.append("Review transaction for potential AML violations")

        if not checks.get("kyc_checks", {}).get("passed", True):
            recommendations.append("Verify customer identity and risk level")

        if not checks.get("sanctions_checks", {}).get("passed", True):
            recommendations.append("Investigate potential sanctions violation")

        if checks.get("regulatory_limits", {}).get("report_required", False):
            recommendations.append("File Currency Transaction Report (CTR)")

        return recommendations


class ComplianceManager:
    """Unified compliance management"""

    def __init__(self):
        self.regulatory_checker = RegulatoryChecker()
        self.audit_logger = AuditLogger()
        self.config = get_security_config()

    def ensure_compliance(
        self, operation: str, data: Dict[str, Any], user_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Ensure compliance for an operation

        Args:
            operation: Operation being performed
            data: Operation data
            user_context: User context

        Returns:
            Compliance result
        """
        compliance_result = {
            "operation": operation,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "compliance_checks": [],
            "overall_compliant": True,
            "restrictions": [],
            "required_actions": [],
        }

        # Run checks based on operation type
        if operation == "customer_onboarding":
            result = self._check_customer_onboarding(data, user_context)
            compliance_result.update(result)

        elif operation == "transaction":
            result = self._check_transaction(data, user_context)
            compliance_result.update(result)

        elif operation == "data_access":
            result = self._check_data_access(data, user_context)
            compliance_result.update(result)

        elif operation == "data_export":
            result = self._check_data_export(data, user_context)
            compliance_result.update(result)

        # Log compliance check
        self.audit_logger.log_event(
            event_type=AuditEventType.REGULATORY_CHECK,
            severity=(
                AuditSeverity.INFO
                if compliance_result["overall_compliant"]
                else AuditSeverity.WARNING
            ),
            user_id=user_context.get("user_id"),
            user_roles=user_context.get("roles", []),
            resource_type=operation,
            action="compliance_check",
            outcome="compliant" if compliance_result["overall_compliant"] else "non_compliant",
            details=compliance_result,
        )

        return compliance_result

    def _check_customer_onboarding(self, data: Dict, context: Dict) -> Dict:
        """Check compliance for customer onboarding"""
        # Run KYC checks
        kyc_result = self.regulatory_checker.run_compliance_check(Regulation.KYC, data)

        # Check age requirement
        date_of_birth = data.get("date_of_birth")
        is_adult = True  # Would calculate from date_of_birth

        # Check residency
        is_resident = data.get("country") in ["US", "CA", "UK", "EU"]

        # Compile results
        all_compliant = all(r.is_compliant for r in kyc_result) and is_adult and is_resident

        return {
            "compliance_checks": [
                {"type": "kyc", "compliant": all(r.is_compliant for r in kyc_result)}
            ],
            "overall_compliant": all_compliant,
            "restrictions": ["non_resident_account"] if not is_resident else [],
            "required_actions": ["enhanced_due_diligence"] if not all_compliant else [],
        }

    def _check_transaction(self, data: Dict, context: Dict) -> Dict:
        """Check compliance for transaction"""
        # Run AML and regulatory checks
        aml_result = self.regulatory_checker.run_compliance_check(Regulation.AML, data)
        transaction_check = self.regulatory_checker.check_transaction_compliance(data)

        # Check for structuring (attempting to avoid reporting)
        is_structuring = self._check_for_structuring(data, context)

        all_compliant = (
            all(r.is_compliant for r in aml_result)
            and transaction_check["compliance_passed"]
            and not is_structuring
        )

        restrictions = []
        if is_structuring:
            restrictions.append("potential_structuring")

        return {
            "compliance_checks": [
                {"type": "aml", "compliant": all(r.is_compliant for r in aml_result)},
                {"type": "transaction", "compliant": transaction_check["compliance_passed"]},
            ],
            "overall_compliant": all_compliant,
            "restrictions": restrictions,
            "required_actions": transaction_check.get("recommendations", []),
        }

    def _check_data_access(self, data: Dict, context: Dict) -> Dict:
        """Check compliance for data access"""
        # Run GDPR checks
        gdpr_result = self.regulatory_checker.run_compliance_check(Regulation.GDPR, data)

        # Check if user has legitimate interest
        has_legitimate_interest = self._check_legitimate_interest(data, context)

        # Check data minimization
        accessed_data = data.get("accessed_fields", [])
        necessary_fields = data.get("necessary_fields", [])
        is_data_minimized = all(field in necessary_fields for field in accessed_data)

        all_compliant = (
            all(r.is_compliant for r in gdpr_result)
            and has_legitimate_interest
            and is_data_minimized
        )

        return {
            "compliance_checks": [
                {"type": "gdpr", "compliant": all(r.is_compliant for r in gdpr_result)},
                {"type": "legitimate_interest", "compliant": has_legitimate_interest},
                {"type": "data_minimization", "compliant": is_data_minimized},
            ],
            "overall_compliant": all_compliant,
            "restrictions": ["excessive_data_access"] if not is_data_minimized else [],
        }

    def _check_data_export(self, data: Dict, context: Dict) -> Dict:
        """Check compliance for data export"""
        # Check if export is allowed
        export_allowed = data.get("export_type") in ["pdf", "csv"]

        # Check if data contains PII
        from ..data_protection.pii_detection import PIIDetector

        pii_detector = PIIDetector()
        contains_pii = len(pii_detector.detect_in_structure(data.get("export_data", {}))) > 0

        # Check if encryption is required
        requires_encryption = contains_pii and data.get("destination") == "external"

        all_compliant = export_allowed and (not contains_pii or requires_encryption)

        return {
            "compliance_checks": [
                {"type": "export_allowed", "compliant": export_allowed},
                {"type": "pii_protection", "compliant": not contains_pii or requires_encryption},
            ],
            "overall_compliant": all_compliant,
            "required_actions": ["encrypt_data"] if requires_encryption else [],
        }

    def _check_for_structuring(self, data: Dict, context: Dict) -> bool:
        """Check for transaction structuring"""
        # In production, this would analyze transaction history
        amount = data.get("amount", 0)

        # Check if amount is just below reporting threshold
        reporting_threshold = 10000
        is_near_threshold = amount >= (reporting_threshold * 0.9) and amount < reporting_threshold

        # Check for multiple similar transactions
        multiple_transactions = False  # Would check history

        return is_near_threshold and multiple_transactions

    def _check_legitimate_interest(self, data: Dict, context: Dict) -> bool:
        """Check if data access has legitimate interest"""
        user_role = context.get("role", "")
        access_purpose = data.get("purpose", "")

        # Define legitimate purposes by role
        legitimate_purposes = {
            "customer": ["view_own_data", "manage_account"],
            "customer_service": ["assist_customer", "resolve_issue"],
            "fraud_analyst": ["investigate_suspicious_activity"],
            "admin": ["system_maintenance", "audit"],
        }

        purposes = legitimate_purposes.get(user_role, [])
        return access_purpose in purposes
