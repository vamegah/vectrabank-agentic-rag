#!/usr/bin/env python3
"""
VectraBank Configuration Setup Script
Initialize configuration for different environments
"""
import os
import sys
import shutil
from pathlib import Path
import yaml
import json

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from config.utils import ConfigEncryption


def setup_environment(env_name: str, force: bool = False):
    """Setup configuration for specific environment"""
    config_dir = project_root / "config"
    env_dir = config_dir / "environments"
    env_file = env_dir / f"{env_name}.yaml"
    
    print(f"\nSetting up {env_name.upper()} environment...")
    
    # Check if environment file already exists
    if env_file.exists() and not force:
        print(f"Environment file already exists: {env_file}")
        response = input("Overwrite? (y/n): ")
        if response.lower() != 'y':
            print("Setup cancelled.")
            return
    
    # Create template from base
    with open(config_dir / "base.yaml", 'r') as f:
        base_config = yaml.safe_load(f)
    
    # Create environment-specific configuration
    env_config = {
        "environment": env_name,
        "app": {
            "debug": env_name == "development",
            "log_level": "DEBUG" if env_name == "development" else "INFO"
        }
    }
    
    # Merge with base
    def deep_merge(base, override):
        for key, value in override.items():
            if key in base and isinstance(base[key], dict) and isinstance(value, dict):
                base[key] = deep_merge(base[key], value)
            else:
                base[key] = value
        return base
    
    final_config = deep_merge(base_config, env_config)
    
    # Write environment file
    with open(env_file, 'w') as f:
        yaml.dump(final_config, f, default_flow_style=False, sort_keys=False)
    
    print(f"Created environment file: {env_file}")
    
    # Generate .env file template
    generate_env_file(env_name)
    
    print(f"\n{env_name.upper()} environment setup complete!")
    print("\nNext steps:")
    print(f"1. Edit {env_file} with your environment-specific values")
    print(f"2. Update .env.{env_name} with your secrets")
    print(f"3. Run 'python -m config validate' to check your configuration")


def generate_env_file(env_name: str):
    """Generate .env file template for environment"""
    env_template = project_root / f".env.{env_name}.template"
    
    # Common environment variables
    env_vars = [
        "# VectraBank Environment Variables",
        f"VECTRABANK_ENV={env_name}",
        "",
        "# Azure Configuration",
        "AZURE_SUBSCRIPTION_ID=",
        "AZURE_AI_SERVICES_ENDPOINT=",
        "AZURE_AI_SERVICES_KEY=",
        "AZURE_AI_SEARCH_ENDPOINT=",
        "AZURE_AI_SEARCH_KEY=",
        "AZURE_COSMOS_ENDPOINT=",
        "AZURE_COSMOS_KEY=",
        "AZURE_SERVICE_BUS_CONNECTION=",
        "AZURE_STORAGE_CONNECTION=",
        "AZURE_OPENAI_ENDPOINT=",
        "AZURE_OPENAI_KEY=",
        "",
        "# Security",
        f"JWT_SECRET={env_name}_secret_key_change_in_production",
        f"ENCRYPTION_KEY={env_name}_encryption_key_32_bytes_long",
        "",
        "# Database (if not using defaults)",
        "DB_HOST=localhost",
        "DB_PORT=5432",
        "DB_NAME=vectrabank_" + env_name,
        "DB_USER=postgres",
        "DB_PASSWORD=",
        "",
        "# Redis (if using)",
        "REDIS_HOST=localhost",
        "REDIS_PORT=6379",
        "REDIS_PASSWORD=",
        "",
        "# External Services",
        "CORE_BANKING_ENDPOINT=",
        "PAYMENT_GATEWAY_ENDPOINT=",
        "COMPLIANCE_ENDPOINT=",
        "",
        "# Monitoring",
        "APPINSIGHTS_CONNECTION_STRING=",
        "SLACK_WEBHOOK=",
        "",
        "# Feature Flags",
        f"CONFIG_ENCRYPTION_KEY={env_name}_encryption_key_for_configs",
    ]
    
    with open(env_template, 'w') as f:
        f.write('\n'.join(env_vars))
    
    print(f"Created environment template: {env_template}")
    
    # Copy to .env if it doesn't exist
    env_file = project_root / ".env"
    if not env_file.exists():
        shutil.copy(env_template, env_file)
        print(f"Copied template to: {env_file}")
    else:
        print(f"Note: .env already exists. Compare with {env_template} for updates.")


def encrypt_sensitive_values():
    """Encrypt sensitive values in configuration"""
    encryption = ConfigEncryption()
    
    # Example: Encrypt a specific value
    # This would be expanded based on actual sensitive fields
    print("Encryption functionality ready.")
    print("Use ConfigEncryption.encrypt() to encrypt sensitive values.")
    
    # Example usage:
    # encrypted = encryption.encrypt("my_secret_value")
    # print(f"Encrypted: {encrypted}")


def create_schemas():
    """Create JSON schemas for configuration validation"""
    schemas_dir = project_root / "config" / "schemas"
    schemas_dir.mkdir(exist_ok=True)
    
    # Base config schema
    base_schema = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "Base Configuration",
        "type": "object",
        "properties": {
            "version": {"type": "string"},
            "project": {"type": "string"},
            "app": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "version": {"type": "string"},
                    "debug": {"type": "boolean"},
                    "log_level": {
                        "type": "string",
                        "enum": ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
                    }
                },
                "required": ["name", "description", "version"]
            }
        },
        "required": ["version", "project", "app"]
    }
    
    with open(schemas_dir / "base_config.json", 'w') as f:
        json.dump(base_schema, f, indent=2)
    
    print(f"Created schema: {schemas_dir / 'base_config.json'}")


def main():
    """Main setup function"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="VectraBank Configuration Setup"
    )
    parser.add_argument(
        "environment",
        choices=["development", "staging", "production"],
        help="Environment to setup"
    )
    parser.add_argument(
        "--force", "-f",
        action="store_true",
        help="Force overwrite existing files"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Setup all environments"
    )
    parser.add_argument(
        "--schemas",
        action="store_true",
        help="Create JSON schemas"
    )
    
    args = parser.parse_args()
    
    if args.schemas:
        create_schemas()
        return
    
    if args.all:
        for env in ["development", "staging", "production"]:
            setup_environment(env, args.force)
    else:
        setup_environment(args.environment, args.force)


if __name__ == "__main__":
    main()