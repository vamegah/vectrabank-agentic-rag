"""
Pydantic models for configuration validation
"""
from pydantic import BaseModel, Field, validator, HttpUrl, conint, constr
from typing import List, Optional, Dict, Any, Union
from enum import Enum
import re


class Environment(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class AgentType(str, Enum):
    ORCHESTRATION = "orchestration"
    CUSTOMER_SERVICE = "customer_service"
    COMPLIANCE = "compliance"
    FRAUD = "fraud_detection"
    KNOWLEDGE = "knowledge"


class AzureConfig(BaseModel):
    """Azure services configuration"""
    subscription_id: Optional[str] = Field(None, description="Azure subscription ID")
    resource_group: str = Field(..., description="Azure resource group")
    location: str = Field("eastus", description="Azure region")
    
    # AI Services
    ai_services: Dict[str, Any] = Field(default_factory=dict)
    ai_search: Dict[str, Any] = Field(default_factory=dict)
    cosmos_db: Dict[str, Any] = Field(default_factory=dict)
    service_bus: Dict[str, Any] = Field(default_factory=dict)
    storage: Dict[str, Any] = Field(default_factory=dict)
    openai: Dict[str, Any] = Field(default_factory=dict)
    
    @validator('location')
    def validate_azure_region(cls, v):
        valid_regions = [
            'eastus', 'eastus2', 'westus', 'westus2', 
            'centralus', 'northcentralus', 'southcentralus',
            'westeurope', 'northeurope', 'uksouth', 'ukwest',
            'southeastasia', 'eastasia', 'australiaeast', 'australiasoutheast'
        ]
        if v not in valid_regions:
            raise ValueError(f"Invalid Azure region. Must be one of: {valid_regions}")
        return v


class DatabaseConfig(BaseModel):
    """Database configuration"""
    type: str = Field(..., description="Database type")
    host: Optional[str] = Field(None, description="Database host")
    port: Optional[int] = Field(None, ge=1, le=65535, description="Database port")
    name: str = Field(..., description="Database name")
    user: Optional[str] = Field(None, description="Database user")
    password: Optional[str] = Field(None, description="Database password")
    
    # PostgreSQL specific
    ssl_mode: Optional[str] = Field("prefer", description="SSL mode")
    pool_size: int = Field(10, ge=1, le=100, description="Connection pool size")
    max_overflow: int = Field(20, ge=0, description="Max overflow connections")
    
    @validator('type')
    def validate_db_type(cls, v):
        valid_types = ['sqlite', 'postgresql', 'mysql', 'cosmosdb']
        if v not in valid_types:
            raise ValueError(f"Invalid database type. Must be one of: {valid_types}")
        return v


class SecurityConfig(BaseModel):
    """Security configuration"""
    auth_required: bool = Field(True, description="Authentication required")
    jwt_secret: str = Field(..., min_length=32, description="JWT secret key")
    encryption_key: str = Field(..., min_length=32, description="Encryption key")
    token_expiry_hours: int = Field(24, ge=1, le=720, description="Token expiry in hours")
    
    # Rate limiting
    rate_limit_per_user: int = Field(100, ge=1, description="Requests per minute per user")
    
    # Azure AD B2C (optional)
    azure_ad_b2c: Optional[Dict[str, Any]] = Field(None, description="Azure AD B2C configuration")
    
    @validator('jwt_secret', 'encryption_key')
    def validate_key_length(cls, v, field):
        if len(v) < 32:
            raise ValueError(f"{field.name} must be at least 32 characters long")
        return v


class AgentConfig(BaseModel):
    """Base agent configuration"""
    name: str = Field(..., min_length=1, max_length=100, description="Agent name")
    description: str = Field(..., min_length=1, max_length=500, description="Agent description")
    enabled: bool = Field(True, description="Agent enabled status")
    max_concurrent_tasks: int = Field(10, ge=1, le=100, description="Max concurrent tasks")
    timeout_seconds: int = Field(30, ge=1, le=300, description="Timeout in seconds")
    
    # Retry policy
    retry_policy: Dict[str, Any] = Field(
        default_factory=lambda: {
            "max_retries": 3,
            "retry_delay": 1.0,
            "exponential_backoff": True
        }
    )
    
    @validator('name')
    def validate_agent_name(cls, v):
        if not re.match(r'^[a-zA-Z0-9_\s]+$', v):
            raise ValueError("Agent name can only contain letters, numbers, spaces, and underscores")
        return v


class RAGConfig(BaseModel):
    """RAG configuration"""
    embedding_model: str = Field("text-embedding-ada-002", description="Embedding model")
    embedding_dimension: int = Field(1536, description="Embedding dimension")
    chunk_size: int = Field(1000, ge=100, le=5000, description="Chunk size")
    chunk_overlap: int = Field(200, ge=0, le=1000, description="Chunk overlap")
    top_k: int = Field(5, ge=1, le=50, description="Number of results to retrieve")
    similarity_threshold: float = Field(0.7, ge=0.0, le=1.0, description="Similarity threshold")
    
    # Advanced settings
    rerank_enabled: bool = Field(False, description="Enable reranking")
    cache_embeddings: bool = Field(True, description="Cache embeddings")
    hybrid_search: bool = Field(False, description="Enable hybrid search")
    
    @validator('chunk_overlap')
    def validate_chunk_overlap(cls, v, values):
        if 'chunk_size' in values and v >= values['chunk_size']:
            raise ValueError("chunk_overlap must be less than chunk_size")
        return v


class MonitoringConfig(BaseModel):
    """Monitoring configuration"""
    enabled: bool = Field(True, description="Enable monitoring")
    metrics_port: int = Field(9090, ge=1024, le=65535, description="Metrics port")
    traces_enabled: bool = Field(False, description="Enable distributed tracing")
    logs_level: str = Field("INFO", description="Logging level")
    
    # Alerting
    alerting_enabled: bool = Field(False, description="Enable alerting")
    alert_email: Optional[str] = Field(None, description="Alert email")
    slack_webhook: Optional[str] = Field(None, description="Slack webhook URL")
    
    @validator('logs_level')
    def validate_log_level(cls, v):
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f"Invalid log level. Must be one of: {valid_levels}")
        return v.upper()


