# Role-based access control
# src/security/authorization/rbac.py
"""
Role-Based Access Control (RBAC) implementation.
Manages permissions based on user roles.
"""
from typing import List, Dict, Any, Set, Optional
from enum import Enum
from functools import wraps
import logging
from ..config import SecurityPolicy, get_security_config


class Permission(str, Enum):
    """Permission definitions for VectraBank"""

    # Customer permissions
    VIEW_ACCOUNT_BALANCE = "view_account_balance"
    VIEW_TRANSACTION_HISTORY = "view_transaction_history"
    INITIATE_TRANSFER = "initiate_transfer"
    VIEW_STATEMENTS = "view_statements"

    # Customer Service permissions
    VIEW_CUSTOMER_ACCOUNTS = "view_customer_accounts"
    ASSIST_WITH_TRANSACTIONS = "assist_with_transactions"
    RESET_CUSTOMER_PASSWORD = "reset_customer_password"
    VIEW_CUSTOMER_PROFILE = "view_customer_profile"

    # Fraud Analyst permissions
    VIEW_ALL_TRANSACTIONS = "view_all_transactions"
    FLAG_SUSPICIOUS_ACTIVITY = "flag_suspicious_activity"
    FREEZE_ACCOUNTS = "freeze_accounts"
    VIEW_AUDIT_LOGS = "view_audit_logs"

    # Admin permissions
    MANAGE_USERS = "manage_users"
    CONFIGURE_SYSTEM = "configure_system"
    VIEW_ALL_DATA = "view_all_data"
    MANAGE_AGENTS = "manage_agents"

    # Agent-specific permissions
    ACCESS_AGENT_API = "access_agent_api"
    EXECUTE_AGENT_TASKS = "execute_agent_tasks"
    MANAGE_AGENT_STATE = "manage_agent_state"


class Role(str, Enum):
    """Role definitions"""

    CUSTOMER = "customer"
    CUSTOMER_SERVICE = "customer_service"
    FRAUD_ANALYST = "fraud_analyst"
    ADMIN = "admin"
    SYSTEM_AGENT = "system_agent"


