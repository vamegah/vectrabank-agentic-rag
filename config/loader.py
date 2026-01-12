"""
Configuration loader with validation and hot-reload support
"""
import os
import yaml
import json
from pathlib import Path
from typing import Any, Dict, Optional, Union
import hashlib
import time
from threading import Lock
import jsonschema
from deepdiff import DeepDiff
import logging

logger = logging.getLogger(__name__)


class ConfigLoader:
    """Advanced configuration loader with caching and validation"""
    
    _instance = None
    _lock = Lock()
    _config_cache = {}
    _config_hash = {}
    _last_modified = {}
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if not self._initialized:
            self.config_dir = Path(__file__).parent
            self.schema_dir = self.config_dir / "schemas"
            self._initialized = True
    
    def load_yaml(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """Load YAML configuration file with caching"""
        file_path = Path(file_path)
        
        # Check if file exists
        if not file_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {file_path}")
        
        # Check modification time for hot-reload
        current_mtime = file_path.stat().st_mtime
        file_hash = self._get_file_hash(file_path)
        
        if (file_path in self._config_cache and 
            file_path in self._last_modified and
            current_mtime == self._last_modified[file_path] and
            file_hash == self._config_hash.get(file_path)):
            return self._config_cache[file_path]
        
        # Load and cache
        with open(file_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Validate with schema if exists
        self._validate_config(file_path.name, config)
        
        # Cache the config
        self._config_cache[file_path] = config
        self._last_modified[file_path] = current_mtime
        self._config_hash[file_path] = file_hash
        
        logger.debug(f"Loaded configuration from {file_path}")
        return config
    
    def _get_file_hash(self, file_path: Path) -> str:
        """Generate hash of file contents"""
        with open(file_path, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()
    
    def _validate_config(self, filename: str, config: Dict[str, Any]):
        """Validate configuration against JSON schema"""
        schema_file = self.schema_dir / f"{filename.replace('.yaml', '.json')}"
        
        if schema_file.exists():
            with open(schema_file, 'r') as f:
                schema = json.load(f)
            
            try:
                jsonschema.validate(config, schema)
            except jsonschema.ValidationError as e:
                logger.error(f"Configuration validation failed for {filename}: {e}")
                raise
    
    def get_environment_config(self, env: Optional[str] = None) -> Dict[str, Any]:
        """Get environment-specific configuration"""
        if env is None:
            env = os.getenv("VECTRABANK_ENV", "development")
        
        env_file = self.config_dir / "environments" / f"{env}.yaml"
        base_config = self.load_yaml(self.config_dir / "base.yaml")
        env_config = self.load_yaml(env_file)
        
        # Merge configurations (environment overrides base)
        config = self._deep_merge(base_config, env_config)
        
        # Inject environment variables
        config = self._inject_env_vars(config)
        
        return config
    
    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Deep merge two dictionaries"""
        result = base.copy()
        
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def _inject_env_vars(self, config: Dict) -> Dict:
        """Inject environment variables into configuration"""
        def _process(value: Any) -> Any:
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_var = value[2:-1]
                return os.getenv(env_var, "")
            elif isinstance(value, dict):
                return {k: _process(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [_process(item) for item in value]
            else:
                return value
        
        return _process(config)
    
    def watch_config(self, file_path: Path, callback):
        """Watch configuration file for changes (simplified version)"""
        # In production, would use watchdog or similar
        def check_for_changes():
            last_hash = self._config_hash.get(file_path)
            current_hash = self._get_file_hash(file_path)
            
            if last_hash != current_hash:
                logger.info(f"Configuration changed: {file_path}")
                new_config = self.load_yaml(file_path)
                callback(new_config)
        
        return check_for_changes