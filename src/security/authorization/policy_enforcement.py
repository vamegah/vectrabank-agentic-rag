# Policy enforcement
# src/security/authorization/policy_enforcement.py
"""
Policy enforcement point for attribute-based access control.
Provides fine-grained authorization decisions.
"""
from typing import Dict, Any, List, Optional, Callable
from enum import Enum
import json
import re
from datetime import datetime, timezone
import logging
from .rbac import RoleBasedAccessControl, Permission, Role, AuthorizationError
from ..config import SecurityPolicy, get_security_config


class PolicyEffect(str, Enum):
    """Policy effect types"""

    ALLOW = "allow"
    DENY = "deny"


class PolicyCondition:
    """Policy condition evaluator"""

    def __init__(self, condition_def: Dict[str, Any]):
        self.condition_def = condition_def
        self.logger = logging.getLogger(__name__)

    def evaluate(self, context: Dict[str, Any]) -> bool:
        """
        Evaluate condition against context

        Args:
            context: Evaluation context

        Returns:
            True if condition is satisfied
        """
        try:
            for field, condition in self.condition_def.items():
                if field == "and":
                    # All sub-conditions must be true
                    sub_conditions = [PolicyCondition(c) for c in condition]
                    if not all(c.evaluate(context) for c in sub_conditions):
                        return False

                elif field == "or":
                    # At least one sub-condition must be true
                    sub_conditions = [PolicyCondition(c) for c in condition]
                    if not any(c.evaluate(context) for c in sub_conditions):
                        return False

                elif field == "not":
                    # Negate the condition
                    sub_condition = PolicyCondition(condition)
                    if sub_condition.evaluate(context):
                        return False

                else:
                    # Field-based condition
                    if not self._evaluate_field_condition(field, condition, context):
                        return False

            return True

        except Exception as e:
            self.logger.error(f"Error evaluating condition: {e}")
            return False

    def _evaluate_field_condition(
        self, field: str, condition: Any, context: Dict[str, Any]
    ) -> bool:
        """Evaluate field-specific condition"""
        value = context.get(field)

        if isinstance(condition, dict):
            # Complex condition with operator
            for op, expected in condition.items():
                if op == "eq":
                    return value == expected
                elif op == "neq":
                    return value != expected
                elif op == "in":
                    return value in expected
                elif op == "not_in":
                    return value not in expected
                elif op == "regex":
                    return bool(re.match(expected, str(value)))
                elif op == "gt":
                    return value > expected
                elif op == "gte":
                    return value >= expected
                elif op == "lt":
                    return value < expected
                elif op == "lte":
                    return value <= expected
                elif op == "contains":
                    return expected in value
                else:
                    self.logger.warning(f"Unknown operator: {op}")
                    return False
        else:
            # Simple equality check
            return value == condition


class AccessPolicy:
    """Access policy definition"""

    def __init__(
        self,
        name: str,
        effect: PolicyEffect,
        actions: List[str],
        resources: List[str],
        conditions: Optional[Dict] = None,
        description: str = "",
    ):
        self.name = name
        self.effect = effect
        self.actions = actions
        self.resources = resources
        self.conditions = conditions or {}
        self.description = description
        self.condition_evaluator = PolicyCondition(self.conditions)

    def matches(self, action: str, resource: str) -> bool:
        """
        Check if policy matches the requested action and resource

        Args:
            action: Action to perform
            resource: Resource to access

        Returns:
            True if policy matches
        """
        # Check action match
        action_matches = any(
            re.match(action_pattern.replace("*", ".*"), action) for action_pattern in self.actions
        )

        if not action_matches:
            return False

        # Check resource match
        resource_matches = any(
            re.match(resource_pattern.replace("*", ".*"), resource)
            for resource_pattern in self.resources
        )

        return resource_matches

    def evaluate(self, context: Dict[str, Any]) -> bool:
        """
        Evaluate policy with context

        Args:
            context: Evaluation context

        Returns:
            True if policy conditions are satisfied
        """
        if not self.conditions:
            return True

        return self.condition_evaluator.evaluate(context)


