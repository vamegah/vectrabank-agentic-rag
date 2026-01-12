"""
Configuration utility functions
"""
import os
import json
import yaml
from pathlib import Path
from typing import Any, Dict, Optional, Union
import logging
from cryptography.fernet import Fernet
import base64

logger = logging.getLogger(__name__)


class ConfigEncryption:
    """Handle encryption/decryption of sensitive configuration values"""
    
    def __init__(self, encryption_key: Optional[str] = None):
        if encryption_key:
            # Use provided key
            key = base64.urlsafe_b64encode(encryption_key.encode()[:32].ljust(32))
        else:
            # Generate or load from environment
            key_env = os.getenv("CONFIG_ENCRYPTION_KEY")
            if key_env:
                key = base64.urlsafe_b64encode(key_env.encode()[:32].ljust(32))
            else:
                # Generate new key (for development only)
                key = Fernet.generate_key()
                logger.warning("Generated new encryption key. Set CONFIG_ENCRYPTION_KEY for production.")
        
        self.cipher = Fernet(key)
    
    def encrypt(self, plaintext: str) -> str:
        """Encrypt a string"""
        return self.cipher.encrypt(plaintext.encode()).decode()
    
    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a string"""
        return self.cipher.decrypt(ciphertext.encode()).decode()
    
    def encrypt_config_value(self, config: Dict[str, Any], path: str) -> bool:
        """Encrypt a specific configuration value"""
        try:
            keys = path.split('.')
            current = config
            
            # Navigate to the parent
            for key in keys[:-1]:
                if key not in current:
                    current[key] = {}
                current = current[key]
            
            last_key = keys[-1]
            if last_key in current and isinstance(current[last_key], str):
                current[last_key] = self.encrypt(current[last_key])
                return True
        except Exception as e:
            logger.error(f"Failed to encrypt config value at {path}: {e}")
        
        return False
    
    def decrypt_config_value(self, config: Dict[str, Any], path: str) -> bool:
        """Decrypt a specific configuration value"""
        try:
            keys = path.split('.')
            current = config
            
            # Navigate to the value
            for key in keys[:-1]:
                if key not in current:
                    return False
                current = current[key]
            
            last_key = keys[-1]
            if last_key in current and isinstance(current[last_key], str):
                current[last_key] = self.decrypt(current[last_key])
                return True
        except Exception as e:
            logger.error(f"Failed to decrypt config value at {path}: {e}")
        
        return False


class ConfigTemplateGenerator:
    """Generate configuration templates from schemas"""
    
    def __init__(self, schema_dir: Union[str, Path]):
        self.schema_dir = Path(schema_dir)
    
    def generate_template(self, config_type: str, 
                         include_comments: bool = True) -> Dict[str, Any]:
        """Generate configuration template from schema"""
        schema_file = self.schema_dir / f"{config_type}.json"
        
        if not schema_file.exists():
            raise FileNotFoundError(f"Schema not found: {schema_file}")
        
        with open(schema_file, 'r') as f:
            schema = json.load(f)
        
        return self._generate_from_schema(schema, include_comments)
    
    def _generate_from_schema(self, schema: Dict[str, Any], 
                             include_comments: bool) -> Dict[str, Any]:
        """Recursively generate template from JSON schema"""
        if 'type' not in schema:
            return {}
        
        if schema['type'] == 'object':
            result = {}
            
            if 'properties' in schema:
                for prop_name, prop_schema in schema['properties'].items():
                    # Add comment if available
                    if include_comments and 'description' in prop_schema:
                        comment = f"# {prop_schema['description']}"
                        if 'default' in prop_schema:
                            comment += f" (default: {prop_schema['default']})"
                        result[f"# {prop_name}"] = comment
                    
                    # Generate value
                    result[prop_name] = self._generate_from_schema(
                        prop_schema, include_comments
                    )
            
            return result
        
        elif schema['type'] == 'array':
            if 'items' in schema:
                return [self._generate_from_schema(schema['items'], include_comments)]
            else:
                return []
        
        else:  # string, number, boolean, etc.
            if 'default' in schema:
                return schema['default']
            elif 'enum' in schema and schema['enum']:
                return schema['enum'][0]
            elif schema['type'] == 'string':
                return ""
            elif schema['type'] == 'number' or schema['type'] == 'integer':
                return 0
            elif schema['type'] == 'boolean':
                return False
            else:
                return None


def export_config_to_env(config: Dict[str, Any], prefix: str = "VECTRABANK"):
    """Export configuration to environment variables"""
    env_vars = {}
    
    def _flatten_dict(d: Dict[str, Any], parent_key: str = ''):
        for k, v in d.items():
            new_key = f"{parent_key}_{k}" if parent_key else k
            if isinstance(v, dict):
                _flatten_dict(v, new_key)
            else:
                env_key = f"{prefix}_{new_key}".upper()
                env_vars[env_key] = str(v)
    
    _flatten_dict(config)
    return env_vars


def mask_sensitive_config(config: Dict[str, Any], 
                         sensitive_keys: Optional[list] = None) -> Dict[str, Any]:
    """Mask sensitive configuration values for logging"""
    if sensitive_keys is None:
        sensitive_keys = ['key', 'password', 'secret', 'token', 'credential']
    
    def _mask_value(value: Any) -> Any:
        if isinstance(value, str) and any(keyword in value.lower() 
                                         for keyword in sensitive_keys):
            return "********"
        return value
    
    def _process_dict(d: Dict[str, Any]) -> Dict[str, Any]:
        result = {}
        for k, v in d.items():
            if isinstance(v, dict):
                result[k] = _process_dict(v)
            elif isinstance(v, list):
                result[k] = [_process_dict(item) if isinstance(item, dict) 
                           else _mask_value(item) for item in v]
            else:
                result[k] = _mask_value(v)
        return result
    
    return _process_dict(config)


def validate_config_file(file_path: Union[str, Path], 
                        schema_file: Optional[Union[str, Path]] = None) -> bool:
    """Validate a configuration file against its schema"""
    import jsonschema
    
    file_path = Path(file_path)
    
    if not file_path.exists():
        logger.error(f"Config file not found: {file_path}")
        return False
    
    # Load configuration
    with open(file_path, 'r') as f:
        if file_path.suffix == '.yaml':
            config = yaml.safe_load(f)
        elif file_path.suffix == '.json':
            config = json.load(f)
        else:
            logger.error(f"Unsupported config file format: {file_path.suffix}")
            return False
    
    # Find schema file
    if schema_file is None:
        schema_file = file_path.parent / "schemas" / f"{file_path.stem}.json"
    
    if not Path(schema_file).exists():
        logger.warning(f"No schema found for validation: {schema_file}")
        return True  # No schema, consider valid
    
    # Load and validate against schema
    with open(schema_file, 'r') as f:
        schema = json.load(f)
    
    try:
        jsonschema.validate(config, schema)
        logger.info(f"Config file validated successfully: {file_path}")
        return True
    except jsonschema.ValidationError as e:
        logger.error(f"Config validation failed for {file_path}: {e}")
        return False