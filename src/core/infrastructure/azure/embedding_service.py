# Embedding Service
"""Service for generating embeddings using Azure OpenAI"""
import os
from typing import List, Optional, Dict, Any
from openai import AsyncAzureOpenAI
import logging

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Service for generating text embeddings"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        api_key = config.get("api_key") if config else os.getenv("AZURE_OPENAI_API_KEY")
        endpoint = config.get("endpoint") if config else os.getenv("AZURE_OPENAI_ENDPOINT")
        deployment = config.get("deployment") if config else os.getenv("AZURE_OPENAI_EMBEDDING_DEPLOYMENT_NAME", "text-embedding-ada-002")
        api_version = config.get("api_version") if config else os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        
        self.client = AsyncAzureOpenAI(
            api_key=api_key,
            api_version=api_version,
            azure_endpoint=endpoint
        )
        self.deployment = deployment
        
        logger.info(f"Embedding Service initialized: {deployment}")
    
    async def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for single text"""
        try:
            response = await self.client.embeddings.create(
                input=text,
                model=self.deployment
            )
            return response.data[0].embedding
        except Exception as e:
            logger.error(f"Embedding generation error: {e}")
            return []
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts"""
        try:
            response = await self.client.embeddings.create(
                input=texts,
                model=self.deployment
            )
            return [item.embedding for item in response.data]
        except Exception as e:
            logger.error(f"Batch embedding error: {e}")
            return []
