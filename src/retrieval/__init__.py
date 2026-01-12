"""
Retrieval Augmented Generation (RAG) module for VectraBank.
Provides document processing, vector storage, and retrieval strategies.
"""

from .document_processing.chunking_strategies import (
    ChunkingStrategy,
    SemanticChunker,
    FixedSizeChunker,
)
from .document_processing.embedding_generator import EmbeddingGenerator, AzureOpenAIEmbedding
from .document_processing.metadata_extractor import MetadataExtractor, BankingDocumentMetadata
from .vector_store.azure_ai_search import AzureAISearchClient, BankingIndexSchema
from .vector_store.cosmosdb_vector import CosmosDBVectorStore
from .vector_store.cache_manager import CacheManager, RedisCacheManager
from .retrieval_strategies.hybrid_search import HybridSearchStrategy
from .retrieval_strategies.multi_agent_retrieval import MultiAgentRetrievalCoordinator
from .retrieval_strategies.reranking import Reranker, CrossEncoderReranker

__all__ = [
    "ChunkingStrategy",
    "SemanticChunker",
    "FixedSizeChunker",
    "EmbeddingGenerator",
    "AzureOpenAIEmbedding",
    "MetadataExtractor",
    "BankingDocumentMetadata",
    "AzureAISearchClient",
    "BankingIndexSchema",
    "CosmosDBVectorStore",
    "CacheManager",
    "RedisCacheManager",
    "HybridSearchStrategy",
    "MultiAgentRetrievalCoordinator",
    "Reranker",
    "CrossEncoderReranker",
]
