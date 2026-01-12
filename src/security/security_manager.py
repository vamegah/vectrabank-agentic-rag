# src/security/security_manager.py
"""
Unified security manager integrating all security components.
Provides a single interface for security operations.
"""
from typing import Dict, Any, Optional, List
import logging
from datetime import datetime

from security.authentication.api_key_auth import AuthenticationManager
from security.authorization.policy_enforcement import AuthorizationManager
from security.compliance.regulatory_checks import ComplianceManager
from security.data_protection.encryption import DataProtectionManager

from .config import get_security_config, SecurityConfig
from .compliance.audit_logger import AuditLogger, AuditEventType, AuditSeverity


class SecurityManager:
    """
    Unified security manager for VectraBank

    Integrates:
    - Authentication
    - Authorization
    - Data Protection
    - Compliance
    - Audit Logging
    """

    def __init__(self, config: Optional[SecurityConfig] = None):
        self.config = config or get_security_config()
        self.logger = logging.getLogger(__name__)

        # Initialize components
        self.authentication = AuthenticationManager()
        self.authorization = AuthorizationManager()
        self.data_protection = DataProtectionManager()
        self.compliance = ComplianceManager()
        self.audit_logger = AuditLogger()

        self.logger.info("Security Manager initialized")

    async def authenticate_request(self, request_headers: Dict[str, str]) -> Dict[str, Any]:
        """
        Authenticate incoming request

        Args:
            request_headers: HTTP request headers

        Returns:
            Authentication result
        """
        try:
            auth_result = await self.authentication.authenticate(request_headers)

            # Log successful authentication
            self.audit_logger.log_event(
                event_type=AuditEventType.LOGIN_SUCCESS,
                severity=AuditSeverity.INFO,
                user_id=auth_result.get("user_id"),
                user_roles=auth_result.get("roles", []),
                source_ip=request_headers.get("X-Forwarded-For"),
                user_agent=request_headers.get("User-Agent"),
                outcome="success",
            )

            return auth_result

        except Exception as e:
            # Log failed authentication
            self.audit_logger.log_event(
                event_type=AuditEventType.LOGIN_FAILURE,
                severity=AuditSeverity.WARNING,
                source_ip=request_headers.get("X-Forwarded-For"),
                user_agent=request_headers.get("User-Agent"),
                outcome="failure",
                details={"error": str(e)},
            )

            raise

    def authorize_request(
        self, user_id: str, action: str, resource: str, context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Authorize request

        Args:
            user_id: User identifier
            action: Action to perform
            resource: Resource to access
            context: Additional context

        Returns:
            True if authorized
        """
        try:
            is_authorized = self.authorization.check_access(user_id, action, resource, context)

            # Log authorization attempt
            self.audit_logger.log_event(
                event_type=(
                    AuditEventType.ACCESS_GRANTED if is_authorized else AuditEventType.ACCESS_DENIED
                ),
                severity=AuditSeverity.INFO if is_authorized else AuditSeverity.WARNING,
                user_id=user_id,
                resource_type=resource.split("/")[0] if "/" in resource else resource,
                resource_id=(
                    resource.split("/")[1]
                    if "/" in resource and len(resource.split("/")) > 1
                    else None
                ),
                action=action,
                outcome="granted" if is_authorized else "denied",
                details=context or {},
            )

            return is_authorized

        except Exception as e:
            self.logger.error(f"Authorization error: {e}")

            # Log authorization error
            self.audit_logger.log_event(
                event_type=AuditEventType.ACCESS_DENIED,
                severity=AuditSeverity.ERROR,
                user_id=user_id,
                resource_type=resource.split("/")[0] if "/" in resource else resource,
                action=action,
                outcome="error",
                details={"error": str(e)},
            )

            return False

    def protect_data(
        self,
        data: Any,
        protection_level: str = "standard",
        user_context: Optional[Dict[str, Any]] = None,
    ) -> Any:
        """
        Apply data protection

        Args:
            data: Data to protect
            protection_level: Protection level
            user_context: User context for role-based masking

        Returns:
            Protected data
        """
        try:
            if user_context and user_context.get("role"):
                # Apply role-based masking
                from .data_protection.data_masking import DataMasker

                masker = DataMasker()
                protected_data = masker.mask_for_display(data, user_context["role"])
            else:
                # Apply standard protection
                protected_data = self.data_protection.protect_data(data, protection_level)

            # Log PII detection if enabled
            if self.config.pii_detection_enabled:
                from .data_protection.pii_detection import PIIDetector

                detector = PIIDetector()
                pii_report = detector.create_pii_report(data)

                if pii_report["pii_detected"]:
                    self.audit_logger.log_event(
                        event_type=AuditEventType.PII_DETECTED,
                        severity=AuditSeverity.INFO,
                        user_id=user_context.get("user_id") if user_context else None,
                        outcome="detected",
                        details={"pii_report": pii_report, "protection_applied": protection_level},
                    )

            return protected_data

        except Exception as e:
            self.logger.error(f"Data protection error: {e}")

            # Log protection error
            self.audit_logger.log_event(
                event_type=AuditEventType.PII_DETECTED,
                severity=AuditSeverity.ERROR,
                user_id=user_context.get("user_id") if user_context else None,
                outcome="error",
                details={"error": str(e)},
            )

            return data

    def check_compliance(
        self, operation: str, data: Dict[str, Any], user_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Check compliance for operation

        Args:
            operation: Operation type
            data: Operation data
            user_context: User context

        Returns:
            Compliance result
        """
        try:
            compliance_result = self.compliance.ensure_compliance(operation, data, user_context)

            return compliance_result

        except Exception as e:
            self.logger.error(f"Compliance check error: {e}")

            return {
                "operation": operation,
                "timestamp": datetime.utcnow().isoformat(),
                "compliance_checks": [],
                "overall_compliant": False,
                "error": str(e),
            }

    def generate_security_report(self, start_time: str, end_time: str) -> Dict[str, Any]:
        """
        Generate comprehensive security report

        Args:
            start_time: Start time
            end_time: End time

        Returns:
            Security report
        """
        # Generate compliance report
        compliance_report = self.compliance.regulatory_checker.generate_compliance_report(
            period_days=30
        )

        # Generate audit report
        audit_report = self.audit_logger.generate_compliance_report(start_time, end_time)

        # Compile security metrics
        security_metrics = self._calculate_security_metrics(start_time, end_time)

        report = {
            "report_period": {"start": start_time, "end": end_time},
            "executive_summary": {
                "overall_security_score": self._calculate_security_score(
                    compliance_report, audit_report, security_metrics
                ),
                "critical_issues": len(
                    compliance_report.get("critical_issues", [])
                    + audit_report.get("summary", {}).get("critical_events", [])
                ),
                "compliance_score": compliance_report.get("compliance_summary", {}).get(
                    "overall_score", 0
                ),
            },
            "compliance": compliance_report,
            "audit": audit_report,
            "security_metrics": security_metrics,
            "recommendations": self._generate_security_recommendations(
                compliance_report, audit_report, security_metrics
            ),
        }

        return report

    def _calculate_security_metrics(self, start_time: str, end_time: str) -> Dict[str, Any]:
        """Calculate security metrics"""
        # Query audit logs for metrics
        logs = self.audit_logger.query_logs(start_time=start_time, end_time=end_time)

        # Calculate metrics
        total_events = len(logs)

        auth_events = [
            l
            for l in logs
            if l.event_type
            in [AuditEventType.LOGIN_SUCCESS, AuditEventType.LOGIN_FAILURE, AuditEventType.LOGOUT]
        ]

        access_events = [
            l
            for l in logs
            if l.event_type in [AuditEventType.ACCESS_GRANTED, AuditEventType.ACCESS_DENIED]
        ]

        security_events = [
            l
            for l in logs
            if l.severity in [AuditSeverity.WARNING, AuditSeverity.ERROR, AuditSeverity.CRITICAL]
        ]

        metrics = {
            "total_events": total_events,
            "authentication": {
                "successful_logins": len(
                    [e for e in auth_events if e.event_type == AuditEventType.LOGIN_SUCCESS]
                ),
                "failed_logins": len(
                    [e for e in auth_events if e.event_type == AuditEventType.LOGIN_FAILURE]
                ),
                "login_success_rate": (
                    len([e for e in auth_events if e.event_type == AuditEventType.LOGIN_SUCCESS])
                    / len(auth_events)
                    * 100
                    if auth_events
                    else 100
                ),
            },
            "authorization": {
                "access_granted": len(
                    [e for e in access_events if e.event_type == AuditEventType.ACCESS_GRANTED]
                ),
                "access_denied": len(
                    [e for e in access_events if e.event_type == AuditEventType.ACCESS_DENIED]
                ),
                "denial_rate": (
                    len([e for e in access_events if e.event_type == AuditEventType.ACCESS_DENIED])
                    / len(access_events)
                    * 100
                    if access_events
                    else 0
                ),
            },
            "security_incidents": {
                "total_incidents": len(security_events),
                "by_severity": {
                    "warning": len(
                        [e for e in security_events if e.severity == AuditSeverity.WARNING]
                    ),
                    "error": len([e for e in security_events if e.severity == AuditSeverity.ERROR]),
                    "critical": len(
                        [e for e in security_events if e.severity == AuditSeverity.CRITICAL]
                    ),
                },
            },
            "pii_protection": {
                "pii_detected": len(
                    [e for e in logs if e.event_type == AuditEventType.PII_DETECTED]
                ),
                "data_encrypted": len(
                    [e for e in logs if e.event_type == AuditEventType.ENCRYPTION_USED]
                ),
            },
        }

        return metrics

    def _calculate_security_score(
        self, compliance_report: Dict, audit_report: Dict, security_metrics: Dict
    ) -> float:
        """Calculate overall security score"""
        # Weight different components
        compliance_weight = 0.4
        incident_weight = 0.3
        access_control_weight = 0.2
        pii_protection_weight = 0.1

        # Compliance score
        compliance_score = compliance_report.get("compliance_summary", {}).get("overall_score", 0)

        # Incident score (inverse of incidents)
        total_incidents = security_metrics.get("security_incidents", {}).get("total_incidents", 0)
        # Deduct 5 points per incident
        incident_score = max(0, 100 - (total_incidents * 5))

        # Access control score
        denial_rate = security_metrics.get("authorization", {}).get("denial_rate", 0)
        access_control_score = 100 if denial_rate < 5 else max(0, 100 - (denial_rate - 5) * 2)

        # PII protection score
        pii_detected = security_metrics.get("pii_protection", {}).get("pii_detected", 0)
        pii_score = 100 if pii_detected == 0 else max(0, 100 - (pii_detected * 10))

        # Calculate weighted score
        weighted_score = (
            compliance_score * compliance_weight
            + incident_score * incident_weight
            + access_control_score * access_control_weight
            + pii_score * pii_protection_weight
        )

        return round(weighted_score, 1)

    def _generate_security_recommendations(
        self, compliance_report: Dict, audit_report: Dict, security_metrics: Dict
    ) -> List[str]:
        """Generate security recommendations"""
        recommendations = []

        # Check compliance issues
        critical_issues = compliance_report.get("critical_issues", [])
        if critical_issues:
            recommendations.append(f"Address {len(critical_issues)} critical compliance issue(s)")

        # Check security incidents
        total_incidents = security_metrics.get("security_incidents", {}).get("total_incidents", 0)
        if total_incidents > 10:
            recommendations.append(
                f"Investigate high number of security incidents: {total_incidents}"
            )

        # Check access denial rate
        denial_rate = security_metrics.get("authorization", {}).get("denial_rate", 0)
        if denial_rate > 10:
            recommendations.append(f"Review access controls - high denial rate: {denial_rate:.1f}%")

        # Check failed logins
        failed_logins = security_metrics.get("authentication", {}).get("failed_logins", 0)
        if failed_logins > 50:
            recommendations.append(
                f"Monitor for brute force attacks - {failed_logins} failed logins"
            )

        # Check PII detection
        pii_detected = security_metrics.get("pii_protection", {}).get("pii_detected", 0)
        if pii_detected > 0:
            recommendations.append(f"Review PII handling - {pii_detected} instances detected")

        return recommendations
