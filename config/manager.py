"""
Configuration manager for centralized configuration access
"""
import os
import yaml
import json
from pathlib import Path
from typing import Any, Dict, Optional, Union
from datetime import datetime
import logging
from threading import Lock

from .loader import ConfigLoader
from .models import AppConfig, Environment

logger = logging.getLogger(__name__)


class ConfigManager:
    """Central configuration manager with caching and validation"""
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.loader = ConfigLoader()
            self._config = None
            self._validated_config = None
            self._feature_flags = None
            self._agent_configs = {}
            self._initialized = True
    
    def initialize(self, env: Optional[str] = None, config_path: Optional[str] = None):
        """Initialize configuration manager"""
        if config_path:
            # Load from specific path
            self._config = self.loader.load_yaml(config_path)
        else:
            # Load environment configuration
            self._config = self.loader.get_environment_config(env)
        
        # Validate configuration
        self._validated_config = self._validate_config(self._config)
        
        # Load feature flags
        self._feature_flags = self.loader.load_yaml(
            Path(__file__).parent / "feature-flags.yaml"
        )
        
        # Load agent configurations
        self._load_agent_configurations()
        
        logger.info(f"Configuration initialized for environment: {self.environment}")
        return self
    
    def _validate_config(self, config: Dict[str, Any]) -> AppConfig:
        """Validate configuration using Pydantic models"""
        try:
            # Convert environment string to Enum
            env_str = config.get('environment', 'development')
            config['environment'] = Environment(env_str.lower())
            
            # Create AppConfig instance
            validated = AppConfig(**config)
            return validated
        except Exception as e:
            logger.error(f"Configuration validation failed: {e}")
            raise
    
    def _load_agent_configurations(self):
        """Load all agent configurations"""
        agent_config_dir = Path(__file__).parent / "agent-configurations"
        
        for config_file in agent_config_dir.glob("*.yaml"):
            agent_type = config_file.stem
            self._agent_configs[agent_type] = self.loader.load_yaml(config_file)
    
    @property
    def environment(self) -> Environment:
        """Get current environment"""
        return self._validated_config.environment if self._validated_config else Environment.DEVELOPMENT
    
    @property
    def config(self) -> AppConfig:
        """Get validated configuration"""
        if self._validated_config is None:
            raise RuntimeError("Configuration manager not initialized")
        return self._validated_config
    
    @property
    def raw_config(self) -> Dict[str, Any]:
        """Get raw configuration dictionary"""
        if self._config is None:
            raise RuntimeError("Configuration manager not initialized")
        return self._config
    
    def get_agent_config(self, agent_type: str) -> Dict[str, Any]:
        """Get configuration for specific agent type"""
        if agent_type not in self._agent_configs:
            raise KeyError(f"Configuration not found for agent type: {agent_type}")
        return self._agent_configs[agent_type]
    
    def get_feature_flag(self, feature_name: str) -> Optional[Dict[str, Any]]:
        """Get feature flag configuration"""
        if self._feature_flags is None:
            return None
        
        features = self._feature_flags.get('features', {})
        return features.get(feature_name)
    
    def is_feature_enabled(self, feature_name: str, 
                          user_id: Optional[str] = None,
                          context: Optional[Dict] = None) -> bool:
        """Check if a feature is enabled for specific user/context"""
        feature = self.get_feature_flag(feature_name)
        
        if not feature:
            logger.warning(f"Feature flag not found: {feature_name}")
            return False
        
        # Basic enabled check
        if not feature.get('enabled', False):
            return False
        
        # Environment check
        current_env = self.environment.value
        allowed_envs = feature.get('environments', [])
        if allowed_envs and current_env not in allowed_envs:
            return False
        
        # Rollout percentage check
        rollout_percentage = feature.get('rollout_percentage', 0)
        if rollout_percentage < 100 and user_id:
            # Simple hash-based rollout
            user_hash = hash(f"{user_id}{feature_name}") % 100
            if user_hash >= rollout_percentage:
                return False
        
        # Target users check
        target_users = feature.get('target_users', [])
        if target_users and user_id not in target_users:
            return False
        
        # A/B testing check
        ab_test = feature.get('ab_test', {})
        if ab_test.get('enabled', False) and user_id:
            variant = self._get_ab_test_variant(feature_name, user_id, ab_test)
            if variant != 'control':
                # For now, only 'control' variant means disabled
                # In real implementation, you'd check variant-specific logic
                return False
        
        return True
    
    def _get_ab_test_variant(self, feature_name: str, user_id: str, 
                            ab_test_config: Dict) -> str:
        """Determine A/B test variant for user"""
        variants = ab_test_config.get('variants', [])
        if not variants:
            return 'control'
        
        # Simple consistent hashing for variant assignment
        hash_val = hash(f"{feature_name}{user_id}") % 100
        cumulative_weight = 0
        
        for variant in variants:
            cumulative_weight += variant.get('weight', 0)
            if hash_val < cumulative_weight:
                return variant.get('name', 'control')
        
        return 'control'
    
    def get_database_url(self) -> str:
        """Get database connection URL"""
        db_config = self.config.database
        
        if db_config.type == "sqlite":
            return f"sqlite:///{db_config.path}"
        elif db_config.type == "postgresql":
            ssl_mode = f"?sslmode={db_config.ssl_mode}" if db_config.ssl_mode else ""
            return (
                f"postgresql://{db_config.user}:{db_config.password}"
                f"@{db_config.host}:{db_config.port}/{db_config.name}{ssl_mode}"
            )
        else:
            raise ValueError(f"Unsupported database type: {db_config.type}")
    
    def get_redis_url(self) -> Optional[str]:
        """Get Redis connection URL"""
        cache_config = self.raw_config.get('cache', {})
        
        if cache_config.get('type') != 'redis':
            return None
        
        host = cache_config.get('host', 'localhost')
        port = cache_config.get('port', 6379)
        password = cache_config.get('password')
        
        if password:
            return f"redis://:{password}@{host}:{port}/0"
        else:
            return f"redis://{host}:{port}/0"
    
    def reload(self):
        """Reload all configurations"""
        logger.info("Reloading configurations...")
        self.initialize()
    
    def get_all_configs(self) -> Dict[str, Any]:
        """Get all configurations (for debugging/administration)"""
        return {
            "environment": self.environment.value,
            "app_config": self.config.dict(),
            "feature_flags": self._feature_flags,
            "agent_configs": list(self._agent_configs.keys()),
            "loaded_at": datetime.now().isoformat()
        }
    
    def update_config(self, section: str, updates: Dict[str, Any]) -> bool:
        """Update configuration dynamically (for admin purposes)"""
        # Note: In production, you'd want to persist changes to storage
        # and have proper access controls
        
        if self._config is None:
            return False
        
        if section not in self._config:
            self._config[section] = {}
        
        self._config[section].update(updates)
        
        # Re-validate configuration
        try:
            self._validated_config = self._validate_config(self._config)
            logger.info(f"Configuration section '{section}' updated successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to update configuration: {e}")
            # Revert changes
            for key in updates:
                if key in self._config[section]:
                    del self._config[section][key]
            return False


# Global configuration instance
config_manager = ConfigManager()