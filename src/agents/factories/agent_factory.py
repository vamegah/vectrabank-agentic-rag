# Agent factory
"""
Agent factory for dynamic agent instantiation, configuration, and lifecycle management.
"""
from typing import Dict, List, Optional, Any, Type, Union, Tuple
import logging
import importlib
import inspect
import uuid
from dataclasses import dataclass, asdict
from enum import Enum
import json
import yaml
# import kernel_function decorator
from semantic_kernel.functions.kernel_function_decorator import kernel_function
from datetime import datetime
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion

from agents.plugins import BasePlugin, BasePluginConfig, PluginResult

logger = logging.getLogger(__name__)


class AgentType(Enum):
    """Agent types."""

    COORDINATOR = "coordinator"
    QUERY_HANDLER = "query_handler"
    ACCOUNT = "account"
    SUPPORT = "support"
    FRAUD_DETECTION = "fraud_detection"
    KYC = "kyc"
    AUDIT = "audit"
    TRANSACTION = "transaction"
    LOAN = "loan"
    INVESTMENT = "investment"
    DOCUMENT_RETRIEVAL = "document_retrieval"
    POLICY = "policy"
    FAQ = "faq"
    CUSTOM = "custom"


class AgentStatus(Enum):
    """Agent status."""

    CREATED = "created"
    INITIALIZED = "initialized"
    ACTIVE = "active"
    IDLE = "idle"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass
class AgentConfig:
    """Agent configuration."""

    agent_id: str
    agent_type: AgentType
    name: str
    description: str
    model_provider: str = "azure_openai"
    model_name: str = "gpt-4"
    temperature: float = 0.3
    max_tokens: int = 2000
    system_prompt: Optional[str] = None
    plugins: List[str] = None
    skills: List[Dict[str, Any]] = None
    capabilities: List[str] = None
    max_concurrent_requests: int = 10
    request_timeout_seconds: int = 30
    enable_monitoring: bool = True
    enable_logging: bool = True
    metadata: Dict[str, Any] = None

    def __post_init__(self):
        if self.plugins is None:
            self.plugins = []
        if self.skills is None:
            self.skills = []
        if self.capabilities is None:
            self.capabilities = []
        if self.metadata is None:
            self.metadata = {}


@dataclass
class AgentInstance:
    """Agent instance information."""

    agent_id: str
    agent_type: AgentType
    config: AgentConfig
    kernel: Optional[Kernel] = None
    status: AgentStatus = AgentStatus.CREATED
    created_at: str = None
    initialized_at: Optional[str] = None
    last_active_at: Optional[str] = None
    request_count: int = 0
    error_count: int = 0
    average_response_time_ms: float = 0.0
    plugins: List[str] = None
    skills: List[str] = None

    def __post_init__(self):
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()
        if self.plugins is None:
            self.plugins = []
        if self.skills is None:
            self.skills = []


