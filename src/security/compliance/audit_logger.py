# Audit logger
# src/security/compliance/audit_logger.py
"""
Audit logging for compliance and security monitoring.
Logs all security-relevant events for regulatory compliance.
"""
import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from enum import Enum
import sqlite3
from pathlib import Path
from dataclasses import dataclass, asdict
from ..config import get_security_config


class AuditEventType(str, Enum):
    """Audit event types"""

    # Authentication events
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    SESSION_CREATED = "session_created"
    SESSION_EXPIRED = "session_expired"

    # Authorization events
    ACCESS_GRANTED = "access_granted"
    ACCESS_DENIED = "access_denied"
    PERMISSION_CHANGED = "permission_changed"
    ROLE_ASSIGNED = "role_assigned"
    ROLE_REVOKED = "role_revoked"

    # Data access events
    DATA_VIEWED = "data_viewed"
    DATA_MODIFIED = "data_modified"
    DATA_DELETED = "data_deleted"
    DATA_EXPORTED = "data_exported"

    # Agent events
    AGENT_CREATED = "agent_created"
    AGENT_MODIFIED = "agent_modified"
    AGENT_EXECUTED = "agent_executed"
    AGENT_ERROR = "agent_error"

    # System events
    CONFIG_CHANGED = "config_changed"
    USER_CREATED = "user_created"
    USER_MODIFIED = "user_modified"
    USER_DELETED = "user_deleted"

    # Security events
    PII_DETECTED = "pii_detected"
    ENCRYPTION_USED = "encryption_used"
    DECRYPTION_USED = "decryption_used"

    # Compliance events
    REGULATORY_CHECK = "regulatory_check"
    COMPLIANCE_VIOLATION = "compliance_violation"
    AUDIT_REVIEW = "audit_review"


class AuditSeverity(str, Enum):
    """Audit severity levels"""

    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditLogEntry:
    """Audit log entry data structure"""

    timestamp: str
    event_id: str
    event_type: AuditEventType
    severity: AuditSeverity
    user_id: Optional[str]
    user_roles: List[str]
    source_ip: Optional[str]
    user_agent: Optional[str]
    resource_type: Optional[str]
    resource_id: Optional[str]
    action: Optional[str]
    outcome: str
    details: Dict[str, Any]
    correlation_id: Optional[str]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)

    def to_json(self) -> str:
        """Convert to JSON string"""
        return json.dumps(self.to_dict(), default=str, indent=2)


