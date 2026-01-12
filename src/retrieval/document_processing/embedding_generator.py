# Embedding generator
"""
Embedding generation using Azure OpenAI and local models.
Supports batch processing, caching, and embedding normalization.
"""

import os
import time
import hashlib
from typing import List, Dict, Any, Optional, Union
from abc import ABC, abstractmethod
import numpy as np
from numpy.linalg import norm
import logging
from tenacity import retry, stop_after_attempt, wait_exponential
from openai import AzureOpenAI
from sentence_transformers import SentenceTransformer
import torch

logger = logging.getLogger(__name__)


class EmbeddingGenerator(ABC):
    """Abstract base class for embedding generators"""

    @abstractmethod
    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for a single text"""
        pass

    @abstractmethod
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts in batch"""
        pass

    def normalize_embedding(self, embedding: List[float]) -> List[float]:
        """Normalize embedding to unit length"""
        arr = np.array(embedding)
        norm = norm(arr)
        if norm > 0:
            arr = arr / norm
        return arr.tolist()

    def calculate_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """Calculate cosine similarity between two embeddings"""
        arr1 = np.array(embedding1)
        arr2 = np.array(embedding2)
        return np.dot(arr1, arr2) / (norm(arr1) * norm(arr2))


class AzureOpenAIEmbedding(EmbeddingGenerator):
    """Azure OpenAI embedding generator"""

    def __init__(
        self,
        api_key: str = None,
        endpoint: str = None,
        deployment_name: str = "text-embedding-ada-002",
        api_version: str = "2023-05-15",
        dimensions: int = 1536,
    ):
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
        self.endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.deployment_name = deployment_name
        self.api_version = api_version
        self.dimensions = dimensions

        self.client = AzureOpenAI(
            api_key=self.api_key, api_version=self.api_version, azure_endpoint=self.endpoint
        )

        # Embedding cache
        self.cache = {}
        self.cache_hits = 0
        self.cache_misses = 0

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using Azure OpenAI"""
        # Check cache
        text_hash = hashlib.md5(text.encode()).hexdigest()
        if text_hash in self.cache:
            self.cache_hits += 1
            return self.cache[text_hash]

        self.cache_misses += 1
        try:
            response = self.client.embeddings.create(model=self.deployment_name, input=text)

            embedding = response.data[0].embedding

            # Cache the result
            self.cache[text_hash] = embedding

            # Normalize embedding
            embedding = self.normalize_embedding(embedding)

            return embedding

        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings in batches"""
        embeddings = []
        batch_size = 16  # Azure OpenAI batch limit

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            batch_embeddings = []

            for text in batch:
                embedding = self.generate_embedding(text)
                batch_embeddings.append(embedding)

            embeddings.extend(batch_embeddings)

            # Avoid rate limiting
            if i + batch_size < len(texts):
                time.sleep(0.1)

        return embeddings

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            "cache_size": len(self.cache),
            "cache_hits": self.cache_hits,
            "cache_misses": self.cache_misses,
            "hit_rate": (
                self.cache_hits / (self.cache_hits + self.cache_misses)
                if (self.cache_hits + self.cache_misses) > 0
                else 0
            ),
        }


class LocalEmbeddingModel(EmbeddingGenerator):
    """Local embedding model using Sentence Transformers"""

    def __init__(
        self, model_name: str = "all-MiniLM-L6-v2", device: str = None, normalize: bool = True
    ):
        self.model_name = model_name
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.normalize = normalize

        logger.info(f"Loading local embedding model: {model_name} on {self.device}")
        self.model = SentenceTransformer(model_name, device=self.device)

        # Performance optimization
        if torch.cuda.is_available():
            self.model = self.model.half()  # Use half precision on GPU

    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using local model"""
        embedding = self.model.encode(
            text, convert_to_tensor=True, normalize_embeddings=self.normalize
        )

        return embedding.cpu().numpy().tolist()

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for batch of texts"""
        embeddings = self.model.encode(
            texts,
            batch_size=32,
            convert_to_tensor=True,
            normalize_embeddings=self.normalize,
            show_progress_bar=False,
        )

        return embeddings.cpu().numpy().tolist()

    def get_model_info(self) -> Dict[str, Any]:
        """Get information about the model"""
        return {
            "model_name": self.model_name,
            "embedding_dimensions": self.model.get_sentence_embedding_dimension(),
            "device": str(self.device),
            "normalize": self.normalize,
        }


class MultiModalEmbeddingGenerator:
    """Generate embeddings for multiple modalities (text, tables, images)"""

    def __init__(self):
        self.text_embedder = AzureOpenAIEmbedding()

        # For table embeddings
        self.table_embedding_strategies = {
            "schema_only": self._embed_table_schema,
            "data_dense": self._embed_table_data_dense,
            "hybrid": self._embed_table_hybrid,
        }

    def generate_table_embedding(
        self, table_data: List[Dict[str, Any]], strategy: str = "hybrid"
    ) -> List[float]:
        """Generate embedding for tabular data"""
        if strategy not in self.table_embedding_strategies:
            raise ValueError(f"Unknown strategy: {strategy}")

        return self.table_embedding_strategies[strategy](table_data)

    def _embed_table_schema(self, table_data: List[Dict[str, Any]]) -> List[float]:
        """Embed only the table schema"""
        if not table_data:
            return [0.0] * 1536

        # Extract column names and types
        first_row = table_data[0]
        schema_text = "Columns: " + ", ".join(
            f"{k}: {type(v).__name__}" for k, v in first_row.items()
        )

        return self.text_embedder.generate_embedding(schema_text)

    def _embed_table_data_dense(self, table_data: List[Dict[str, Any]]) -> List[float]:
        """Create dense embedding of table data"""
        if not table_data:
            return [0.0] * 1536

        # Create a text representation of key data points
        data_texts = []
        for i, row in enumerate(table_data[:10]):  # Limit to first 10 rows
            row_text = f"Row {i}: "
            row_text += "; ".join(
                f"{k}={v}" for k, v in row.items() if not isinstance(v, (list, dict))
            )
            data_texts.append(row_text)

        data_summary = " ".join(data_texts)
        return self.text_embedder.generate_embedding(data_summary)

    def _embed_table_hybrid(self, table_data: List[Dict[str, Any]]) -> List[float]:
        """Hybrid embedding combining schema and data"""
        schema_embedding = self._embed_table_schema(table_data)
        data_embedding = self._embed_table_data_dense(table_data)

        # Average the embeddings
        avg_embedding = np.mean([schema_embedding, data_embedding], axis=0)
        return avg_embedding.tolist()