class FeatureFlag(BaseModel):
    """Feature flag configuration"""
    name: str = Field(..., description="Feature flag name")
    category: str = Field(..., description="Feature category")
    enabled: bool = Field(False, description="Feature enabled status")
    description: str = Field(..., description="Feature description")
    rollout_percentage: int = Field(0, ge=0, le=100, description="Rollout percentage")
    
    # Targeting
    target_users: Optional[List[str]] = Field(None, description="Target user groups")
    environments: Optional[List[Environment]] = Field(None, description="Enabled environments")
    
    # A/B Testing
    ab_test: Optional[Dict[str, Any]] = Field(None, description="A/B testing configuration")
    
    @validator('name')
    def validate_feature_name(cls, v):
        if not re.match(r'^[a-z][a-z0-9_]*$', v):
            raise ValueError("Feature name must be lowercase with underscores")
        return v


class AppConfig(BaseModel):
    """Main application configuration"""
    environment: Environment = Field(..., description="Environment")
    version: str = Field(..., description="Application version")
    
    # Core configurations
    azure: AzureConfig = Field(..., description="Azure configuration")
    database: DatabaseConfig = Field(..., description="Database configuration")
    security: SecurityConfig = Field(..., description="Security configuration")
    monitoring: MonitoringConfig = Field(..., description="Monitoring configuration")
    rag: RAGConfig = Field(..., description="RAG configuration")
    
    # Additional configurations
    agents: Dict[str, Any] = Field(default_factory=dict, description="Agent configurations")
    features: Dict[str, Any] = Field(default_factory=dict, description="Feature flags")
    api: Dict[str, Any] = Field(default_factory=dict, description="API configuration")
    cache: Dict[str, Any] = Field(default_factory=dict, description="Cache configuration")
    
    class Config:
        validate_assignment = True
        extra = "allow"  # Allow extra fields for flexibility