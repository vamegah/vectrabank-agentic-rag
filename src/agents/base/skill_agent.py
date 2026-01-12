"""
Modern SkillAgent using Semantic Kernel Agents (Planner-free).
"""

from typing import Dict, Any, List, Optional
import logging
from pydantic import BaseModel

from semantic_kernel import Kernel
from semantic_kernel.core_plugins.text_plugin import TextPlugin
from semantic_kernel.agents.open_ai.openai_assistant_agent import OpenAIAssistantAgent
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion

from .base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
)

logger = logging.getLogger(__name__)


# -----------------------------
# Configuration
# -----------------------------


class SkillConfig(BaseModel):
    kernel_config: Dict[str, Any]
    plugins_directory: str = "plugins"
    default_skills: List[str] = ["text_plugin"]
    agent_name: str = "SkillAgent"
    agent_instructions: str = (
        "You are an autonomous AI agent with access to tools (skills). "
        "Reason step-by-step and call tools when needed to achieve the goal."
    )


# -----------------------------
# SkillAgent
# -----------------------------


class SkillAgent(BaseAgent):
    """
    Semantic Kernel Agent-based Skill Agent.
    """

    def __init__(
        self,
        agent_id: str,
        agent_type: AgentType,
        name: str,
        description: str = "",
        skill_config: Optional[SkillConfig] = None,
        **kwargs,
    ):
        super().__init__(agent_id, agent_type, name, description, **kwargs)

        self.skill_config = skill_config or SkillConfig(kernel_config={})
        self.kernel = self._initialize_kernel()
        self.agent = self._initialize_agent()

        self._plugins: Dict[str, Any] = {}

        self._load_default_plugins()

    # -----------------------------
    # Kernel Initialization
    # -----------------------------

    def _initialize_kernel(self) -> Kernel:
        kernel = Kernel()

        if "azure_openai" in self.skill_config.kernel_config:
            cfg = self.skill_config.kernel_config["azure_openai"]

            kernel.add_chat_service(
                "chat_completion",
                AzureChatCompletion(
                    deployment_name=cfg["deployment_name"],
                    endpoint=cfg["endpoint"],
                    api_key=cfg["api_key"],
                ),
            )

        return kernel

    # -----------------------------
    # Agent Initialization
    # -----------------------------

    def _initialize_agent(self) -> OpenAIAssistantAgent:
        agent = OpenAIAssistantAgent(
            kernel=self.kernel,
            name=self.skill_config.agent_name,
            instructions=self.skill_config.agent_instructions,
        )
        return agent

    # -----------------------------
    # Plugins
    # -----------------------------

    def _load_default_plugins(self):
        try:
            text_plugin = TextPlugin()
            self.kernel.import_plugin(text_plugin, "text_plugin")
            self._plugins["text_plugin"] = text_plugin

            logger.info(f"Loaded default plugins for agent {self.agent_id}")

        except Exception as e:
            logger.error(f"Failed to load default plugins: {e}")

    async def register_plugin(self, plugin_name: str, plugin_instance: Any) -> bool:
        try:
            self.kernel.import_plugin(plugin_instance, plugin_name)
            self._plugins[plugin_name] = plugin_instance
            logger.info(f"Registered plugin: {plugin_name}")
            return True
        except Exception as e:
            logger.error(f"Plugin registration failed: {e}")
            return False

    # -----------------------------
    # Skill Execution (Direct)
    # -----------------------------

    async def execute_skill(
        self,
        skill_name: str,
        function_name: str,
        input_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        try:
            plugin = self.kernel.plugins[skill_name]
            function = plugin[function_name]

            result = await self.kernel.invoke(
                function,
                **input_data,
            )

            return {
                "success": True,
                "skill": skill_name,
                "function": function_name,
                "result": str(result),
            }

        except Exception as e:
            logger.error(f"Skill execution error: {e}")
            return {
                "success": False,
                "error": str(e),
                "skill": skill_name,
                "function": function_name,
            }

    # -----------------------------
    # Agentic Goal Execution
    # -----------------------------

    async def execute_goal(
        self,
        goal: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute a goal using agent reasoning + tool calling.
        """

        try:
            user_prompt = f"""
Goal:
{goal}

Context:
{context or {}}

Use available tools when appropriate.
"""

            response = await self.agent.invoke(user_prompt)

            return {
                "success": True,
                "goal": goal,
                "result": str(response),
            }

        except Exception as e:
            logger.error(f"Agent execution failed: {e}")
            return {
                "success": False,
                "goal": goal,
                "error": str(e),
            }

    # -----------------------------
    # Message Processing
    # -----------------------------

    async def process(self, message: AgentMessage) -> AgentResponse:
        if isinstance(message.content, dict) and "goal" in message.content:
            result = await self.execute_goal(
                goal=message.content["goal"],
                context=message.content.get("context"),
            )

            return AgentResponse(
                success=result["success"],
                data=result.get("result"),
                error=result.get("error"),
                agent_id=self.agent_id,
                execution_time=0.0,
                next_actions=[],
            )

        # Fallback
        return await super().process(message)

    # -----------------------------
    # Introspection
    # -----------------------------

    def get_available_skills(self) -> List[Dict[str, Any]]:
        skills = []

        for plugin_name, plugin in self.kernel.plugins.items():
            for function_name, function in plugin.items():
                skills.append(
                    {
                        "plugin": plugin_name,
                        "function": function_name,
                        "description": function.description or "No description",
                    }
                )

        return skills

    def get_kernel_status(self) -> Dict[str, Any]:
        return {
            "plugins_loaded": list(self.kernel.plugins.keys()),
            "skills_available": len(self.get_available_skills()),
            "agent_name": self.skill_config.agent_name,
            "kernel_config": self.skill_config.kernel_config,
        }