class AgentFactory:
    """Factory for agent creation, configuration, and management."""

    def __init__(self, plugin_factory: Optional[Any] = None, kernel_factory: Optional[Any] = None):
        self._plugin_factory = plugin_factory
        self._kernel_factory = kernel_factory
        self._agents: Dict[str, AgentInstance] = {}
        self._agent_templates: Dict[str, Dict[str, Any]] = {}
        self._agent_pools: Dict[str, List[str]] = {}

        # Load agent templates
        self._load_agent_templates()

        logger.info("Agent factory initialized")

    def _load_agent_templates(self):
        """Load agent templates from configuration."""
        # Default templates for banking agents
        self._agent_templates = {
            "coordinator_agent": {
                "type": AgentType.COORDINATOR,
                "description": "Coordinates multi-agent workflows and routing",
                "model_name": "gpt-4",
                "system_prompt": """You are a banking system coordinator. Your role is to:
1. Analyze customer queries and determine which specialized agents to involve
2. Route queries to appropriate agents based on their capabilities
3. Coordinate multi-step workflows across multiple agents
4. Aggregate and synthesize responses from multiple agents
5. Ensure compliance and audit trails for all operations

You have access to all banking agents and can orchestrate complex banking operations.""",
                "plugins": ["logging_plugin", "monitoring_plugin"],
                "capabilities": ["orchestration", "routing", "workflow_management"],
            },
            "query_handler_agent": {
                "type": AgentType.QUERY_HANDLER,
                "description": "Handles general banking queries and customer service",
                "model_name": "gpt-4",
                "system_prompt": """You are a banking customer service agent. Your role is to:
1. Handle general banking inquiries and customer questions
2. Provide information about banking products and services
3. Assist with account-related queries
4. Route complex queries to specialized agents
5. Ensure excellent customer service and satisfaction

Be helpful, accurate, and compliant with banking regulations.""",
                "plugins": ["account_operations", "transaction_plugins", "logging_plugin"],
                "capabilities": ["customer_service", "query_handling", "information_retrieval"],
            },
            "fraud_detection_agent": {
                "type": AgentType.FRAUD_DETECTION,
                "description": "Detects and prevents fraudulent activities",
                "model_name": "gpt-4",
                "system_prompt": """You are a fraud detection specialist. Your role is to:
1. Analyze transactions for potential fraud indicators
2. Check for suspicious patterns and anomalies
3. Apply fraud detection rules and machine learning models
4. Flag suspicious activities for review
5. Work with compliance and audit teams

Always prioritize security and regulatory compliance.""",
                "plugins": [
                    "fraud_detection",
                    "compliance_plugins",
                    "logging_plugin",
                    "monitoring_plugin",
                ],
                "capabilities": ["fraud_detection", "risk_assessment", "anomaly_detection"],
            },
            "kyc_agent": {
                "type": AgentType.KYC,
                "description": "Handles Know Your Customer verification and compliance",
                "model_name": "gpt-4",
                "system_prompt": """You are a KYC (Know Your Customer) compliance officer. Your role is to:
1. Verify customer identities and documents
2. Perform due diligence and background checks
3. Check against sanctions and watchlists
4. Ensure compliance with AML (Anti-Money Laundering) regulations
5. Maintain audit trails for all KYC activities

Be thorough, accurate, and compliant with all regulations.""",
                "plugins": ["kyc_verification", "compliance_plugins", "audit_trail"],
                "capabilities": ["identity_verification", "compliance", "due_diligence"],
            },
        }

    def create_agent(
        self,
        agent_type: Union[str, AgentType],
        name: Optional[str] = None,
        description: Optional[str] = None,
        config_overrides: Optional[Dict[str, Any]] = None,
        template_name: Optional[str] = None,
    ) -> AgentInstance:
        """Create a new agent instance."""
        try:
            # Generate agent ID
            agent_id = f"agent_{uuid.uuid4().hex[:8]}"

            # Determine agent type
            if isinstance(agent_type, str):
                try:
                    agent_type_enum = AgentType(agent_type)
                except ValueError:
                    # Try to find matching type
                    for at in AgentType:
                        if agent_type.lower() in at.value:
                            agent_type_enum = at
                            break
                    else:
                        agent_type_enum = AgentType.CUSTOM

            # Get template configuration
            template_config = {}
            if template_name and template_name in self._agent_templates:
                template_config = self._agent_templates[template_name].copy()
            elif agent_type_enum.value in self._agent_templates:
                template_config = self._agent_templates[agent_type_enum.value].copy()

            # Apply config overrides
            if config_overrides:
                template_config.update(config_overrides)

            # Create agent config
            config = AgentConfig(
                agent_id=agent_id,
                agent_type=agent_type_enum,
                name=name or template_config.get("name", f"{agent_type_enum.value}_agent"),
                description=description or template_config.get("description", ""),
                model_provider=template_config.get("model_provider", "azure_openai"),
                model_name=template_config.get("model_name", "gpt-4"),
                temperature=template_config.get("temperature", 0.3),
                max_tokens=template_config.get("max_tokens", 2000),
                system_prompt=template_config.get("system_prompt"),
                plugins=template_config.get("plugins", []),
                skills=template_config.get("skills", []),
                capabilities=template_config.get("capabilities", []),
                metadata=template_config.get("metadata", {}),
            )

            # Create agent instance
            agent_instance = AgentInstance(
                agent_id=agent_id,
                agent_type=agent_type_enum,
                config=config,
                status=AgentStatus.CREATED,
                plugins=config.plugins.copy(),
                skills=[skill.get("name") for skill in config.skills if skill.get("name")],
            )

            # Store agent instance
            self._agents[agent_id] = agent_instance

            logger.info(f"Created agent: {agent_id} ({agent_type_enum.value})")

            return agent_instance

        except Exception as e:
            logger.error(f"Error creating agent: {str(e)}")
            raise

    def initialize_agent(self, agent_id: str) -> AgentInstance:
        """Initialize an agent with its kernel and plugins."""
        try:
            if agent_id not in self._agents:
                raise ValueError(f"Agent {agent_id} not found")

            agent = self._agents[agent_id]

            if agent.status == AgentStatus.INITIALIZED:
                logger.info(f"Agent {agent_id} already initialized")
                return agent

            # Create kernel
            kernel = self._create_kernel(agent.config)

            # Load plugins
            if self._plugin_factory:
                for plugin_id in agent.config.plugins:
                    try:
                        plugin = self._plugin_factory.get_plugin(plugin_id)
                        if plugin:
                            kernel.import_plugin_from_object(plugin, plugin_id)
                            logger.info(f"Loaded plugin {plugin_id} for agent {agent_id}")
                    except Exception as e:
                        logger.warning(
                            f"Failed to load plugin {plugin_id} for agent {agent_id}: {str(e)}"
                        )

            # Add skills
            for skill_config in agent.config.skills:
                try:
                    self._add_skill_to_kernel(kernel, skill_config)
                except Exception as e:
                    logger.warning(f"Failed to add skill {skill_config.get('name')}: {str(e)}")

            # Update agent instance
            agent.kernel = kernel
            agent.status = AgentStatus.INITIALIZED
            agent.initialized_at = datetime.now().isoformat()

            logger.info(f"Initialized agent: {agent_id}")

            return agent

        except Exception as e:
            logger.error(f"Error initializing agent {agent_id}: {str(e)}")

            if agent_id in self._agents:
                self._agents[agent_id].status = AgentStatus.ERROR

            raise

    def _create_kernel(self, config: AgentConfig) -> Kernel:
        """Create a Semantic Kernel instance for the agent."""
        kernel = Kernel()

        # Configure AI service
        if config.model_provider == "azure_openai":
            # Azure OpenAI configuration
            from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion

            service_id = f"{config.agent_id}_chat"
            service = AzureChatCompletion(
                service_id=service_id,
                deployment_name=config.model_name,
                endpoint="https://your-resource.openai.azure.com/",  # Should be from config
                api_key="your-api-key",  # Should be from config
                api_version="2023-12-01-preview",
            )
            kernel.add_service(service)

        elif config.model_provider == "openai":
            # OpenAI configuration
            from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion

            service_id = f"{config.agent_id}_chat"
            service = OpenAIChatCompletion(
                service_id=service_id,
                ai_model_id=config.model_name,
                api_key="your-api-key",  # Should be from config
            )
            kernel.add_service(service)

        else:
            # Default to Azure OpenAI
            from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion

            service_id = f"{config.agent_id}_chat"
            service = AzureChatCompletion(
                service_id=service_id,
                deployment_name=config.model_name,
                endpoint="https://your-resource.openai.azure.com/",
                api_key="your-api-key",
                api_version="2023-12-01-preview",
            )
            kernel.add_service(service)

        return kernel

    def _add_skill_to_kernel(self, kernel: Kernel, skill_config: Dict[str, Any]):
        """Add a skill to the kernel."""
        skill_type = skill_config.get("type", "function")
        skill_name = skill_config.get("name")

        if skill_type == "function" and "code" in skill_config:
            # Create function from code
            from semantic_kernel.functions import KernelFunctionFromPrompt

            function = KernelFunctionFromPrompt(
                plugin_name="custom_skills",
                function_name=skill_name,
                prompt=skill_config["code"],
                description=skill_config.get("description", ""),
            )
            kernel.add_function(function)

        elif skill_type == "prompt" and "prompt" in skill_config:
            # Create prompt-based function
            from semantic_kernel.functions import KernelFunctionFromPrompt

            function = KernelFunctionFromPrompt(
                plugin_name="custom_skills",
                function_name=skill_name,
                prompt_template=skill_config["prompt"],
                description=skill_config.get("description", ""),
            )
            kernel.add_function(function)

    def get_agent(self, agent_id: str) -> Optional[AgentInstance]:
        """Get agent instance by ID."""
        return self._agents.get(agent_id)

    def get_agent_kernel(self, agent_id: str) -> Optional[Kernel]:
        """Get agent's kernel."""
        agent = self.get_agent(agent_id)
        if agent:
            return agent.kernel
        return None

    def get_agent_status(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get agent status information."""
        agent = self.get_agent(agent_id)
        if not agent:
            return None

        status = {
            "agent_id": agent.agent_id,
            "agent_type": agent.agent_type.value,
            "status": agent.status.value,
            "created_at": agent.created_at,
            "initialized_at": agent.initialized_at,
            "last_active_at": agent.last_active_at,
            "request_count": agent.request_count,
            "error_count": agent.error_count,
            "average_response_time_ms": agent.average_response_time_ms,
            "plugins": agent.plugins,
            "skills": agent.skills,
            "config": {
                "name": agent.config.name,
                "description": agent.config.description,
                "model": agent.config.model_name,
                "capabilities": agent.config.capabilities,
            },
        }

        return status

    def get_all_agents_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all agents."""
        status = {}
        for agent_id, agent in self._agents.items():
            status[agent_id] = self.get_agent_status(agent_id)
        return status

    def update_agent_status(
        self, agent_id: str, status: AgentStatus, last_active: bool = False
    ) -> bool:
        """Update agent status."""
        agent = self.get_agent(agent_id)
        if not agent:
            return False

        agent.status = status

        if last_active:
            agent.last_active_at = datetime.now().isoformat()

        return True

    def record_agent_request(
        self, agent_id: str, response_time_ms: float, success: bool = True
    ) -> bool:
        """Record agent request metrics."""
        agent = self.get_agent(agent_id)
        if not agent:
            return False

        agent.request_count += 1

        if not success:
            agent.error_count += 1

        # Update average response time (moving average)
        if agent.average_response_time_ms == 0:
            agent.average_response_time_ms = response_time_ms
        else:
            agent.average_response_time_ms = (
                agent.average_response_time_ms * 0.9 + response_time_ms * 0.1
            )

        agent.last_active_at = datetime.now().isoformat()

        return True

    def execute_agent_function(self, agent_id: str, function_name: str, **kwargs) -> Any:
        """Execute a function on an agent's kernel."""
        agent = self.get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        if not agent.kernel:
            raise ValueError(f"Agent {agent_id} not initialized")

        # Update agent status
        self.update_agent_status(agent_id, AgentStatus.ACTIVE)

        try:
            start_time = datetime.now()

            # Execute function
            result = agent.kernel.invoke(function_name, **kwargs)

            # Calculate response time
            response_time = (datetime.now() - start_time).total_seconds() * 1000

            # Record request
            self.record_agent_request(agent_id, response_time, success=True)

            # Update status back to idle
            self.update_agent_status(agent_id, AgentStatus.IDLE)

            return result

        except Exception as e:
            # Record error
            self.record_agent_request(agent_id, 0, success=False)
            self.update_agent_status(agent_id, AgentStatus.ERROR)

            logger.error(f"Error executing function {function_name} on agent {agent_id}: {str(e)}")
            raise

    def create_agent_pool(
        self, pool_id: str, agent_type: AgentType, pool_size: int = 5, **kwargs
    ) -> List[str]:
        """Create a pool of agents for load balancing."""
        try:
            if pool_id in self._agent_pools:
                logger.warning(f"Agent pool {pool_id} already exists")
                return self._agent_pools[pool_id]

            agent_ids = []

            for i in range(pool_size):
                agent_name = f"{pool_id}_agent_{i+1}"
                agent = self.create_agent(
                    agent_type=agent_type,
                    name=agent_name,
                    description=f"Agent in pool {pool_id}",
                    **kwargs,
                )

                # Initialize agent
                self.initialize_agent(agent.agent_id)

                agent_ids.append(agent.agent_id)

            self._agent_pools[pool_id] = agent_ids

            logger.info(f"Created agent pool {pool_id} with {pool_size} agents")

            return agent_ids

        except Exception as e:
            logger.error(f"Error creating agent pool {pool_id}: {str(e)}")
            raise

    def get_agent_from_pool(self, pool_id: str) -> Optional[str]:
        """Get an agent from a pool using round-robin strategy."""
        if pool_id not in self._agent_pools:
            return None

        agent_ids = self._agent_pools[pool_id]

        if not agent_ids:
            return None

        # Simple round-robin - in production, use more sophisticated load balancing
        # For now, return the first available agent
        for agent_id in agent_ids:
            agent = self.get_agent(agent_id)
            if agent and agent.status in [AgentStatus.IDLE, AgentStatus.INITIALIZED]:
                return agent_id

        # If no idle agents, return the first one
        return agent_ids[0]

    def stop_agent(self, agent_id: str) -> bool:
        """Stop an agent."""
        agent = self.get_agent(agent_id)
        if not agent:
            return False

        agent.status = AgentStatus.STOPPED
        agent.kernel = None  # Release kernel resources

        logger.info(f"Stopped agent: {agent_id}")

        return True

    def stop_all_agents(self) -> Dict[str, bool]:
        """Stop all agents."""
        results = {}
        for agent_id in list(self._agents.keys()):
            results[agent_id] = self.stop_agent(agent_id)
        return results

    def restart_agent(self, agent_id: str) -> AgentInstance:
        """Restart an agent."""
        # Stop the agent
        self.stop_agent(agent_id)

        # Get agent config
        agent = self.get_agent(agent_id)
        if not agent:
            raise ValueError(f"Agent {agent_id} not found")

        # Re-initialize
        return self.initialize_agent(agent_id)

    def register_agent_template(self, template_name: str, template_config: Dict[str, Any]) -> bool:
        """Register an agent template."""
        try:
            # Validate required fields
            required_fields = ["type", "description"]
            for field in required_fields:
                if field not in template_config:
                    raise ValueError(f"Missing required field: {field}")

            self._agent_templates[template_name] = template_config
            logger.info(f"Registered agent template: {template_name}")
            return True

        except Exception as e:
            logger.error(f"Error registering agent template {template_name}: {str(e)}")
            return False

    def get_agent_templates(self) -> Dict[str, Dict[str, Any]]:
        """Get all agent templates."""
        return self._agent_templates.copy()

    def create_agent_from_template(
        self,
        template_name: str,
        name: Optional[str] = None,
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> AgentInstance:
        """Create agent from template."""
        if template_name not in self._agent_templates:
            raise ValueError(f"Template {template_name} not found")

        template = self._agent_templates[template_name]

        return self.create_agent(
            agent_type=template["type"],
            name=name or template.get("name", template_name),
            description=template.get("description", ""),
            config_overrides=config_overrides,
            template_name=template_name,
        )

    def save_agent_configuration(self, agent_id: str, file_path: str) -> bool:
        """Save agent configuration to file."""
        try:
            agent = self.get_agent(agent_id)
            if not agent:
                return False

            config_data = {
                "agent_id": agent.agent_id,
                "agent_type": agent.agent_type.value,
                "config": asdict(agent.config),
                "created_at": agent.created_at,
                "status": agent.status.value,
                "plugins": agent.plugins,
                "skills": agent.skills,
            }

            with open(file_path, "w") as f:
                if file_path.endswith(".json"):
                    json.dump(config_data, f, indent=2)
                else:
                    yaml.dump(config_data, f, default_flow_style=False)

            logger.info(f"Saved agent configuration for {agent_id} to {file_path}")
            return True

        except Exception as e:
            logger.error(f"Error saving agent configuration: {str(e)}")
            return False

    def load_agent_configuration(self, file_path: str) -> AgentInstance:
        """Load agent configuration from file."""
        try:
            with open(file_path, "r") as f:
                if file_path.endswith(".json"):
                    config_data = json.load(f)
                else:
                    config_data = yaml.safe_load(f)

            # Recreate agent from configuration
            agent_type = AgentType(config_data["agent_type"])
            config_dict = config_data["config"]

            # Create agent config
            config = AgentConfig(**config_dict)

            # Create agent instance
            agent_instance = AgentInstance(
                agent_id=config.agent_id,
                agent_type=agent_type,
                config=config,
                status=AgentStatus(config_data["status"]),
                created_at=config_data["created_at"],
                plugins=config_data.get("plugins", []),
                skills=config_data.get("skills", []),
            )

            # Store agent
            self._agents[config.agent_id] = agent_instance

            # Initialize if needed
            if agent_instance.status == AgentStatus.INITIALIZED:
                self.initialize_agent(config.agent_id)

            logger.info(f"Loaded agent configuration from {file_path}")
            return agent_instance

        except Exception as e:
            logger.error(f"Error loading agent configuration: {str(e)}")
            raise

    def get_agent_metrics(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """Get agent performance metrics."""
        agent = self.get_agent(agent_id)
        if not agent:
            return None

        metrics = {
            "agent_id": agent.agent_id,
            "request_count": agent.request_count,
            "error_count": agent.error_count,
            "success_rate": (
                (agent.request_count - agent.error_count) / agent.request_count * 100
                if agent.request_count > 0
                else 100
            ),
            "average_response_time_ms": agent.average_response_time_ms,
            "uptime_seconds": (
                (datetime.now() - datetime.fromisoformat(agent.created_at)).total_seconds()
                if agent.created_at
                else 0
            ),
            "status_duration": {
                "created": agent.created_at,
                "initialized": agent.initialized_at,
                "last_active": agent.last_active_at,
            },
        }

        return metrics

    def create_agent_snapshot(self) -> Dict[str, Any]:
        """Create snapshot of agent factory state."""
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "total_agents": len(self._agents),
            "agent_pools": len(self._agent_pools),
            "templates": len(self._agent_templates),
            "agents": {},
            "pools": self._agent_pools.copy(),
            "templates_summary": {
                name: (
                    config["type"].value
                    if isinstance(config["type"], AgentType)
                    else config["type"]
                )
                for name, config in self._agent_templates.items()
            },
        }

        for agent_id, agent in self._agents.items():
            snapshot["agents"][agent_id] = {
                "type": agent.agent_type.value,
                "status": agent.status.value,
                "created_at": agent.created_at,
                "request_count": agent.request_count,
                "error_count": agent.error_count,
            }

        return snapshot


# Kernel functions for the agent factory
class AgentFactoryPlugin(BasePlugin):
    """Plugin that exposes agent factory functionality."""

    def __init__(self, config: Optional[BasePluginConfig] = None):
        if config is None:
            config = BasePluginConfig(
                name="agent_factory", description="Agent factory management plugin"
            )
        super().__init__(config)

        self._factory = AgentFactory()

    def _register_functions(self) -> Dict[str, Any]:
        """Register agent factory functions."""
        return {
            "create_agent": self.create_agent,
            "initialize_agent": self.initialize_agent,
            "get_agent": self.get_agent,
            "get_agent_status": self.get_agent_status,
            "get_all_agents_status": self.get_all_agents_status,
            "execute_agent_function": self.execute_agent_function,
            "create_agent_pool": self.create_agent_pool,
            "get_agent_from_pool": self.get_agent_from_pool,
            "stop_agent": self.stop_agent,
            "restart_agent": self.restart_agent,
            "register_agent_template": self.register_agent_template,
            "get_agent_templates": self.get_agent_templates,
            "create_agent_from_template": self.create_agent_from_template,
            "get_agent_metrics": self.get_agent_metrics,
            "create_agent_snapshot": self.create_agent_snapshot,
        }

    @kernel_function(name="create_agent", description="Create a new agent instance")
    async def create_agent(
        self,
        agent_type: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        config_overrides: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Create a new agent."""
        try:
            agent = self._factory.create_agent(
                agent_type=agent_type,
                name=name,
                description=description,
                config_overrides=config_overrides,
            )

            return PluginResult(
                success=True,
                data={
                    "created": True,
                    "agent_id": agent.agent_id,
                    "agent_type": agent.agent_type.value,
                    "name": agent.config.name,
                    "status": agent.status.value,
                },
            )

        except Exception as e:
            logger.error(f"Error creating agent: {str(e)}")
            return PluginResult(success=False, error=f"Agent creation failed: {str(e)}")

    @kernel_function(
        name="initialize_agent", description="Initialize an agent with kernel and plugins"
    )
    async def initialize_agent(self, agent_id: str) -> PluginResult:
        """Initialize an agent."""
        try:
            agent = self._factory.initialize_agent(agent_id)

            return PluginResult(
                success=True,
                data={
                    "initialized": True,
                    "agent_id": agent.agent_id,
                    "status": agent.status.value,
                    "initialized_at": agent.initialized_at,
                    "plugins_loaded": len(agent.plugins),
                    "skills_loaded": len(agent.skills),
                },
            )

        except Exception as e:
            logger.error(f"Error initializing agent {agent_id}: {str(e)}")
            return PluginResult(success=False, error=f"Agent initialization failed: {str(e)}")

    @kernel_function(name="get_agent", description="Get agent instance information")
    async def get_agent(self, agent_id: str) -> PluginResult:
        """Get agent information."""
        try:
            agent = self._factory.get_agent(agent_id)

            if not agent:
                return PluginResult(success=False, error=f"Agent {agent_id} not found")

            return PluginResult(
                success=True,
                data={
                    "agent_id": agent.agent_id,
                    "agent_type": agent.agent_type.value,
                    "name": agent.config.name,
                    "description": agent.config.description,
                    "status": agent.status.value,
                    "created_at": agent.created_at,
                    "initialized_at": agent.initialized_at,
                    "plugins": agent.plugins,
                    "skills": agent.skills,
                },
            )

        except Exception as e:
            logger.error(f"Error getting agent {agent_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agent: {str(e)}")

    @kernel_function(name="get_agent_status", description="Get detailed agent status")
    async def get_agent_status(self, agent_id: str) -> PluginResult:
        """Get agent status."""
        try:
            status = self._factory.get_agent_status(agent_id)

            if not status:
                return PluginResult(success=False, error=f"Agent {agent_id} not found")

            return PluginResult(success=True, data=status)

        except Exception as e:
            logger.error(f"Error getting agent status for {agent_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agent status: {str(e)}")

    @kernel_function(name="get_all_agents_status", description="Get status of all agents")
    async def get_all_agents_status(self) -> PluginResult:
        """Get all agents status."""
        try:
            status = self._factory.get_all_agents_status()

            # Calculate summary
            total = len(status)
            active = sum(1 for s in status.values() if s and s["status"] == "active")
            initialized = sum(1 for s in status.values() if s and s["status"] == "initialized")

            return PluginResult(
                success=True,
                data={
                    "agents": status,
                    "summary": {
                        "total_agents": total,
                        "active_agents": active,
                        "initialized_agents": initialized,
                        "available_agents": active + initialized,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting all agents status: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agents status: {str(e)}")

    @kernel_function(
        name="execute_agent_function", description="Execute a function on an agent's kernel"
    )
    async def execute_agent_function(
        self, agent_id: str, function_name: str, **kwargs
    ) -> PluginResult:
        """Execute agent function."""
        try:
            result = self._factory.execute_agent_function(agent_id, function_name, **kwargs)

            return PluginResult(
                success=True,
                data={
                    "executed": True,
                    "agent_id": agent_id,
                    "function": function_name,
                    "result": str(result),
                },
            )

        except Exception as e:
            logger.error(f"Error executing agent function: {str(e)}")
            return PluginResult(success=False, error=f"Function execution failed: {str(e)}")

    @kernel_function(
        name="create_agent_pool", description="Create a pool of agents for load balancing"
    )
    async def create_agent_pool(
        self, pool_id: str, agent_type: str, pool_size: int = 5
    ) -> PluginResult:
        """Create agent pool."""
        try:
            agent_ids = self._factory.create_agent_pool(pool_id, AgentType(agent_type), pool_size)

            return PluginResult(
                success=True,
                data={
                    "pool_created": True,
                    "pool_id": pool_id,
                    "agent_type": agent_type,
                    "pool_size": pool_size,
                    "agent_ids": agent_ids,
                },
            )

        except Exception as e:
            logger.error(f"Error creating agent pool: {str(e)}")
            return PluginResult(success=False, error=f"Agent pool creation failed: {str(e)}")

    @kernel_function(name="get_agent_from_pool", description="Get an agent from a pool")
    async def get_agent_from_pool(self, pool_id: str) -> PluginResult:
        """Get agent from pool."""
        try:
            agent_id = self._factory.get_agent_from_pool(pool_id)

            if not agent_id:
                return PluginResult(success=False, error=f"No agents available in pool {pool_id}")

            return PluginResult(
                success=True,
                data={
                    "agent_id": agent_id,
                    "pool_id": pool_id,
                    "agent_status": self._factory.get_agent_status(agent_id),
                },
            )

        except Exception as e:
            logger.error(f"Error getting agent from pool {pool_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agent from pool: {str(e)}")

    @kernel_function(name="stop_agent", description="Stop an agent")
    async def stop_agent(self, agent_id: str) -> PluginResult:
        """Stop agent."""
        try:
            success = self._factory.stop_agent(agent_id)

            if not success:
                return PluginResult(success=False, error=f"Agent {agent_id} not found")

            return PluginResult(success=True, data={"stopped": True, "agent_id": agent_id})

        except Exception as e:
            logger.error(f"Error stopping agent {agent_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to stop agent: {str(e)}")

    @kernel_function(name="restart_agent", description="Restart an agent")
    async def restart_agent(self, agent_id: str) -> PluginResult:
        """Restart agent."""
        try:
            agent = self._factory.restart_agent(agent_id)

            return PluginResult(
                success=True,
                data={
                    "restarted": True,
                    "agent_id": agent.agent_id,
                    "status": agent.status.value,
                    "initialized_at": agent.initialized_at,
                },
            )

        except Exception as e:
            logger.error(f"Error restarting agent {agent_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to restart agent: {str(e)}")

    @kernel_function(name="register_agent_template", description="Register an agent template")
    async def register_agent_template(
        self, template_name: str, template_config: Dict[str, Any]
    ) -> PluginResult:
        """Register agent template."""
        try:
            success = self._factory.register_agent_template(template_name, template_config)

            if not success:
                return PluginResult(
                    success=False, error=f"Failed to register template {template_name}"
                )

            return PluginResult(
                success=True,
                data={
                    "registered": True,
                    "template_name": template_name,
                    "template_type": template_config.get("type"),
                },
            )

        except Exception as e:
            logger.error(f"Error registering agent template: {str(e)}")
            return PluginResult(success=False, error=f"Template registration failed: {str(e)}")

    @kernel_function(name="get_agent_templates", description="Get all agent templates")
    async def get_agent_templates(self) -> PluginResult:
        """Get agent templates."""
        try:
            templates = self._factory.get_agent_templates()

            return PluginResult(
                success=True, data={"templates": templates, "template_count": len(templates)}
            )

        except Exception as e:
            logger.error(f"Error getting agent templates: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agent templates: {str(e)}")

    @kernel_function(name="create_agent_from_template", description="Create agent from template")
    async def create_agent_from_template(
        self, template_name: str, name: Optional[str] = None
    ) -> PluginResult:
        """Create agent from template."""
        try:
            agent = self._factory.create_agent_from_template(template_name, name)

            return PluginResult(
                success=True,
                data={
                    "created": True,
                    "agent_id": agent.agent_id,
                    "template_name": template_name,
                    "agent_name": agent.config.name,
                    "agent_type": agent.agent_type.value,
                },
            )

        except Exception as e:
            logger.error(f"Error creating agent from template: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to create agent from template: {str(e)}"
            )

    @kernel_function(name="get_agent_metrics", description="Get agent performance metrics")
    async def get_agent_metrics(self, agent_id: str) -> PluginResult:
        """Get agent metrics."""
        try:
            metrics = self._factory.get_agent_metrics(agent_id)

            if not metrics:
                return PluginResult(success=False, error=f"Agent {agent_id} not found")

            return PluginResult(success=True, data=metrics)

        except Exception as e:
            logger.error(f"Error getting agent metrics for {agent_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get agent metrics: {str(e)}")

    @kernel_function(
        name="create_agent_snapshot", description="Create snapshot of agent factory state"
    )
    async def create_agent_snapshot(self) -> PluginResult:
        """Create agent snapshot."""
        try:
            snapshot = self._factory.create_agent_snapshot()

            return PluginResult(success=True, data=snapshot)

        except Exception as e:
            logger.error(f"Error creating agent snapshot: {str(e)}")
            return PluginResult(success=False, error=f"Failed to create agent snapshot: {str(e)}")