class PolicyEnforcementPoint:
    """
    Policy Enforcement Point (PEP) for attribute-based access control

    Implements the following policies:
    1. Time-based access (e.g., business hours only)
    2. Location-based access (e.g., from corporate network)
    3. Resource ownership (e.g., customers can only access their own accounts)
    4. Transaction limits (e.g., maximum transfer amount)
    5. Multi-factor authentication requirements
    """

    def __init__(self, rbac: RoleBasedAccessControl):
        self.rbac = rbac
        self.config = get_security_config()
        self.policy = SecurityPolicy()
        self.logger = logging.getLogger(__name__)

        # Load policies
        self.policies = self._load_policies()

        # Policy cache for performance
        self.policy_cache: Dict[str, AccessPolicy] = {}

    def _load_policies(self) -> List[AccessPolicy]:
        """Load access policies"""
        policies = [
            # Customer can only access their own accounts
            AccessPolicy(
                name="customer_own_account_access",
                effect=PolicyEffect.ALLOW,
                actions=["read:*", "write:*"],
                resources=["accounts/*", "transactions/*"],
                conditions={
                    "and": [
                        {"user_role": {"in": ["customer"]}},
                        {"resource_owner": {"eq": "${user_id}"}},
                    ]
                },
                description="Customers can only access their own accounts",
            ),
            # Customer service can access customer accounts during business hours
            AccessPolicy(
                name="customer_service_business_hours",
                effect=PolicyEffect.ALLOW,
                actions=["read:*", "write:assist"],
                resources=["accounts/*", "customers/*"],
                conditions={
                    "and": [
                        {"user_role": {"in": ["customer_service"]}},
                        {
                            "access_time": {
                                "gte": "09:00",
                                "lte": "17:00",
                                "timezone": "America/New_York",
                            }
                        },
                    ]
                },
                description="Customer service access during business hours",
            ),
            # Fraud analysts can access all transactions
            AccessPolicy(
                name="fraud_analyst_full_access",
                effect=PolicyEffect.ALLOW,
                actions=["read:*", "write:*"],
                resources=["transactions/*", "accounts/*", "audit_logs/*"],
                conditions={"user_role": {"eq": "fraud_analyst"}},
                description="Fraud analysts have full transaction access",
            ),
            # High-value transactions require manager approval
            AccessPolicy(
                name="high_value_transaction_approval",
                effect=PolicyEffect.DENY,
                actions=["write:transfer"],
                resources=["transactions/*"],
                conditions={
                    "and": [
                        {"transaction_amount": {"gte": 10000}},
                        {"has_manager_approval": {"eq": False}},
                    ]
                },
                description="High-value transfers require manager approval",
            ),
            # Sensitive operations require MFA
            AccessPolicy(
                name="sensitive_operations_mfa",
                effect=PolicyEffect.DENY,
                actions=["write:sensitive_operation"],
                resources=["*"],
                conditions={
                    "and": [{"is_sensitive_operation": {"eq": True}}, {"has_mfa": {"eq": False}}]
                },
                description="Sensitive operations require multi-factor authentication",
            ),
        ]

        return policies

    def enforce(
        self, user_id: str, action: str, resource: str, context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Enforce access policies

        Args:
            user_id: User identifier
            action: Action to perform
            resource: Resource to access
            context: Additional context for policy evaluation

        Returns:
            True if access is granted
        """
        # Build evaluation context
        evaluation_context = self._build_evaluation_context(
            user_id, action, resource, context or {}
        )

        # Get applicable policies
        applicable_policies = [
            policy for policy in self.policies if policy.matches(action, resource)
        ]

        # Evaluate each policy
        deny_policies = []
        allow_policies = []

        for policy in applicable_policies:
            if policy.evaluate(evaluation_context):
                if policy.effect == PolicyEffect.ALLOW:
                    allow_policies.append(policy)
                else:
                    deny_policies.append(policy)

        # Decision logic: DENY takes precedence over ALLOW
        if deny_policies:
            self.logger.warning(
                f"Access denied for user {user_id} to {resource} "
                f"due to policies: {[p.name for p in deny_policies]}"
            )
            return False

        if allow_policies:
            self.logger.info(
                f"Access granted for user {user_id} to {resource} "
                f"based on policies: {[p.name for p in allow_policies]}"
            )
            return True

        # Default deny if no policies apply
        self.logger.warning(
            f"Access denied for user {user_id} to {resource} " f"(no applicable policies found)"
        )
        return False

    def _build_evaluation_context(
        self, user_id: str, action: str, resource: str, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Build context for policy evaluation

        Args:
            user_id: User identifier
            action: Action to perform
            resource: Resource to access
            context: Additional context

        Returns:
            Evaluation context
        """
        # Get user roles
        user_roles = self.rbac.get_user_roles(user_id)
        user_role_names = [role.value for role in user_roles]

        # Base context
        evaluation_context = {
            "user_id": user_id,
            "user_roles": user_role_names,
            "action": action,
            "resource": resource,
            "access_time": datetime.now(timezone.utc).isoformat(),
            "access_hour": datetime.now(timezone.utc).hour,
            "access_day": datetime.now(timezone.utc).strftime("%A"),
            **context,
        }

        # Extract resource owner if possible
        if resource.startswith("accounts/"):
            # Assuming format: accounts/{account_id}
            parts = resource.split("/")
            if len(parts) >= 2:
                account_id = parts[1]
                # In production, this would query the database
                # For now, we'll use a simple heuristic
                if account_id.startswith("cust_"):
                    evaluation_context["resource_owner"] = account_id.split("_")[1]

        return evaluation_context

    def add_policy(self, policy: AccessPolicy) -> bool:
        """
        Add a new access policy

        Args:
            policy: Access policy to add

        Returns:
            True if successful
        """
        self.policies.append(policy)
        self.logger.info(f"Added policy: {policy.name}")
        return True

    def remove_policy(self, policy_name: str) -> bool:
        """
        Remove an access policy

        Args:
            policy_name: Name of policy to remove

        Returns:
            True if successful
        """
        initial_count = len(self.policies)
        self.policies = [p for p in self.policies if p.name != policy_name]

        removed = len(self.policies) < initial_count
        if removed:
            self.logger.info(f"Removed policy: {policy_name}")

        return removed

    def validate_transaction(
        self, user_id: str, transaction_type: str, amount: float, context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Validate transaction against policies

        Args:
            user_id: User identifier
            transaction_type: Type of transaction
            amount: Transaction amount
            context: Transaction context

        Returns:
            Validation result
        """
        validation_result = {
            "is_valid": True,
            "required_approvals": [],
            "restrictions": [],
            "warnings": [],
        }

        # Check amount limits
        user_roles = self.rbac.get_user_roles(user_id)

        # Define role-based limits
        limits = {
            Role.CUSTOMER: 5000.00,
            Role.CUSTOMER_SERVICE: 25000.00,
            Role.FRAUD_ANALYST: 100000.00,
            Role.ADMIN: float("inf"),
        }

        user_limit = min(limits.get(role, 0) for role in user_roles)

        if amount > user_limit:
            validation_result["is_valid"] = False
            validation_result["restrictions"].append(
                f"Amount exceeds limit for user role(s). " f"Max allowed: ${user_limit:,.2f}"
            )

        # Check for suspicious patterns
        if self._is_suspicious_pattern(transaction_type, amount, context):
            validation_result["required_approvals"].append("fraud_analyst_approval")
            validation_result["warnings"].append(
                "Transaction flagged for review by fraud detection system"
            )

        # Check time-based restrictions
        current_hour = datetime.now(timezone.utc).hour
        if current_hour < 6 or current_hour > 22:  # Outside 6 AM - 10 PM UTC
            if amount > 1000:
                validation_result["required_approvals"].append("manager_approval")
                validation_result["warnings"].append(
                    "Large transaction outside normal business hours"
                )

        return validation_result

    def _is_suspicious_pattern(
        self, transaction_type: str, amount: float, context: Dict[str, Any]
    ) -> bool:
        """
        Detect suspicious transaction patterns

        Args:
            transaction_type: Type of transaction
            amount: Transaction amount
            context: Transaction context

        Returns:
            True if pattern is suspicious
        """
        # Example suspicious patterns
        suspicious_patterns = [
            # Multiple rapid transactions
            lambda ctx: ctx.get("recent_transaction_count", 0) > 5,
            # Unusual amount
            lambda ctx: amount > 10000 and transaction_type == "transfer",
            # Unusual location
            lambda ctx: ctx.get("user_location") != ctx.get("transaction_location"),
            # Unusual time
            lambda ctx: ctx.get("transaction_hour") in [2, 3, 4],  # 2-4 AM
        ]

        # Check each pattern
        for pattern_check in suspicious_patterns:
            if pattern_check(context):
                return True

        return False


class AuthorizationManager:
    """Unified authorization manager"""

    def __init__(self):
        self.rbac = RoleBasedAccessControl()
        self.policy_enforcement = PolicyEnforcementPoint(self.rbac)
        self.logger = logging.getLogger(__name__)

    def check_access(
        self, user_id: str, action: str, resource: str, context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Check if user has access to perform action on resource

        Args:
            user_id: User identifier
            action: Action to perform
            resource: Resource to access
            context: Additional context

        Returns:
            True if access is granted
        """
        # First check RBAC
        try:
            # Convert action to permission format
            permission_name = f"{action}_{resource.split('/')[0]}"
            permission = Permission(permission_name)

            if not self.rbac.has_permission(user_id, permission):
                self.logger.warning(f"RBAC denied for user {user_id}: {permission}")
                return False
        except ValueError:
            # Permission not defined in RBAC, continue to policy enforcement
            pass

        # Then check policy enforcement
        if not self.policy_enforcement.enforce(user_id, action, resource, context):
            return False

        return True

    def authorize_agent_action(
        self, agent_id: str, action: str, resource: str, context: Dict[str, Any]
    ) -> bool:
        """
        Authorize agent actions

        Args:
            agent_id: Agent identifier
            action: Action to perform
            resource: Resource to access
            context: Agent context

        Returns:
            True if authorized
        """
        # Agents have system_agent role
        if not self.rbac.has_permission(agent_id, Permission.ACCESS_AGENT_API):
            self.logger.error(f"Agent {agent_id} not authorized for API access")
            return False

        # Check specific action permission
        if action == "execute_task":
            required_permission = Permission.EXECUTE_AGENT_TASKS
        elif action == "manage_state":
            required_permission = Permission.MANAGE_AGENT_STATE
        else:
            required_permission = Permission.ACCESS_AGENT_API

        if not self.rbac.has_permission(agent_id, required_permission):
            self.logger.warning(f"Agent {agent_id} lacks permission: {required_permission}")
            return False

        return True
