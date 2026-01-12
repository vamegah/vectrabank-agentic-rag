"""
VectraBank Configuration Management Module
Enterprise-grade configuration management with validation and environment support
"""
import os
import yaml
from pathlib import Path
from typing import Any, Dict, Optional
from dataclasses import dataclass, field
from pydantic import BaseModel, Field, validator
from enum import Enum
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)


class Environment(str, Enum):
    """Environment types"""
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


@dataclass
class ConfigMeta:
    """Configuration metadata"""
    version: str = "1.0.0"
    last_updated: str = ""
    environment: Environment = Environment.DEVELOPMENT
    feature_flags: Dict[str, bool] = field(default_factory=dict)