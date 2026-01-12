"""
Base interfaces and abstract classes for Semantic Kernel plugins.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, TypeVar
from pydantic import BaseModel, Field
from semantic_kernel.functions.kernel_function_decorator import kernel_function

T = TypeVar("T")


class BasePluginConfig(BaseModel):
    """Base configuration for all plugins."""

    name: str = Field(..., description="Plugin name")
    description: str = Field(..., description="Plugin description")
    version: str = Field("1.0.0", description="Plugin version")
    enabled: bool = Field(True, description="Whether plugin is enabled")


class PluginResult(BaseModel):
    """Standard result structure for plugin operations."""

    success: bool = Field(..., description="Operation success status")
    data: Optional[Any] = Field(None, description="Result data")
    error: Optional[str] = Field(None, description="Error message if any")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class BasePlugin(ABC):
    """Abstract base class for all plugins."""

    def __init__(self, config: BasePluginConfig):
        self.config = config
        self._functions = self._register_functions()

    @abstractmethod
    def _register_functions(self) -> Dict[str, Any]:
        """Register all plugin functions."""
        pass

    def get_functions(self) -> Dict[str, Any]:
        """Get all registered functions."""
        return self._functions

    def validate_input(self, input_data: Dict[str, Any], required_fields: List[str]) -> bool:
        """Validate input data contains required fields."""
        return all(field in input_data for field in required_fields)
