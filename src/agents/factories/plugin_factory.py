# Plugin factory
"""
Plugin factory for dynamic plugin loading, registration, and management.
"""
from typing import Dict, List, Optional, Any, Type, Union, Tuple
import logging
import importlib
import inspect
import sys
from pathlib import Path
from dataclasses import dataclass, asdict
from enum import Enum
import json
import yaml
from datetime import datetime
from semantic_kernel.functions.kernel_function_decorator import kernel_function

from agents.plugins import BasePlugin, BasePluginConfig, PluginResult

logger = logging.getLogger(__name__)


class PluginLoadStatus(Enum):
    """Plugin load status."""

    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class PluginRegistration:
    """Plugin registration information."""

    plugin_id: str
    plugin_class: Type[BasePlugin]
    config: BasePluginConfig
    instance: Optional[BasePlugin] = None
    loaded_at: Optional[str] = None
    status: PluginLoadStatus = PluginLoadStatus.SKIPPED
    error_message: Optional[str] = None


class PluginFactory:
    """Factory for dynamic plugin loading and management."""

    def __init__(self, plugins_base_path: str = "src/agents/plugins"):
        self._plugins_base_path = Path(plugins_base_path)
        self._registered_plugins: Dict[str, PluginRegistration] = {}
        self._plugin_instances: Dict[str, BasePlugin] = {}
        self._plugin_dependencies: Dict[str, List[str]] = {}
        self._plugin_metadata: Dict[str, Dict[str, Any]] = {}
        self._plugin_configs: Dict[str, BasePluginConfig] = {}

        # Load plugin registry
        self._plugin_registry = self._load_plugin_registry()

        logger.info(f"Plugin factory initialized with base path: {plugins_base_path}")

    def _load_plugin_registry(self) -> Dict[str, Any]:
        """Load plugin registry from configuration."""
        registry_path = self._plugins_base_path / "plugin_registry.yaml"

        if registry_path.exists():
            try:
                with open(registry_path, "r") as f:
                    return yaml.safe_load(f) or {}
            except Exception as e:
                logger.error(f"Failed to load plugin registry: {str(e)}")
                return {}
        else:
            # Create default registry structure
            default_registry = {
                "plugins": {},
                "categories": {
                    "banking": ["account_operations", "transaction_plugins", "compliance_plugins"],
                    "rag": ["vector_search", "document_processor", "context_builder"],
                    "utility": ["logging_plugin", "monitoring_plugin"],
                },
                "dependencies": {},
                "configurations": {},
            }

            # Save default registry
            try:
                with open(registry_path, "w") as f:
                    yaml.dump(default_registry, f, default_flow_style=False)
            except Exception as e:
                logger.error(f"Failed to create plugin registry: {str(e)}")

            return default_registry

    def discover_plugins(self) -> List[Dict[str, Any]]:
        """Discover available plugins in the plugins directory."""
        discovered_plugins = []

        for category_dir in self._plugins_base_path.iterdir():
            if category_dir.is_dir() and not category_dir.name.startswith("_"):
                for plugin_file in category_dir.glob("*.py"):
                    if not plugin_file.name.startswith("_"):
                        plugin_info = self._extract_plugin_info(plugin_file, category_dir.name)
                        if plugin_info:
                            discovered_plugins.append(plugin_info)

        return discovered_plugins

    def _extract_plugin_info(self, plugin_file: Path, category: str) -> Optional[Dict[str, Any]]:
        """Extract plugin information from file."""
        try:
            # Extract module name
            relative_path = plugin_file.relative_to(self._plugins_base_path.parent)
            module_path = str(relative_path).replace("/", ".").replace(".py", "")

            # Try to import module
            try:
                module = importlib.import_module(module_path)
            except Exception as e:
                logger.warning(f"Failed to import module {module_path}: {str(e)}")
                return None

            # Look for BasePlugin subclasses
            plugin_classes = []
            for name, obj in inspect.getmembers(module):
                if inspect.isclass(obj) and issubclass(obj, BasePlugin) and obj != BasePlugin:
                    plugin_classes.append(
                        {
                            "name": name,
                            "class": obj,
                            "module": module_path,
                            "file": str(plugin_file),
                        }
                    )

            if not plugin_classes:
                return None

            plugin_info = {
                "file": str(plugin_file),
                "module": module_path,
                "category": category,
                "classes": plugin_classes,
                "has_config_class": any(
                    hasattr(cls["class"], "__annotations__")
                    and "BasePluginConfig" in str(cls["class"].__annotations__.get("config", ""))
                    for cls in plugin_classes
                ),
            }

            return plugin_info

        except Exception as e:
            logger.error(f"Error extracting plugin info from {plugin_file}: {str(e)}")
            return None

    def register_plugin(
        self,
        plugin_id: str,
        plugin_class: Type[BasePlugin],
        config: Optional[BasePluginConfig] = None,
        auto_load: bool = True,
    ) -> PluginRegistration:
        """Register a plugin class."""
        try:
            if plugin_id in self._registered_plugins:
                logger.warning(f"Plugin {plugin_id} already registered")
                return self._registered_plugins[plugin_id]

            # Create default config if not provided
            if config is None:
                config = BasePluginConfig(name=plugin_id, description=f"Plugin {plugin_id}")

            registration = PluginRegistration(
                plugin_id=plugin_id,
                plugin_class=plugin_class,
                config=config,
                loaded_at=None,
                status=PluginLoadStatus.SKIPPED,
            )

            self._registered_plugins[plugin_id] = registration
            self._plugin_configs[plugin_id] = config

            logger.info(f"Registered plugin: {plugin_id}")

            # Auto-load if requested
            if auto_load:
                self.load_plugin(plugin_id)

            return registration

        except Exception as e:
            logger.error(f"Failed to register plugin {plugin_id}: {str(e)}")
            raise

    def load_plugin(self, plugin_id: str, force_reload: bool = False) -> PluginResult:
        """Load a plugin instance."""
        try:
            if plugin_id not in self._registered_plugins:
                return PluginResult(success=False, error=f"Plugin {plugin_id} not registered")

            registration = self._registered_plugins[plugin_id]

            # Check if already loaded
            if (
                registration.instance is not None
                and registration.status == PluginLoadStatus.SUCCESS
                and not force_reload
            ):
                return PluginResult(
                    success=True,
                    data={
                        "plugin_id": plugin_id,
                        "status": "already_loaded",
                        "loaded_at": registration.loaded_at,
                    },
                )

            # Check dependencies
            dependencies = self._plugin_dependencies.get(plugin_id, [])
            missing_deps = []

            for dep in dependencies:
                if dep not in self._plugin_instances:
                    missing_deps.append(dep)

            if missing_deps:
                return PluginResult(
                    success=False, error=f"Missing dependencies: {', '.join(missing_deps)}"
                )

            # Instantiate plugin
            try:
                plugin_instance = registration.plugin_class(registration.config)
                registration.instance = plugin_instance
                registration.loaded_at = datetime.now().isoformat()
                registration.status = PluginLoadStatus.SUCCESS

                self._plugin_instances[plugin_id] = plugin_instance

                logger.info(f"Loaded plugin: {plugin_id}")

                return PluginResult(
                    success=True,
                    data={
                        "plugin_id": plugin_id,
                        "status": "loaded",
                        "loaded_at": registration.loaded_at,
                        "functions_count": len(plugin_instance.get_functions()),
                    },
                )

            except Exception as e:
                registration.status = PluginLoadStatus.FAILED
                registration.error_message = str(e)
                logger.error(f"Failed to load plugin {plugin_id}: {str(e)}")

                return PluginResult(success=False, error=f"Plugin instantiation failed: {str(e)}")

        except Exception as e:
            logger.error(f"Error loading plugin {plugin_id}: {str(e)}")
            return PluginResult(success=False, error=f"Plugin load failed: {str(e)}")

    def unload_plugin(self, plugin_id: str) -> PluginResult:
        """Unload a plugin instance."""
        try:
            if plugin_id not in self._registered_plugins:
                return PluginResult(success=False, error=f"Plugin {plugin_id} not registered")

            registration = self._registered_plugins[plugin_id]

            # Check if other plugins depend on this one
            dependent_plugins = [
                pid
                for pid, deps in self._plugin_dependencies.items()
                if plugin_id in deps and pid in self._plugin_instances
            ]

            if dependent_plugins:
                return PluginResult(
                    success=False,
                    error=f"Cannot unload {plugin_id}. Other plugins depend on it: {', '.join(dependent_plugins)}",
                )

            # Cleanup plugin instance
            if registration.instance:
                # Call cleanup method if exists
                if hasattr(registration.instance, "cleanup"):
                    try:
                        registration.instance.cleanup()
                    except Exception as e:
                        logger.warning(f"Error during plugin cleanup {plugin_id}: {str(e)}")

                # Remove from instances
                if plugin_id in self._plugin_instances:
                    del self._plugin_instances[plugin_id]

                registration.instance = None
                registration.loaded_at = None
                registration.status = PluginLoadStatus.SKIPPED

                logger.info(f"Unloaded plugin: {plugin_id}")

                return PluginResult(
                    success=True,
                    data={
                        "plugin_id": plugin_id,
                        "status": "unloaded",
                        "dependent_plugins_checked": len(dependent_plugins),
                    },
                )
            else:
                return PluginResult(
                    success=True,
                    data={
                        "plugin_id": plugin_id,
                        "status": "not_loaded",
                        "message": "Plugin was not loaded",
                    },
                )

        except Exception as e:
            logger.error(f"Error unloading plugin {plugin_id}: {str(e)}")
            return PluginResult(success=False, error=f"Plugin unload failed: {str(e)}")

    def get_plugin(self, plugin_id: str) -> Optional[BasePlugin]:
        """Get plugin instance by ID."""
        return self._plugin_instances.get(plugin_id)

    def get_plugin_functions(self, plugin_id: str) -> Optional[Dict[str, Any]]:
        """Get plugin functions."""
        plugin = self.get_plugin(plugin_id)
        if plugin:
            return plugin.get_functions()
        return None

    def get_plugin_status(self, plugin_id: str) -> Optional[Dict[str, Any]]:
        """Get plugin status information."""
        if plugin_id not in self._registered_plugins:
            return None

        registration = self._registered_plugins[plugin_id]

        status = {
            "plugin_id": plugin_id,
            "status": registration.status.value,
            "loaded_at": registration.loaded_at,
            "has_instance": registration.instance is not None,
            "config": asdict(registration.config) if registration.config else None,
        }

        if registration.instance:
            functions = registration.instance.get_functions()
            status["functions_count"] = len(functions)
            status["functions"] = list(functions.keys())

        if registration.error_message:
            status["error"] = registration.error_message

        return status

    def get_all_plugins_status(self) -> Dict[str, Dict[str, Any]]:
        """Get status of all plugins."""
        status = {}
        for plugin_id in self._registered_plugins:
            status[plugin_id] = self.get_plugin_status(plugin_id)
        return status

    def load_all_plugins(self, category: Optional[str] = None) -> PluginResult:
        """Load all registered plugins."""
        try:
            loaded = []
            failed = []
            skipped = []

            for plugin_id, registration in self._registered_plugins.items():
                # Filter by category if specified
                if category:
                    plugin_category = self._get_plugin_category(plugin_id)
                    if plugin_category != category:
                        skipped.append(plugin_id)
                        continue

                # Load plugin
                result = self.load_plugin(plugin_id)

                if result.success:
                    loaded.append(plugin_id)
                else:
                    failed.append({"plugin_id": plugin_id, "error": result.error})

            return PluginResult(
                success=True,
                data={
                    "loaded": loaded,
                    "failed": failed,
                    "skipped": skipped,
                    "total_attempted": len(loaded) + len(failed),
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error loading all plugins: {str(e)}")
            return PluginResult(success=False, error=f"Failed to load all plugins: {str(e)}")

    def unload_all_plugins(self) -> PluginResult:
        """Unload all plugins."""
        try:
            unloaded = []
            failed = []

            # Unload in reverse dependency order
            plugin_order = self._get_plugin_dependency_order()

            for plugin_id in reversed(plugin_order):
                result = self.unload_plugin(plugin_id)

                if result.success:
                    unloaded.append(plugin_id)
                else:
                    failed.append({"plugin_id": plugin_id, "error": result.error})

            return PluginResult(
                success=True,
                data={
                    "unloaded": unloaded,
                    "failed": failed,
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error unloading all plugins: {str(e)}")
            return PluginResult(success=False, error=f"Failed to unload all plugins: {str(e)}")

    def register_from_config(self, config_file: str) -> PluginResult:
        """Register plugins from configuration file."""
        try:
            config_path = Path(config_file)
            if not config_path.exists():
                return PluginResult(success=False, error=f"Config file not found: {config_file}")

            with open(config_path, "r") as f:
                if config_path.suffix in [".yaml", ".yml"]:
                    config = yaml.safe_load(f)
                else:
                    config = json.load(f)

            registered = []
            failed = []

            for plugin_config in config.get("plugins", []):
                try:
                    plugin_id = plugin_config["id"]
                    module_path = plugin_config["module"]
                    class_name = plugin_config["class"]

                    # Import module
                    module = importlib.import_module(module_path)

                    # Get plugin class
                    plugin_class = getattr(module, class_name)

                    # Create config instance
                    config_class = None
                    if "config_class" in plugin_config:
                        config_class_name = plugin_config["config_class"]
                        config_class = getattr(module, config_class_name)

                    # Create config
                    config_data = plugin_config.get("config", {})
                    if config_class:
                        plugin_config_instance = config_class(**config_data)
                    else:
                        plugin_config_instance = BasePluginConfig(
                            name=plugin_id,
                            description=plugin_config.get("description", ""),
                            **config_data,
                        )

                    # Register plugin
                    self.register_plugin(
                        plugin_id=plugin_id,
                        plugin_class=plugin_class,
                        config=plugin_config_instance,
                        auto_load=plugin_config.get("auto_load", True),
                    )

                    # Set dependencies
                    if "dependencies" in plugin_config:
                        self._plugin_dependencies[plugin_id] = plugin_config["dependencies"]

                    # Set metadata
                    if "metadata" in plugin_config:
                        self._plugin_metadata[plugin_id] = plugin_config["metadata"]

                    registered.append(plugin_id)

                except Exception as e:
                    failed.append({"plugin": plugin_config.get("id", "unknown"), "error": str(e)})
                    logger.error(f"Failed to register plugin from config: {str(e)}")

            return PluginResult(
                success=True,
                data={
                    "registered": registered,
                    "failed": failed,
                    "total": len(registered) + len(failed),
                },
            )

        except Exception as e:
            logger.error(f"Error registering plugins from config: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to register plugins from config: {str(e)}"
            )

    def execute_plugin_function(self, plugin_id: str, function_name: str, **kwargs) -> PluginResult:
        """Execute a plugin function."""
        try:
            plugin = self.get_plugin(plugin_id)
            if not plugin:
                return PluginResult(success=False, error=f"Plugin {plugin_id} not loaded")

            functions = plugin.get_functions()
            if function_name not in functions:
                return PluginResult(
                    success=False, error=f"Function {function_name} not found in plugin {plugin_id}"
                )

            function = functions[function_name]

            # Execute function
            if inspect.iscoroutinefunction(function):
                import asyncio

                # Run async function
                if asyncio.get_event_loop().is_running():
                    # Already in async context
                    result = asyncio.create_task(function(**kwargs))
                else:
                    # Create new event loop
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    result = loop.run_until_complete(function(**kwargs))
                    loop.close()
            else:
                # Sync function
                result = function(**kwargs)

            return result

        except Exception as e:
            logger.error(f"Error executing plugin function {plugin_id}.{function_name}: {str(e)}")
            return PluginResult(success=False, error=f"Function execution failed: {str(e)}")

    def get_plugin_categories(self) -> Dict[str, List[str]]:
        """Get plugins by category."""
        categories = {}

        for plugin_id in self._registered_plugins:
            category = self._get_plugin_category(plugin_id)
            if category not in categories:
                categories[category] = []
            categories[category].append(plugin_id)

        return categories

    def _get_plugin_category(self, plugin_id: str) -> str:
        """Get plugin category."""
        # Extract category from plugin ID or metadata
        if plugin_id in self._plugin_metadata:
            return self._plugin_metadata[plugin_id].get("category", "unknown")

        # Try to guess from plugin ID
        if any(
            keyword in plugin_id for keyword in ["account", "transaction", "compliance", "fraud"]
        ):
            return "banking"
        elif any(keyword in plugin_id for keyword in ["search", "document", "context", "rag"]):
            return "rag"
        elif any(keyword in plugin_id for keyword in ["log", "monitor", "metric"]):
            return "utility"
        else:
            return "general"

    def _get_plugin_dependency_order(self) -> List[str]:
        """Get plugins in dependency order."""
        # Simple topological sort for dependencies
        visited = set()
        order = []

        def visit(plugin_id):
            if plugin_id in visited:
                return
            visited.add(plugin_id)

            # Visit dependencies first
            for dep in self._plugin_dependencies.get(plugin_id, []):
                if dep in self._registered_plugins:
                    visit(dep)

            order.append(plugin_id)

        for plugin_id in self._registered_plugins:
            visit(plugin_id)

        return order

    def create_plugin_snapshot(self) -> Dict[str, Any]:
        """Create snapshot of plugin factory state."""
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "total_plugins": len(self._registered_plugins),
            "loaded_plugins": len(self._plugin_instances),
            "plugins": {},
            "categories": self.get_plugin_categories(),
            "dependencies": self._plugin_dependencies,
        }

        for plugin_id, registration in self._registered_plugins.items():
            snapshot["plugins"][plugin_id] = {
                "status": registration.status.value,
                "loaded_at": registration.loaded_at,
                "has_instance": registration.instance is not None,
                "config": asdict(registration.config) if registration.config else None,
            }

        return snapshot

    def save_plugin_registry(self) -> PluginResult:
        """Save plugin registry to file."""
        try:
            registry_path = self._plugins_base_path / "plugin_registry.yaml"

            registry = {
                "plugins": {},
                "categories": self.get_plugin_categories(),
                "dependencies": self._plugin_dependencies,
                "configurations": {},
            }

            for plugin_id, registration in self._registered_plugins.items():
                registry["plugins"][plugin_id] = {
                    "class": f"{registration.plugin_class.__module__}.{registration.plugin_class.__name__}",
                    "config_type": registration.config.__class__.__name__,
                    "status": registration.status.value,
                }

                # Save configuration
                registry["configurations"][plugin_id] = asdict(registration.config)

            with open(registry_path, "w") as f:
                yaml.dump(registry, f, default_flow_style=False)

            return PluginResult(
                success=True,
                data={
                    "saved": True,
                    "registry_path": str(registry_path),
                    "plugins_saved": len(self._registered_plugins),
                },
            )

        except Exception as e:
            logger.error(f"Error saving plugin registry: {str(e)}")
            return PluginResult(success=False, error=f"Failed to save plugin registry: {str(e)}")


# Kernel functions for the plugin factory
class PluginFactoryPlugin(BasePlugin):
    """Plugin that exposes plugin factory functionality."""

    def __init__(self, config: Optional[BasePluginConfig] = None):
        if config is None:
            config = BasePluginConfig(
                name="plugin_factory", description="Plugin factory management plugin"
            )
        super().__init__(config)

        self._factory = PluginFactory()

    def _register_functions(self) -> Dict[str, Any]:
        """Register plugin factory functions."""
        return {
            "discover_plugins": self.discover_plugins,
            "register_plugin": self.register_plugin,
            "load_plugin": self.load_plugin,
            "unload_plugin": self.unload_plugin,
            "get_plugin_status": self.get_plugin_status,
            "get_all_plugins_status": self.get_all_plugins_status,
            "load_all_plugins": self.load_all_plugins,
            "unload_all_plugins": self.unload_all_plugins,
            "execute_plugin_function": self.execute_plugin_function,
            "get_plugin_categories": self.get_plugin_categories,
            "create_plugin_snapshot": self.create_plugin_snapshot,
            "save_plugin_registry": self.save_plugin_registry,
        }

    @kernel_function(
        name="discover_plugins", description="Discover available plugins in the system"
    )
    async def discover_plugins(self) -> PluginResult:
        """Discover available plugins."""
        try:
            plugins = self._factory.discover_plugins()

            return PluginResult(
                success=True,
                data={
                    "plugins_found": len(plugins),
                    "plugins": plugins,
                    "discovery_path": str(self._factory._plugins_base_path),
                },
            )

        except Exception as e:
            logger.error(f"Error discovering plugins: {str(e)}")
            return PluginResult(success=False, error=f"Plugin discovery failed: {str(e)}")

    @kernel_function(name="register_plugin", description="Register a plugin with the factory")
    async def register_plugin(
        self,
        plugin_id: str,
        module_path: str,
        class_name: str,
        config: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Register a plugin."""
        try:
            # Import module
            module = importlib.import_module(module_path)

            # Get plugin class
            plugin_class = getattr(module, class_name)

            # Create config instance
            plugin_config = None
            if config:
                # Try to find config class
                config_class_name = f"{class_name}Config"
                if hasattr(module, config_class_name):
                    config_class = getattr(module, config_class_name)
                    plugin_config = config_class(**config)
                else:
                    plugin_config = BasePluginConfig(
                        name=plugin_id, description=f"Plugin {plugin_id}", **config
                    )

            # Register plugin
            registration = self._factory.register_plugin(
                plugin_id=plugin_id,
                plugin_class=plugin_class,
                config=plugin_config,
                auto_load=False,
            )

            return PluginResult(
                success=True,
                data={
                    "registered": True,
                    "plugin_id": plugin_id,
                    "status": registration.status.value,
                },
            )

        except Exception as e:
            logger.error(f"Error registering plugin {plugin_id}: {str(e)}")
            return PluginResult(success=False, error=f"Plugin registration failed: {str(e)}")

    @kernel_function(name="load_plugin", description="Load a plugin instance")
    async def load_plugin(self, plugin_id: str, force_reload: bool = False) -> PluginResult:
        """Load a plugin."""
        return self._factory.load_plugin(plugin_id, force_reload)

    @kernel_function(name="unload_plugin", description="Unload a plugin instance")
    async def unload_plugin(self, plugin_id: str) -> PluginResult:
        """Unload a plugin."""
        return self._factory.unload_plugin(plugin_id)

    @kernel_function(name="get_plugin_status", description="Get status of a specific plugin")
    async def get_plugin_status(self, plugin_id: str) -> PluginResult:
        """Get plugin status."""
        try:
            status = self._factory.get_plugin_status(plugin_id)

            if status is None:
                return PluginResult(success=False, error=f"Plugin {plugin_id} not found")

            return PluginResult(success=True, data=status)

        except Exception as e:
            logger.error(f"Error getting plugin status for {plugin_id}: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get plugin status: {str(e)}")

    @kernel_function(
        name="get_all_plugins_status", description="Get status of all registered plugins"
    )
    async def get_all_plugins_status(self) -> PluginResult:
        """Get all plugins status."""
        try:
            status = self._factory.get_all_plugins_status()

            # Calculate summary
            total = len(status)
            loaded = sum(1 for s in status.values() if s and s.get("has_instance", False))

            return PluginResult(
                success=True,
                data={
                    "plugins": status,
                    "summary": {
                        "total_plugins": total,
                        "loaded_plugins": loaded,
                        "loading_percentage": (loaded / total * 100) if total > 0 else 0,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting all plugins status: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get plugins status: {str(e)}")

    @kernel_function(name="load_all_plugins", description="Load all registered plugins")
    async def load_all_plugins(self, category: Optional[str] = None) -> PluginResult:
        """Load all plugins."""
        return self._factory.load_all_plugins(category)

    @kernel_function(name="unload_all_plugins", description="Unload all plugins")
    async def unload_all_plugins(self) -> PluginResult:
        """Unload all plugins."""
        return self._factory.unload_all_plugins()

    @kernel_function(
        name="execute_plugin_function", description="Execute a function from a loaded plugin"
    )
    async def execute_plugin_function(
        self, plugin_id: str, function_name: str, **kwargs
    ) -> PluginResult:
        """Execute plugin function."""
        return self._factory.execute_plugin_function(plugin_id, function_name, **kwargs)

    @kernel_function(name="get_plugin_categories", description="Get plugins organized by category")
    async def get_plugin_categories(self) -> PluginResult:
        """Get plugin categories."""
        try:
            categories = self._factory.get_plugin_categories()

            return PluginResult(
                success=True,
                data={
                    "categories": categories,
                    "category_count": len(categories),
                    "total_plugins": sum(len(plugins) for plugins in categories.values()),
                },
            )

        except Exception as e:
            logger.error(f"Error getting plugin categories: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get plugin categories: {str(e)}")

    @kernel_function(
        name="create_plugin_snapshot", description="Create snapshot of plugin factory state"
    )
    async def create_plugin_snapshot(self) -> PluginResult:
        """Create plugin snapshot."""
        try:
            snapshot = self._factory.create_plugin_snapshot()

            return PluginResult(success=True, data=snapshot)

        except Exception as e:
            logger.error(f"Error creating plugin snapshot: {str(e)}")
            return PluginResult(success=False, error=f"Failed to create plugin snapshot: {str(e)}")

    @kernel_function(name="save_plugin_registry", description="Save plugin registry to file")
    async def save_plugin_registry(self) -> PluginResult:
        """Save plugin registry."""
        return self._factory.save_plugin_registry()
