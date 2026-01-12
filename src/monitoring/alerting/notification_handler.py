# Notification handler
# src/monitoring/alerting/notification_handler.py
"""
Notification handler for alert delivery through multiple channels
"""

from enum import Enum
from typing import Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import json
import asyncio
import aiohttp

from .alert_rules import Alert, AlertRuleManager, AlertSeverity


class NotificationChannel(Enum):
    """Notification channel types"""

    EMAIL = "email"
    SLACK = "slack"
    TEAMS = "teams"
    SMS = "sms"
    WEBHOOK = "webhook"
    PAGERDUTY = "pagerduty"
    CUSTOM = "custom"


@dataclass
class NotificationTemplate:
    """Notification template for different alert types"""

    template_id: str
    channel: NotificationChannel
    subject_template: str
    body_template: str
    severity_levels: List[AlertSeverity] = field(default_factory=list)
    enabled: bool = True

    def render(self, alert: Alert, context: Optional[Dict[str, Any]] = None) -> tuple[str, str]:
        """Render notification from template"""
        if context is None:
            context = {}

        # Add alert data to context
        alert_context = {
            "alert_id": alert.alert_id,
            "rule_id": alert.rule_id,
            "severity": alert.severity.value,
            "message": alert.message,
            "metric_name": alert.metric_name,
            "current_value": alert.current_value,
            "threshold": alert.threshold,
            "triggered_at": alert.triggered_at.isoformat() + "Z",
            "additional_info": json.dumps(alert.additional_info, indent=2),
        }

        context.update(alert_context)

        # Render subject and body
        subject = self._render_template(self.subject_template, context)
        body = self._render_template(self.body_template, context)

        return subject, body

    def _render_template(self, template: str, context: Dict[str, Any]) -> str:
        """Render a template string with context"""
        result = template
        for key, value in context.items():
            placeholder = f"{{{key}}}"
            result = result.replace(placeholder, str(value))
        return result


@dataclass
class NotificationConfig:
    """Notification configuration"""

    channel: NotificationChannel
    config: Dict[str, Any]
    enabled: bool = True
    retry_attempts: int = 3
    retry_delay_seconds: int = 5


