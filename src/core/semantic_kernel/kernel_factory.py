# Semantic Kernel Factory
"""Factory for creating and configuring Semantic Kernel instances"""
import os
from typing import Optional
from semantic_kernel import Kernel
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion, AzureTextEmbedding
import logging

logger = logging.getLogger(__name__)


class KernelFactory:
    """Factory for creating configured SK Kernel instances"""
    
    _kernel_instance: Optional[Kernel] = None
    
    @classmethod
    def create_kernel(cls, config: Optional[dict] = None) -> Kernel:
        """Create and configure a Semantic Kernel instance"""
        if cls._kernel_instance is not None:
            return cls._kernel_instance
            
        kernel = Kernel()
        
        # Get configuration
        api_key = config.get("api_key") if config else os.getenv("AZURE_OPENAI_API_KEY")
        endpoint = config.get("endpoint") if config else os.getenv("AZURE_OPENAI_ENDPOINT")
        deployment = config.get("deployment") if config else os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "gpt-4-turbo")
        api_version = config.get("api_version") if config else os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        
        # Add Azure OpenAI Chat Completion
        chat_service = AzureChatCompletion(
            service_id="azure_chat",
            deployment_name=deployment,
            endpoint=endpoint,
            api_key=api_key,
            api_version=api_version
        )
        kernel.add_service(chat_service)
        
        # Add Azure OpenAI Embedding
        embedding_deployment = config.get("embedding_deployment") if config else os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME", "text-embedding-ada-002")
        embedding_service = AzureTextEmbedding(
            service_id="azure_embedding",
            deployment_name=embedding_deployment,
            endpoint=endpoint,
            api_key=api_key,
            api_version=api_version
        )
        kernel.add_service(embedding_service)
        
        logger.info(f"Semantic Kernel initialized with deployment: {deployment}")
        
        cls._kernel_instance = kernel
        return kernel
    
    @classmethod
    def reset_kernel(cls):
        """Reset the kernel instance"""
        cls._kernel_instance = None