class RoleBasedAccessControl:
    """RBAC implementation for VectraBank"""

    def __init__(self):
        self.config = get_security_config()
        self.policy = SecurityPolicy()
        self.logger = logging.getLogger(__name__)

        # Load role-permission mappings
        self.role_permissions = self._load_role_permissions()

        # User-role assignments (in production, this would be in a database)
        self.user_roles: Dict[str, Set[Role]] = {}

        # Permission cache for performance
        self.permission_cache: Dict[str, Set[Permission]] = {}

    def _load_role_permissions(self) -> Dict[Role, Set[Permission]]:
        """Load role-permission mappings from policy"""
        role_permissions = {}

        for role_name, role_config in self.policy.ROLES.items():
            permissions = set()
            for perm_name in role_config["permissions"]:
                try:
                    permission = Permission(perm_name)
                    permissions.add(permission)
                except ValueError:
                    self.logger.warning(f"Unknown permission: {perm_name}")

            role_permissions[Role(role_name)] = permissions

        return role_permissions

    def assign_role_to_user(self, user_id: str, role: Role) -> bool:
        """
        Assign role to user

        Args:
            user_id: User identifier
            role: Role to assign

        Returns:
            True if successful
        """
        if user_id not in self.user_roles:
            self.user_roles[user_id] = set()

        self.user_roles[user_id].add(role)

        # Clear permission cache for this user
        self.permission_cache.pop(user_id, None)

        self.logger.info(f"Assigned role {role} to user {user_id}")
        return True

    def remove_role_from_user(self, user_id: str, role: Role) -> bool:
        """
        Remove role from user

        Args:
            user_id: User identifier
            role: Role to remove

        Returns:
            True if successful
        """
        if user_id in self.user_roles and role in self.user_roles[user_id]:
            self.user_roles[user_id].remove(role)

            # Clear permission cache for this user
            self.permission_cache.pop(user_id, None)

            self.logger.info(f"Removed role {role} from user {user_id}")
            return True

        return False

    def get_user_roles(self, user_id: str) -> Set[Role]:
        """
        Get all roles assigned to a user

        Args:
            user_id: User identifier

        Returns:
            Set of roles
        """
        return self.user_roles.get(user_id, set())

    def get_user_permissions(self, user_id: str) -> Set[Permission]:
        """
        Get all permissions for a user (aggregated from all roles)

        Args:
            user_id: User identifier

        Returns:
            Set of permissions
        """
        # Check cache first
        if user_id in self.permission_cache:
            return self.permission_cache[user_id]

        permissions = set()
        user_roles = self.get_user_roles(user_id)

        for role in user_roles:
            if role in self.role_permissions:
                permissions.update(self.role_permissions[role])

        # Cache the result
        self.permission_cache[user_id] = permissions

        return permissions

    def has_permission(self, user_id: str, permission: Permission) -> bool:
        """
        Check if user has specific permission

        Args:
            user_id: User identifier
            permission: Permission to check

        Returns:
            True if user has permission
        """
        user_permissions = self.get_user_permissions(user_id)
        return permission in user_permissions

    def has_any_permission(self, user_id: str, permissions: List[Permission]) -> bool:
        """
        Check if user has any of the specified permissions

        Args:
            user_id: User identifier
            permissions: List of permissions to check

        Returns:
            True if user has any of the permissions
        """
        user_permissions = self.get_user_permissions(user_id)
        return any(perm in user_permissions for perm in permissions)

    def has_all_permissions(self, user_id: str, permissions: List[Permission]) -> bool:
        """
        Check if user has all specified permissions

        Args:
            user_id: User identifier
            permissions: List of permissions to check

        Returns:
            True if user has all permissions
        """
        user_permissions = self.get_user_permissions(user_id)
        return all(perm in user_permissions for perm in permissions)

    def check_resource_access(
        self, user_id: str, resource_type: str, resource_id: str, action: str
    ) -> bool:
        """
        Check access to specific resource with optional attribute-based control

        Args:
            user_id: User identifier
            resource_type: Type of resource (account, transaction, etc.)
            resource_id: Resource identifier
            action: Action to perform (read, write, delete)

        Returns:
            True if access is granted
        """
        # Base permission check
        required_permission = f"{action}_{resource_type}"

        try:
            permission = Permission(required_permission)
            if self.has_permission(user_id, permission):
                return True
        except ValueError:
            # Permission not defined, check generic access
            pass

        # Additional attribute-based checks can be added here
        # For example, customers can only access their own accounts

        return False

    def create_custom_role(
        self, role_name: str, permissions: List[Permission], description: str = ""
    ) -> bool:
        """
        Create custom role with specific permissions

        Args:
            role_name: Name of the custom role
            permissions: List of permissions
            description: Role description

        Returns:
            True if successful
        """
        # In production, this would be persisted to database
        custom_role = Role(role_name.upper())
        self.role_permissions[custom_role] = set(permissions)

        self.logger.info(f"Created custom role {role_name} with {len(permissions)} permissions")
        return True


def require_permission(permission: Permission):
    """
    Decorator to require specific permission for function/method

    Args:
        permission: Required permission
    """

    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # Get user_id from self or first argument
            user_id = getattr(self, "user_id", None)
            if not user_id and args:
                user_id = args[0] if isinstance(args[0], str) else None

            if not user_id:
                raise AuthorizationError("User ID not found")

            # Check permission
            if not self.rbac.has_permission(user_id, permission):
                raise AuthorizationError(f"User {user_id} lacks permission: {permission}")

            return func(self, *args, **kwargs)

        return wrapper

    return decorator


def require_any_permission(permissions: List[Permission]):
    """
    Decorator to require any of the specified permissions
    """

    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            user_id = getattr(self, "user_id", None)
            if not user_id and args:
                user_id = args[0] if isinstance(args[0], str) else None

            if not user_id:
                raise AuthorizationError("User ID not found")

            if not self.rbac.has_any_permission(user_id, permissions):
                raise AuthorizationError(f"User {user_id} lacks required permissions")

            return func(self, *args, **kwargs)

        return wrapper

    return decorator


class AuthorizationError(Exception):
    """Custom authorization error"""

    pass