class NotificationHandler:
    """Handles alert notifications through multiple channels"""

    def __init__(self):
        self.channels: Dict[NotificationChannel, NotificationConfig] = {}
        self.templates: Dict[str, NotificationTemplate] = {}
        self.notification_history: List[Dict[str, Any]] = []

        # Load default templates
        self._load_default_templates()

    def _load_default_templates(self):
        """Load default notification templates"""
        default_templates = [
            # Email templates
            NotificationTemplate(
                template_id="email_critical",
                channel=NotificationChannel.EMAIL,
                subject_template="🚨 CRITICAL ALERT: {message}",
                body_template="""Critical Alert Triggered

Alert Details:
- Alert ID: {alert_id}
- Rule: {rule_id}
- Severity: {severity}
- Message: {message}
- Metric: {metric_name}
- Current Value: {current_value}
- Threshold: {threshold}
- Triggered At: {triggered_at}

Additional Information:
{additional_info}

Please investigate immediately.
""",
                severity_levels=[AlertSeverity.CRITICAL],
            ),
            NotificationTemplate(
                template_id="email_warning",
                channel=NotificationChannel.EMAIL,
                subject_template="⚠️ WARNING ALERT: {message}",
                body_template="""Warning Alert Triggered

Alert Details:
- Alert ID: {alert_id}
- Rule: {rule_id}
- Severity: {severity}
- Message: {message}
- Metric: {metric_name}
- Current Value: {current_value}
- Threshold: {threshold}
- Triggered At: {triggered_at}

Additional Information:
{additional_info}

Please review at your earliest convenience.
""",
                severity_levels=[AlertSeverity.WARNING, AlertSeverity.ERROR],
            ),
            # Slack templates
            NotificationTemplate(
                template_id="slack_alert",
                channel=NotificationChannel.SLACK,
                subject_template="",
                body_template="""{{
                    "blocks": [
                        {{
                            "type": "header",
                            "text": {{
                                "type": "plain_text",
                                "text": "{severity.upper()} Alert: {message}"
                            }}
                        }},
                        {{
                            "type": "section",
                            "fields": [
                                {{
                                    "type": "mrkdwn",
                                    "text": "*Alert ID:*\\n{alert_id}"
                                }},
                                {{
                                    "type": "mrkdwn",
                                    "text": "*Metric:*\\n{metric_name}"
                                }},
                                {{
                                    "type": "mrkdwn",
                                    "text": "*Current Value:*\\n{current_value}"
                                }},
                                {{
                                    "type": "mrkdwn",
                                    "text": "*Threshold:*\\n{threshold}"
                                }}
                            ]
                        }},
                        {{
                            "type": "section",
                            "text": {{
                                "type": "mrkdwn",
                                "text": "*Triggered At:* {triggered_at}"
                            }}
                        }}
                    ]
                }}""",
            ),
            # Webhook template
            NotificationTemplate(
                template_id="webhook_json",
                channel=NotificationChannel.WEBHOOK,
                subject_template="",
                body_template="""{{
                    "alert_id": "{alert_id}",
                    "rule_id": "{rule_id}",
                    "severity": "{severity}",
                    "message": "{message}",
                    "metric_name": "{metric_name}",
                    "current_value": {current_value},
                    "threshold": {threshold},
                    "triggered_at": "{triggered_at}",
                    "additional_info": {additional_info}
                }}""",
            ),
        ]

        for template in default_templates:
            self.add_template(template)

    def add_channel(self, channel_config: NotificationConfig):
        """Add a notification channel"""
        self.channels[channel_config.channel] = channel_config
        print(f"Added notification channel: {channel_config.channel.value}")

    def remove_channel(self, channel: NotificationChannel):
        """Remove a notification channel"""
        if channel in self.channels:
            del self.channels[channel]
            print(f"Removed notification channel: {channel.value}")

    def add_template(self, template: NotificationTemplate):
        """Add a notification template"""
        self.templates[template.template_id] = template
        print(f"Added notification template: {template.template_id}")

    def get_template_for_alert(
        self, alert: Alert, channel: NotificationChannel
    ) -> Optional[NotificationTemplate]:
        """Get appropriate template for an alert"""
        # Look for templates for this channel and severity
        matching_templates = [
            template
            for template in self.templates.values()
            if template.channel == channel
            and template.enabled
            and (not template.severity_levels or alert.severity in template.severity_levels)
        ]

        if not matching_templates:
            return None

        # Prefer templates with severity matching
        severity_templates = [t for t in matching_templates if alert.severity in t.severity_levels]

        return severity_templates[0] if severity_templates else matching_templates[0]

    async def send_notification(
        self, alert: Alert, channels: Optional[List[NotificationChannel]] = None
    ):
        """Send notification for an alert"""
        if channels is None:
            # Send to all enabled channels
            channels = [channel for channel, config in self.channels.items() if config.enabled]

        tasks = []
        for channel in channels:
            if channel in self.channels:
                task = asyncio.create_task(self._send_to_channel(alert, channel))
                tasks.append(task)

        if tasks:
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Log results
            for channel, result in zip(channels, results):
                self._log_notification(alert, channel, result)

    async def _send_to_channel(self, alert: Alert, channel: NotificationChannel):
        """Send notification to a specific channel"""
        config = self.channels.get(channel)
        if not config or not config.enabled:
            return {"success": False, "error": "Channel not configured or disabled"}

        # Get template
        template = self.get_template_for_alert(alert, channel)
        if not template:
            return {"success": False, "error": "No template found for alert"}

        # Render notification
        subject, body = template.render(alert)

        # Send with retries
        for attempt in range(config.retry_attempts):
            try:
                if channel == NotificationChannel.EMAIL:
                    result = await self._send_email(config.config, subject, body)
                elif channel == NotificationChannel.SLACK:
                    result = await self._send_slack(config.config, body)
                elif channel == NotificationChannel.WEBHOOK:
                    result = await self._send_webhook(config.config, body)
                elif channel == NotificationChannel.TEAMS:
                    result = await self._send_teams(config.config, body)
                elif channel == NotificationChannel.SMS:
                    result = await self._send_sms(config.config, body)
                elif channel == NotificationChannel.PAGERDUTY:
                    result = await self._send_pagerduty(config.config, alert)
                else:
                    result = {"success": False, "error": f"Unsupported channel: {channel}"}

                if result.get("success", False):
                    return result

                # If failed, wait before retry
                if attempt < config.retry_attempts - 1:
                    await asyncio.sleep(config.retry_delay_seconds)

            except Exception as e:
                result = {"success": False, "error": str(e)}
                if attempt < config.retry_attempts - 1:
                    await asyncio.sleep(config.retry_delay_seconds)

        return result

    async def _send_email(self, config: Dict[str, Any], subject: str, body: str) -> Dict[str, Any]:
        """Send email notification"""
        try:
            # Extract configuration
            smtp_server = config.get("smtp_server")
            smtp_port = config.get("smtp_port", 587)
            username = config.get("username")
            password = config.get("password")
            from_addr = config.get("from_address")
            to_addrs = config.get("to_addresses", [])

            if not all([smtp_server, username, password, from_addr, to_addrs]):
                return {"success": False, "error": "Missing email configuration"}

            # Create message
            msg = MIMEMultipart()
            msg["From"] = from_addr
            msg["To"] = ", ".join(to_addrs)
            msg["Subject"] = subject

            msg.attach(MIMEText(body, "plain"))

            # Send email
            with smtplib.SMTP(smtp_server, smtp_port) as server:
                server.starttls()
                server.login(username, password)
                server.send_message(msg)

            return {"success": True, "message": "Email sent successfully"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_slack(self, config: Dict[str, Any], body: str) -> Dict[str, Any]:
        """Send Slack notification"""
        try:
            webhook_url = config.get("webhook_url")
            if not webhook_url:
                return {"success": False, "error": "Missing Slack webhook URL"}

            # Parse JSON body if it's JSON
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {"text": body}

            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload, timeout=10) as response:
                    if response.status == 200:
                        return {"success": True, "message": "Slack message sent"}
                    else:
                        return {"success": False, "error": f"Slack API error: {response.status}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_webhook(self, config: Dict[str, Any], body: str) -> Dict[str, Any]:
        """Send webhook notification"""
        try:
            webhook_url = config.get("url")
            headers = config.get("headers", {})

            if not webhook_url:
                return {"success": False, "error": "Missing webhook URL"}

            # Parse JSON body if it's JSON
            try:
                payload = json.loads(body)
                content_type = "application/json"
            except json.JSONDecodeError:
                payload = body
                content_type = "text/plain"

            headers["Content-Type"] = content_type

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    webhook_url,
                    json=payload if content_type == "application/json" else None,
                    data=payload if content_type == "text/plain" else None,
                    headers=headers,
                    timeout=10,
                ) as response:
                    if response.status in [200, 201, 202]:
                        return {"success": True, "message": "Webhook sent successfully"}
                    else:
                        return {"success": False, "error": f"Webhook error: {response.status}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_teams(self, config: Dict[str, Any], body: str) -> Dict[str, Any]:
        """Send Microsoft Teams notification"""
        try:
            webhook_url = config.get("webhook_url")
            if not webhook_url:
                return {"success": False, "error": "Missing Teams webhook URL"}

            # Parse JSON body if it's JSON, otherwise create Teams card
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {
                    "@type": "MessageCard",
                    "@context": "http://schema.org/extensions",
                    "themeColor": "0076D7",
                    "summary": "Alert Notification",
                    "sections": [
                        {
                            "activityTitle": "Alert Notification",
                            "activitySubtitle": body,
                            "markdown": True,
                        }
                    ],
                }

            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json=payload, timeout=10) as response:
                    if response.status == 200:
                        return {"success": True, "message": "Teams message sent"}
                    else:
                        return {"success": False, "error": f"Teams API error: {response.status}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_sms(self, config: Dict[str, Any], body: str) -> Dict[str, Any]:
        """Send SMS notification (using Twilio as example)"""
        try:
            # This is a simplified example using Twilio
            # In production, you would use the actual Twilio API
            account_sid = config.get("account_sid")
            auth_token = config.get("auth_token")
            from_number = config.get("from_number")
            to_numbers = config.get("to_numbers", [])

            if not all([account_sid, auth_token, from_number, to_numbers]):
                return {"success": False, "error": "Missing SMS configuration"}

            # For this example, we'll simulate sending
            print(f"[SMS SIMULATION] Sending to {to_numbers}: {body[:50]}...")

            return {"success": True, "message": "SMS sent successfully"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _send_pagerduty(self, config: Dict[str, Any], alert: Alert) -> Dict[str, Any]:
        """Send PagerDuty notification"""
        try:
            routing_key = config.get("routing_key")
            if not routing_key:
                return {"success": False, "error": "Missing PagerDuty routing key"}

            # Map severity to PagerDuty severity
            severity_map = {
                AlertSeverity.CRITICAL: "critical",
                AlertSeverity.ERROR: "error",
                AlertSeverity.WARNING: "warning",
                AlertSeverity.INFO: "info",
            }

            payload = {
                "routing_key": routing_key,
                "event_action": "trigger",
                "payload": {
                    "summary": alert.message,
                    "severity": severity_map.get(alert.severity, "error"),
                    "source": "vectrabank-monitoring",
                    "custom_details": {
                        "alert_id": alert.alert_id,
                        "metric_name": alert.metric_name,
                        "current_value": alert.current_value,
                        "threshold": alert.threshold,
                        **alert.additional_info,
                    },
                },
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                    "https://events.pagerduty.com/v2/enqueue", json=payload, timeout=10
                ) as response:
                    if response.status == 202:
                        return {"success": True, "message": "PagerDuty alert triggered"}
                    else:
                        return {
                            "success": False,
                            "error": f"PagerDuty API error: {response.status}",
                        }

        except Exception as e:
            return {"success": False, "error": str(e)}

    def _log_notification(self, alert: Alert, channel: NotificationChannel, result: Any):
        """Log notification attempt"""
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "alert_id": alert.alert_id,
            "channel": channel.value,
            "success": False,
            "error": None,
        }

        if isinstance(result, dict):
            log_entry["success"] = result.get("success", False)
            log_entry["error"] = result.get("error")
        elif isinstance(result, Exception):
            log_entry["error"] = str(result)

        self.notification_history.append(log_entry)

        # Keep only last 1000 entries
        if len(self.notification_history) > 1000:
            self.notification_history = self.notification_history[-1000:]

    def get_notification_history(
        self,
        alert_id: Optional[str] = None,
        channel: Optional[NotificationChannel] = None,
        success_only: bool = False,
    ) -> List[Dict[str, Any]]:
        """Get notification history with filters"""
        filtered = self.notification_history

        if alert_id:
            filtered = [entry for entry in filtered if entry["alert_id"] == alert_id]

        if channel:
            filtered = [entry for entry in filtered if entry["channel"] == channel.value]

        if success_only:
            filtered = [entry for entry in filtered if entry["success"]]

        return sorted(filtered, key=lambda x: x["timestamp"], reverse=True)

    def get_notification_stats(self) -> Dict[str, Any]:
        """Get notification statistics"""
        if not self.notification_history:
            return {"total": 0}

        total = len(self.notification_history)
        successful = len([entry for entry in self.notification_history if entry["success"]])

        # Group by channel
        by_channel = {}
        for entry in self.notification_history:
            channel = entry["channel"]
            if channel not in by_channel:
                by_channel[channel] = {"total": 0, "successful": 0}

            by_channel[channel]["total"] += 1
            if entry["success"]:
                by_channel[channel]["successful"] += 1

        # Calculate success rates
        channel_stats = {}
        for channel, counts in by_channel.items():
            success_rate = (
                (counts["successful"] / counts["total"]) * 100 if counts["total"] > 0 else 0
            )
            channel_stats[channel] = {
                "total": counts["total"],
                "successful": counts["successful"],
                "success_rate": success_rate,
            }

        return {
            "total_notifications": total,
            "successful_notifications": successful,
            "success_rate": (successful / total) * 100 if total > 0 else 0,
            "channel_statistics": channel_stats,
            "recent_failures": self._get_recent_failures(),
        }

    def _get_recent_failures(self) -> List[Dict[str, Any]]:
        """Get recent notification failures"""
        failures = [
            entry
            for entry in self.notification_history[-100:]  # Last 100 entries
            if not entry.get("success", True)
        ]

        # Group by error type
        error_counts = {}
        for entry in failures:
            error = entry.get("error", "Unknown error")
            error_counts[error] = error_counts.get(error, 0) + 1

        return [
            {"error": error, "count": count}
            for error, count in sorted(error_counts.items(), key=lambda x: x[1], reverse=True)[
                :10
            ]  # Top 10 errors
        ]


class AlertEscalationPolicy:
    """Escalation policy for alerts"""

    def __init__(
        self,
        policy_id: str,
        name: str,
        description: str,
        escalation_steps: List[Dict[str, Any]],
        enabled: bool = True,
    ):
        self.policy_id = policy_id
        self.name = name
        self.description = description
        self.escalation_steps = escalation_steps
        self.enabled = enabled

    def get_next_step(
        self, alert: Alert, current_step: int = 0, time_in_current_step_minutes: float = 0
    ) -> Optional[Dict[str, Any]]:
        """Get next escalation step based on time and severity"""
        if not self.enabled or current_step >= len(self.escalation_steps):
            return None

        current_step_config = self.escalation_steps[current_step]

        # Check if we should escalate based on time
        escalation_time = current_step_config.get("escalate_after_minutes", 30)
        if time_in_current_step_minutes >= escalation_time:
            return (
                self.escalation_steps[current_step + 1]
                if current_step + 1 < len(self.escalation_steps)
                else None
            )

        # Check if we should escalate based on severity
        min_severity = current_step_config.get("min_severity")
        if min_severity:
            severity_order = ["info", "warning", "error", "critical"]
            current_severity_idx = severity_order.index(alert.severity.value)
            min_severity_idx = severity_order.index(min_severity)

            if current_severity_idx >= min_severity_idx:
                return (
                    self.escalation_steps[current_step + 1]
                    if current_step + 1 < len(self.escalation_steps)
                    else None
                )

        return None


class AlertManager:
    """Main alert manager coordinating rules and notifications"""

    def __init__(self):
        self.rule_manager = AlertRuleManager()
        self.notification_handler = NotificationHandler()
        self.escalation_policies: Dict[str, AlertEscalationPolicy] = {}

        # Track alert escalations
        self.alert_escalations: Dict[str, Dict[str, Any]] = {}

    def add_escalation_policy(self, policy: AlertEscalationPolicy):
        """Add an escalation policy"""
        self.escalation_policies[policy.policy_id] = policy

    def process_metric(self, metric_name: str, value: float):
        """Process a metric value through alert rules"""
        # Record metric for evaluation
        self.rule_manager.record_metric(metric_name, value)

    async def trigger_alert(self, alert: Alert, escalate: bool = True):
        """Trigger a new alert and send notifications"""
        # Send initial notifications
        await self.notification_handler.send_notification(alert)

        # Initialize escalation if needed
        if escalate:
            self.alert_escalations[alert.alert_id] = {
                "alert": alert,
                "policy_id": self._determine_policy(alert),
                "current_step": 0,
                "step_start_time": datetime.now(timezone.utc),
                "notified_steps": [0],
            }

    def _determine_policy(self, alert: Alert) -> Optional[str]:
        """Determine which escalation policy to use for an alert"""
        # Default policy based on severity
        severity_policies = {
            AlertSeverity.CRITICAL: "critical_policy",
            AlertSeverity.ERROR: "error_policy",
            AlertSeverity.WARNING: "warning_policy",
            AlertSeverity.INFO: "info_policy",
        }

        return severity_policies.get(alert.severity)

    async def process_escalations(self):
        """Process alert escalations"""
        current_time = datetime.now(timezone.utc)

        for alert_id, escalation_data in list(self.alert_escalations.items()):
            alert = escalation_data["alert"]
            policy_id = escalation_data["policy_id"]
            current_step = escalation_data["current_step"]

            if policy_id not in self.escalation_policies:
                continue

            policy = self.escalation_policies[policy_id]

            # Calculate time in current step
            step_start = escalation_data["step_start_time"]
            time_in_step = (current_time - step_start).total_seconds() / 60

            # Check if we should escalate
            next_step = policy.get_next_step(alert, current_step, time_in_step)

            if next_step and current_step + 1 not in escalation_data["notified_steps"]:
                # Escalate to next step
                escalation_data["current_step"] = current_step + 1
                escalation_data["step_start_time"] = current_time
                escalation_data["notified_steps"].append(current_step + 1)

                # Send notifications for new step
                await self._notify_escalation_step(alert, next_step)

    async def _notify_escalation_step(self, alert: Alert, step_config: Dict[str, Any]):
        """Send notifications for an escalation step"""
        # Override channels for this step
        channels_config = step_config.get("notification_channels", {})

        # Convert to NotificationChannel objects
        channels = []
        for channel_str in channels_config.get("channels", []):
            try:
                channel = NotificationChannel(channel_str)
                channels.append(channel)
            except ValueError:
                continue

        if channels:
            await self.notification_handler.send_notification(alert, channels)

    def resolve_alert(self, alert_id: str):
        """Resolve an alert"""
        self.rule_manager.resolve_alert(alert_id)

        # Remove from escalations
        if alert_id in self.alert_escalations:
            del self.alert_escalations[alert_id]

    def get_status(self) -> Dict[str, Any]:
        """Get alert manager status"""
        rule_stats = self.rule_manager.get_alert_statistics()
        notification_stats = self.notification_handler.get_notification_stats()

        return {
            "rules": {
                "total": len(self.rule_manager.get_all_rules()),
                "enabled": len([r for r in self.rule_manager.get_all_rules() if r.enabled]),
            },
            "alerts": rule_stats,
            "notifications": notification_stats,
            "escalations": {
                "active": len(self.alert_escalations),
                "policies": len(self.escalation_policies),
            },
            "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        }
