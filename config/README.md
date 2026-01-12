# VectraBank Configuration Management

Enterprise-grade configuration management for the VectraBank Multi-Agent RAG System.

## Overview

This module provides a robust configuration management system with:
- Environment-specific configurations
- Feature flag management
- Agent-specific configurations
- Validation using JSON schemas
- Encryption for sensitive values
- Hot-reload capabilities

## Structure
config/
├── init.py # Module exports
├── loader.py # Configuration loader with caching
├── manager.py # Central configuration manager
├── models.py # Pydantic models for validation
├── utils.py # Utility functions
├── main.py # CLI interface
├── base.yaml # Base configuration
├── feature-flags.yaml # Feature flag definitions
├── environments/ # Environment-specific configs
│ ├── development.yaml
│ ├── staging.yaml
│ └── production.yaml
└── agent-configurations/ # Agent-specific configs
├── orchestration.yaml
├── customer-service.yaml
└── compliance.yaml


## Usage

### Basic Usage

```python
from config.manager import config_manager

# Initialize with environment
config_manager.initialize("development")

# Access configuration
app_config = config_manager.config
azure_config = config_manager.config.azure
db_url = config_manager.get_database_url()

# Check feature flags
if config_manager.is_feature_enabled("voice_assistant", user_id="user123"):
    # Enable voice features
    pass

# Get agent configuration
agent_config = config_manager.get_agent_config("customer_service")

CLI Interface
bash
# Validate configurations
python -m config validate

# Show current configuration
python -m config show --section azure --mask

# Check feature flag
python -m config feature multilingual_support --user alice

# Generate template
python -m config template environment --output my_config.yaml
Setup Environments
bash
# Setup development environment
python scripts/setup_config.py development

# Setup all environments
python scripts/setup_config.py --all
Configuration Files
Base Configuration (base.yaml)
Contains default values for all environments. Environment-specific files override these values.

Environment Configurations
development.yaml: Local development settings

staging.yaml: Staging environment settings

production.yaml: Production environment settings

Feature Flags (feature-flags.yaml)
Control feature rollout with:

Percentage-based rollout

User targeting

A/B testing

Environment restrictions

Dependency management

Agent Configurations
orchestration.yaml: Orchestrator, router, and workflow settings

customer-service.yaml: Customer-facing agent settings

compliance.yaml: Compliance and fraud detection settings

Security
Sensitive Values
Sensitive values should be:

Stored in environment variables

Referenced in config using ${VARIABLE_NAME} syntax

Encrypted using ConfigEncryption for file storage

Example Encryption
python
from config.utils import ConfigEncryption

encryption = ConfigEncryption()
encrypted = encryption.encrypt("my_secret")
decrypted = encryption.decrypt(encrypted)
Validation
Configurations are validated against JSON schemas in config/schemas/. To validate:

python
from config.utils import validate_config_file

is_valid = validate_config_file("config/environments/development.yaml")
Best Practices
Never commit secrets: Use environment variables for secrets

Use feature flags: Control feature rollout in production

Validate configurations: Always validate before deployment

Environment-specific configs: Maintain separate configs for each environment

Version control: Keep configurations in version control (excluding secrets)

Backup: Regularly backup production configurations

Environment Variables
Key environment variables:

VECTRABANK_ENV: Environment (development/staging/production)

JWT_SECRET: JWT signing secret

ENCRYPTION_KEY: Encryption key for sensitive data

Azure service keys (see .env.*.template files)

Troubleshooting
Configuration Not Loading
Check environment variable VECTRABANK_ENV

Verify configuration files exist

Check file permissions

Validation Errors
Check JSON schema compliance

Verify data types match schema

Check for missing required fields

Feature Flags Not Working
Verify feature is enabled

Check rollout percentage

Verify environment restrictions

Check user targeting rules