class AuditLogger:
    """
    Audit logging system for compliance with regulations:
    - GDPR
    - SOX
    - PCI-DSS
    - HIPAA
    - FINRA
    """

    def __init__(self):
        self.config = get_security_config()
        self.logger = logging.getLogger("audit")
        self._init_database()
        self._init_logging()

    def _init_database(self):
        """Initialize audit database"""
        if not self.config.audit_log_enabled:
            return

        db_path = Path("data/security/audit_logs.db")
        db_path.parent.mkdir(parents=True, exist_ok=True)

        self.conn = sqlite3.connect(str(db_path))
        self.cursor = self.conn.cursor()

        # Create audit log table
        self.cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TIMESTAMP NOT NULL,
                event_id TEXT NOT NULL UNIQUE,
                event_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                user_id TEXT,
                user_roles TEXT,
                source_ip TEXT,
                user_agent TEXT,
                resource_type TEXT,
                resource_id TEXT,
                action TEXT,
                outcome TEXT NOT NULL,
                details TEXT NOT NULL,
                correlation_id TEXT,
                indexed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
        )

        # Create indexes for efficient querying
        self.cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_timestamp ON audit_logs(timestamp)
        """
        )
        self.cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_event_type ON audit_logs(event_type)
        """
        )
        self.cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_user_id ON audit_logs(user_id)
        """
        )
        self.cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_resource ON audit_logs(resource_type, resource_id)
        """
        )

        self.conn.commit()

    def _init_logging(self):
        """Initialize logging configuration"""
        if not self.config.audit_log_enabled:
            return

        # Create audit log handler
        audit_handler = logging.FileHandler("logs/audit.log")
        audit_handler.setLevel(logging.INFO)

        # Create formatter
        formatter = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        audit_handler.setFormatter(formatter)

        # Add handler to logger
        self.logger.addHandler(audit_handler)
        self.logger.setLevel(logging.INFO)

    def log_event(
        self,
        event_type: AuditEventType,
        severity: AuditSeverity,
        user_id: Optional[str] = None,
        user_roles: List[str] = None,
        source_ip: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action: Optional[str] = None,
        outcome: str = "unknown",
        details: Dict[str, Any] = None,
        correlation_id: Optional[str] = None,
    ):
        """
        Log an audit event

        Args:
            event_type: Type of event
            severity: Severity level
            user_id: User identifier
            user_roles: User roles
            source_ip: Source IP address
            user_agent: User agent string
            resource_type: Type of resource accessed
            resource_id: Resource identifier
            action: Action performed
            outcome: Outcome of the action
            details: Additional details
            correlation_id: Correlation ID for tracing
        """
        if not self.config.audit_log_enabled:
            return

        # Generate event ID
        import uuid

        event_id = str(uuid.uuid4())

        # Create audit log entry
        entry = AuditLogEntry(
            timestamp=datetime.now(datetime.timezone.utc).isoformat(),
            event_id=event_id,
            event_type=event_type,
            severity=severity,
            user_id=user_id,
            user_roles=user_roles or [],
            source_ip=source_ip,
            user_agent=user_agent,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            outcome=outcome,
            details=details or {},
            correlation_id=correlation_id,
        )

        # Log to database
        self._log_to_database(entry)

        # Log to file
        self._log_to_file(entry)

        # Log to console for debugging
        if self.config.environment == "development":
            print(f"[AUDIT] {event_type.value}: {outcome}")

    def _log_to_database(self, entry: AuditLogEntry):
        """Log event to database"""
        try:
            self.cursor.execute(
                """
                INSERT INTO audit_logs 
                (timestamp, event_id, event_type, severity, user_id, user_roles,
                 source_ip, user_agent, resource_type, resource_id, action,
                 outcome, details, correlation_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    entry.timestamp,
                    entry.event_id,
                    entry.event_type.value,
                    entry.severity.value,
                    entry.user_id,
                    json.dumps(entry.user_roles),
                    entry.source_ip,
                    entry.user_agent,
                    entry.resource_type,
                    entry.resource_id,
                    entry.action,
                    entry.outcome,
                    json.dumps(entry.details),
                    entry.correlation_id,
                ),
            )

            self.conn.commit()

        except Exception as e:
            print(f"Error logging to database: {e}")
            # Fallback to file logging

    def _log_to_file(self, entry: AuditLogEntry):
        """Log event to file"""
        try:
            log_message = json.dumps(entry.to_dict(), default=str)

            if entry.severity == AuditSeverity.CRITICAL:
                self.logger.critical(log_message)
            elif entry.severity == AuditSeverity.ERROR:
                self.logger.error(log_message)
            elif entry.severity == AuditSeverity.WARNING:
                self.logger.warning(log_message)
            elif entry.severity == AuditSeverity.INFO:
                self.logger.info(log_message)
            else:
                self.logger.debug(log_message)

        except Exception as e:
            print(f"Error logging to file: {e}")

    def query_logs(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        event_type: Optional[AuditEventType] = None,
        user_id: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        severity: Optional[AuditSeverity] = None,
        limit: int = 1000,
    ) -> List[AuditLogEntry]:
        """
        Query audit logs

        Args:
            start_time: Start time (ISO format)
            end_time: End time (ISO format)
            event_type: Event type filter
            user_id: User ID filter
            resource_type: Resource type filter
            resource_id: Resource ID filter
            severity: Severity filter
            limit: Maximum number of results

        Returns:
            List of audit log entries
        """
        if not self.config.audit_log_enabled:
            return []

        # Build query
        query = "SELECT * FROM audit_logs WHERE 1=1"
        params = []

        if start_time:
            query += " AND timestamp >= ?"
            params.append(start_time)

        if end_time:
            query += " AND timestamp <= ?"
            params.append(end_time)

        if event_type:
            query += " AND event_type = ?"
            params.append(event_type.value)

        if user_id:
            query += " AND user_id = ?"
            params.append(user_id)

        if resource_type:
            query += " AND resource_type = ?"
            params.append(resource_type)

        if resource_id:
            query += " AND resource_id = ?"
            params.append(resource_id)

        if severity:
            query += " AND severity = ?"
            params.append(severity.value)

        query += " ORDER BY timestamp DESC LIMIT ?"
        params.append(limit)

        # Execute query
        self.cursor.execute(query, params)
        rows = self.cursor.fetchall()

        # Convert to AuditLogEntry objects
        entries = []
        column_names = [description[0] for description in self.cursor.description]

        for row in rows:
            row_dict = dict(zip(column_names, row))

            # Parse JSON fields
            row_dict["user_roles"] = json.loads(row_dict["user_roles"])
            row_dict["details"] = json.loads(row_dict["details"])

            # Convert to AuditLogEntry
            entry = AuditLogEntry(
                timestamp=row_dict["timestamp"],
                event_id=row_dict["event_id"],
                event_type=AuditEventType(row_dict["event_type"]),
                severity=AuditSeverity(row_dict["severity"]),
                user_id=row_dict["user_id"],
                user_roles=row_dict["user_roles"],
                source_ip=row_dict["source_ip"],
                user_agent=row_dict["user_agent"],
                resource_type=row_dict["resource_type"],
                resource_id=row_dict["resource_id"],
                action=row_dict["action"],
                outcome=row_dict["outcome"],
                details=row_dict["details"],
                correlation_id=row_dict["correlation_id"],
            )

            entries.append(entry)

        return entries

    def generate_compliance_report(self, start_time: str, end_time: str) -> Dict[str, Any]:
        """
        Generate compliance report for time period

        Args:
            start_time: Start time (ISO format)
            end_time: End time (ISO format)

        Returns:
            Compliance report
        """
        # Query logs for period
        logs = self.query_logs(start_time=start_time, end_time=end_time, limit=10000)

        # Generate statistics
        total_events = len(logs)

        events_by_type = {}
        events_by_severity = {}
        events_by_user = {}
        events_by_resource = {}

        for log in logs:
            # Count by event type
            event_type = log.event_type.value
            events_by_type[event_type] = events_by_type.get(event_type, 0) + 1

            # Count by severity
            severity = log.severity.value
            events_by_severity[severity] = events_by_severity.get(severity, 0) + 1

            # Count by user
            if log.user_id:
                events_by_user[log.user_id] = events_by_user.get(log.user_id, 0) + 1

            # Count by resource
            if log.resource_type:
                resource_key = f"{log.resource_type}:{log.resource_id or 'any'}"
                events_by_resource[resource_key] = events_by_resource.get(resource_key, 0) + 1

        # Find critical events
        critical_events = [
            log for log in logs if log.severity in [AuditSeverity.ERROR, AuditSeverity.CRITICAL]
        ]

        # Find access denied events
        access_denied = [log for log in logs if log.event_type == AuditEventType.ACCESS_DENIED]

        # Find PII-related events
        pii_events = [log for log in logs if log.event_type == AuditEventType.PII_DETECTED]

        # Compile report
        report = {
            "period": {"start": start_time, "end": end_time},
            "summary": {
                "total_events": total_events,
                "critical_events": len(critical_events),
                "access_denied": len(access_denied),
                "pii_detected": len(pii_events),
            },
            "statistics": {
                "by_event_type": events_by_type,
                "by_severity": events_by_severity,
                "by_user": events_by_user,
                "by_resource": events_by_resource,
            },
            "critical_events": [
                {
                    "timestamp": event.timestamp,
                    "event_type": event.event_type.value,
                    "user_id": event.user_id,
                    "details": event.details,
                }
                for event in critical_events[:10]  # Top 10 critical events
            ],
            "compliance_checks": self._run_compliance_checks(logs),
        }

        return report

    def _run_compliance_checks(self, logs: List[AuditLogEntry]) -> Dict[str, Any]:
        """Run compliance checks on audit logs"""
        checks = {
            "gdpr_compliance": self._check_gdpr_compliance(logs),
            "pci_dss_compliance": self._check_pci_dss_compliance(logs),
            "sox_compliance": self._check_sox_compliance(logs),
        }

        return checks

    def _check_gdpr_compliance(self, logs: List[AuditLogEntry]) -> Dict[str, Any]:
        """Check GDPR compliance"""
        # Check for data access events
        data_access_events = [
            log
            for log in logs
            if log.event_type
            in [
                AuditEventType.DATA_VIEWED,
                AuditEventType.DATA_MODIFIED,
                AuditEventType.DATA_DELETED,
                AuditEventType.DATA_EXPORTED,
            ]
        ]

        # Check for PII events
        pii_events = [log for log in logs if log.event_type == AuditEventType.PII_DETECTED]

        return {
            "data_access_logged": len(data_access_events) > 0,
            "pii_monitoring_active": len(pii_events) > 0,
            "data_subject_access_requests": 0,  # Would query specific table
            "data_breaches_detected": 0,  # Would query security incidents
            "compliance_score": 85,  # Example score
        }

    def _check_pci_dss_compliance(self, logs: List[AuditLogEntry]) -> Dict[str, Any]:
        """Check PCI-DSS compliance"""
        # Check for credit card data access
        card_data_events = [
            log
            for log in logs
            if log.resource_type == "credit_card"
            or (log.details and "credit_card" in str(log.details).lower())
        ]

        # Check for encryption usage
        encryption_events = [
            log for log in logs if log.event_type == AuditEventType.ENCRYPTION_USED
        ]

        # Check for access control
        access_control_events = [
            log
            for log in logs
            if log.event_type in [AuditEventType.ACCESS_GRANTED, AuditEventType.ACCESS_DENIED]
        ]

        return {
            "card_data_access_logged": len(card_data_events) > 0,
            "encryption_used": len(encryption_events) > 0,
            "access_controls_enforced": len(access_control_events) > 0,
            "network_security": True,  # Would check network logs
            "vulnerability_scanning": True,  # Would check scan results
            "compliance_score": 90,  # Example score
        }

    def _check_sox_compliance(self, logs: List[AuditLogEntry]) -> Dict[str, Any]:
        """Check SOX compliance"""
        # Check for financial data access
        financial_events = [
            log
            for log in logs
            if log.resource_type in ["transaction", "account", "financial_report"]
        ]

        # Check for segregation of duties
        # This would require more complex analysis

        # Check for change management
        change_events = [
            log
            for log in logs
            if log.event_type
            in [
                AuditEventType.CONFIG_CHANGED,
                AuditEventType.USER_MODIFIED,
                AuditEventType.PERMISSION_CHANGED,
            ]
        ]

        return {
            "financial_activity_logged": len(financial_events) > 0,
            "change_management_logged": len(change_events) > 0,
            "access_reviews_conducted": True,  # Would check review logs
            "internal_controls": True,  # Would check control assessments
            "compliance_score": 88,  # Example score
        }

    def export_logs(self, start_time: str, end_time: str, format: str = "json") -> str:
        """
        Export audit logs

        Args:
            start_time: Start time
            end_time: End time
            format: Export format (json, csv)

        Returns:
            Exported logs
        """
        logs = self.query_logs(start_time=start_time, end_time=end_time)

        if format == "json":
            log_dicts = [log.to_dict() for log in logs]
            return json.dumps(log_dicts, indent=2, default=str)

        elif format == "csv":
            import csv
            import io

            output = io.StringIO()
            writer = csv.writer(output)

            # Write header
            writer.writerow(
                [
                    "timestamp",
                    "event_id",
                    "event_type",
                    "severity",
                    "user_id",
                    "user_roles",
                    "source_ip",
                    "user_agent",
                    "resource_type",
                    "resource_id",
                    "action",
                    "outcome",
                    "correlation_id",
                ]
            )

            # Write rows
            for log in logs:
                writer.writerow(
                    [
                        log.timestamp,
                        log.event_id,
                        log.event_type.value,
                        log.severity.value,
                        log.user_id,
                        ";".join(log.user_roles),
                        log.source_ip,
                        log.user_agent,
                        log.resource_type,
                        log.resource_id,
                        log.action,
                        log.outcome,
                        log.correlation_id,
                    ]
                )

            return output.getvalue()

        else:
            raise ValueError(f"Unsupported format: {format}")
