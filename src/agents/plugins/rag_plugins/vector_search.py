# Vector search plugin
"""
Vector search plugin for semantic search and retrieval using Azure AI Search.
"""
from typing import Dict, List, Optional, Any, Tuple
import logging
import json
from datetime import datetime
from enum import Enum
import numpy as np
from dataclasses import dataclass, asdict

from pydantic import Field
from agents.plugins import BasePlugin, BasePluginConfig, PluginResult
from semantic_kernel.functions.kernel_function_decorator import kernel_function

logger = logging.getLogger(__name__)


class SearchType(Enum):
    """Types of search operations."""

    VECTOR = "vector"
    HYBRID = "hybrid"
    SEMANTIC = "semantic"
    KEYWORD = "keyword"


@dataclass
class SearchResult:
    """Represents a search result."""

    document_id: str
    content: str
    metadata: Dict[str, Any]
    score: float
    vector_distance: Optional[float] = None
    rerank_score: Optional[float] = None


class VectorSearchConfig(BasePluginConfig):
    """Configuration for vector search plugin."""

    search_service_name: str = Field(..., description="Azure AI Search service name")
    index_name: str = Field(..., description="Search index name")
    embedding_model: str = Field(
        default="text-embedding-ada-002", description="Embedding model to use"
    )
    embedding_dimensions: int = Field(default=1536, description="Dimension of embeddings")
    max_results: int = Field(default=10, description="Maximum results to return")
    similarity_threshold: float = Field(default=0.7, description="Minimum similarity threshold")
    hybrid_search_weight: float = Field(
        default=0.5, description="Weight for hybrid search (0=vector, 1=text)"
    )
    enable_reranking: bool = Field(default=True, description="Enable cross-encoder reranking")
    cache_ttl_seconds: int = Field(default=3600, description="Cache TTL in seconds")


class VectorSearchPlugin(BasePlugin):
    """Plugin for vector search operations using Azure AI Search."""

    def __init__(self, config: VectorSearchConfig):
        super().__init__(config)
        self._search_client = None
        self._embedding_client = None
        self._cache = {}
        self._initialize_clients()

    def _initialize_clients(self):
        """Initialize Azure AI Search and embedding clients."""
        try:
            # In production, use actual Azure SDK clients
            # For demo, we'll use mock implementations
            from azure.core.credentials import AzureKeyCredential
            from azure.search.documents import SearchClient

            # Mock initialization
            logger.info(f"Initializing search client for index: {self.config.index_name}")

            # Simulate client initialization
            self._search_client = MockSearchClient()
            self._embedding_client = MockEmbeddingClient(
                model=self.config.embedding_model, dimensions=self.config.embedding_dimensions
            )

            logger.info("Search clients initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize search clients: {str(e)}")
            raise

    def _register_functions(self) -> Dict[str, Any]:
        """Register vector search functions."""
        return {
            "semantic_search": self.semantic_search,
            "hybrid_search": self.hybrid_search,
            "vector_search": self.vector_search,
            "keyword_search": self.keyword_search,
            "multi_vector_search": self.multi_vector_search,
            "find_similar": self.find_similar,
            "search_with_filters": self.search_with_filters,
            "get_search_statistics": self.get_search_statistics,
            "clear_search_cache": self.clear_search_cache,
            "create_search_session": self.create_search_session,
        }

    @kernel_function(
        name="semantic_search", description="Perform semantic search using natural language queries"
    )
    async def semantic_search(
        self,
        query: str,
        search_fields: Optional[List[str]] = None,
        filter_expression: Optional[str] = None,
        top: int = 5,
        min_score: float = 0.5,
        include_vectors: bool = False,
    ) -> PluginResult:
        """Perform semantic search with optional filtering."""
        try:
            # Generate query embedding
            query_embedding = await self._generate_embedding(query)

            # Prepare search options
            search_options = {
                "query_type": "semantic",
                "query_language": "en-us",
                "semantic_configuration": "default",
                "top": min(top, self.config.max_results),
                "select": ["id", "content", "metadata", "category", "source", "last_updated"],
                "query_caption": "extractive",
                "query_answer": "extractive",
            }

            if filter_expression:
                search_options["filter"] = filter_expression

            if search_fields:
                search_options["search_fields"] = search_fields

            # Perform search
            search_results = await self._perform_search(
                query=query,
                query_embedding=query_embedding,
                search_type=SearchType.SEMANTIC,
                options=search_options,
            )

            # Filter by minimum score
            filtered_results = [result for result in search_results if result.score >= min_score]

            # Apply reranking if enabled
            if self.config.enable_reranking and len(filtered_results) > 1:
                filtered_results = await self._rerank_results(query, filtered_results)

            # Format results
            formatted_results = self._format_search_results(
                filtered_results, include_vectors=include_vectors
            )

            return PluginResult(
                success=True,
                data={
                    "query": query,
                    "search_type": "semantic",
                    "results_count": len(formatted_results),
                    "total_hits": len(search_results),
                    "min_score_used": min_score,
                    "results": formatted_results,
                    "search_metadata": {
                        "query_embedding_dimensions": len(query_embedding),
                        "reranking_applied": self.config.enable_reranking
                        and len(filtered_results) > 1,
                        "cache_hit": False,  # Would be set based on actual cache
                        "execution_time_ms": 150,  # Mock value
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error in semantic search: {str(e)}")
            return PluginResult(success=False, error=f"Semantic search failed: {str(e)}")

    @kernel_function(
        name="hybrid_search",
        description="Perform hybrid search combining vector and keyword search",
    )
    async def hybrid_search(
        self,
        query: str,
        vector_weight: Optional[float] = None,
        search_fields: Optional[List[str]] = None,
        filter_expression: Optional[str] = None,
        top: int = 10,
        include_total_count: bool = False,
    ) -> PluginResult:
        """Perform hybrid vector + keyword search."""
        try:
            # Generate query embedding
            query_embedding = await self._generate_embedding(query)

            # Prepare search options
            search_options = {
                "query_type": "semantic",
                "top": min(top, self.config.max_results),
                "select": ["id", "content", "metadata", "vector", "score"],
                "vectors": [{"value": query_embedding, "fields": "content_vector", "k": top * 2}],
            }

            if filter_expression:
                search_options["filter"] = filter_expression

            if search_fields:
                search_options["search_fields"] = search_fields

            # Set hybrid search weights
            weight = (
                vector_weight if vector_weight is not None else self.config.hybrid_search_weight
            )
            search_options["hybrid_search_weight"] = weight

            # Perform search
            search_results = await self._perform_search(
                query=query,
                query_embedding=query_embedding,
                search_type=SearchType.HYBRID,
                options=search_options,
            )

            # Format results
            formatted_results = self._format_search_results(search_results)

            response_data = {
                "query": query,
                "search_type": "hybrid",
                "vector_weight": weight,
                "results_count": len(formatted_results),
                "results": formatted_results,
            }

            if include_total_count:
                response_data["total_count"] = await self._get_index_document_count()

            return PluginResult(success=True, data=response_data)

        except Exception as e:
            logger.error(f"Error in hybrid search: {str(e)}")
            return PluginResult(success=False, error=f"Hybrid search failed: {str(e)}")

    @kernel_function(name="vector_search", description="Perform pure vector similarity search")
    async def vector_search(
        self,
        query: str,
        vector_field: str = "content_vector",
        filter_expression: Optional[str] = None,
        top: int = 10,
        similarity_threshold: Optional[float] = None,
    ) -> PluginResult:
        """Perform vector similarity search."""
        try:
            # Generate query embedding
            query_embedding = await self._generate_embedding(query)

            # Prepare vector search options
            vector_options = {
                "value": query_embedding,
                "fields": vector_field,
                "k": top * 2,  # Get more results for potential filtering
            }

            search_options = {
                "vectors": [vector_options],
                "select": ["id", "content", "metadata", "vector", "distance"],
                "top": min(top, self.config.max_results),
            }

            if filter_expression:
                search_options["filter"] = filter_expression

            # Perform search
            search_results = await self._perform_search(
                query=None,  # Pure vector search, no text query
                query_embedding=query_embedding,
                search_type=SearchType.VECTOR,
                options=search_options,
            )

            # Apply similarity threshold
            threshold = similarity_threshold or self.config.similarity_threshold
            filtered_results = [result for result in search_results if result.score >= threshold]

            # Format results
            formatted_results = self._format_search_results(filtered_results)

            # Calculate similarity statistics
            if formatted_results:
                scores = [r["score"] for r in formatted_results]
                similarity_stats = {
                    "average_similarity": sum(scores) / len(scores),
                    "max_similarity": max(scores),
                    "min_similarity": min(scores),
                    "similarity_threshold": threshold,
                }
            else:
                similarity_stats = {"message": "No results above threshold"}

            return PluginResult(
                success=True,
                data={
                    "query": query,
                    "search_type": "vector",
                    "vector_field": vector_field,
                    "results_count": len(formatted_results),
                    "similarity_stats": similarity_stats,
                    "results": formatted_results,
                    "query_embedding_dimensions": len(query_embedding),
                },
            )

        except Exception as e:
            logger.error(f"Error in vector search: {str(e)}")
            return PluginResult(success=False, error=f"Vector search failed: {str(e)}")

    @kernel_function(name="keyword_search", description="Perform traditional keyword-based search")
    async def keyword_search(
        self,
        query: str,
        search_fields: Optional[List[str]] = None,
        filter_expression: Optional[str] = None,
        top: int = 10,
        include_highlights: bool = True,
    ) -> PluginResult:
        """Perform keyword-based search."""
        try:
            # Prepare search options
            search_options = {
                "search_mode": "any",
                "query_type": "simple",
                "top": min(top, self.config.max_results),
                "select": ["id", "content", "metadata", "category", "source"],
            }

            if filter_expression:
                search_options["filter"] = filter_expression

            if search_fields:
                search_options["search_fields"] = search_fields

            if include_highlights:
                search_options["highlight"] = "content"
                search_options["highlight_pre_tag"] = "<mark>"
                search_options["highlight_post_tag"] = "</mark>"

            # Perform search
            search_results = await self._perform_search(
                query=query,
                query_embedding=None,
                search_type=SearchType.KEYWORD,
                options=search_options,
            )

            # Format results with highlights
            formatted_results = []
            for result in search_results:
                formatted_result = {
                    "document_id": result.document_id,
                    "content": (
                        result.content[:500] + "..."
                        if len(result.content) > 500
                        else result.content
                    ),
                    "metadata": result.metadata,
                    "score": result.score,
                }

                if include_highlights and "highlights" in result.metadata:
                    formatted_result["highlights"] = result.metadata["highlights"]

                formatted_results.append(formatted_result)

            return PluginResult(
                success=True,
                data={
                    "query": query,
                    "search_type": "keyword",
                    "results_count": len(formatted_results),
                    "results": formatted_results,
                    "search_fields": search_fields or ["content"],
                    "highlights_included": include_highlights,
                },
            )

        except Exception as e:
            logger.error(f"Error in keyword search: {str(e)}")
            return PluginResult(success=False, error=f"Keyword search failed: {str(e)}")

    @kernel_function(
        name="multi_vector_search", description="Search using multiple vectors or queries"
    )
    async def multi_vector_search(
        self,
        queries: List[str],
        search_type: str = "vector",
        fusion_method: str = "rrf",  # reciprocal rank fusion
        top: int = 10,
    ) -> PluginResult:
        """Search using multiple queries with result fusion."""
        try:
            if not queries:
                return PluginResult(success=False, error="At least one query is required")

            all_results = []

            # Search for each query
            for i, query in enumerate(queries):
                if search_type == "vector":
                    result = await self.vector_search(query, top=top * 2)
                elif search_type == "hybrid":
                    result = await self.hybrid_search(query, top=top * 2)
                elif search_type == "semantic":
                    result = await self.semantic_search(query, top=top * 2)
                else:
                    result = await self.keyword_search(query, top=top * 2)

                if result.success:
                    for j, doc in enumerate(result.data.get("results", [])):
                        doc["query_index"] = i
                        doc["query"] = query
                        doc["rank"] = j + 1
                        all_results.append(doc)

            # Fuse results
            fused_results = await self._fuse_results(all_results, fusion_method, top)

            return PluginResult(
                success=True,
                data={
                    "queries": queries,
                    "search_type": search_type,
                    "fusion_method": fusion_method,
                    "fused_results_count": len(fused_results),
                    "total_candidate_results": len(all_results),
                    "fused_results": fused_results,
                    "fusion_metadata": {
                        "method": fusion_method,
                        "queries_count": len(queries),
                        "result_sets_count": len(queries),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error in multi-vector search: {str(e)}")
            return PluginResult(success=False, error=f"Multi-vector search failed: {str(e)}")

    @kernel_function(
        name="find_similar", description="Find documents similar to a given document or content"
    )
    async def find_similar(
        self,
        document_id: Optional[str] = None,
        content: Optional[str] = None,
        top: int = 5,
        min_similarity: float = 0.7,
    ) -> PluginResult:
        """Find documents similar to given document or content."""
        try:
            if not document_id and not content:
                return PluginResult(
                    success=False, error="Either document_id or content must be provided"
                )

            # Get embedding for source
            if document_id:
                # Retrieve document embedding from index
                source_embedding = await self._get_document_embedding(document_id)
                if not source_embedding:
                    return PluginResult(
                        success=False, error=f"Document {document_id} not found or has no embedding"
                    )
            else:
                # Generate embedding from content
                source_embedding = await self._generate_embedding(content)

            # Search for similar vectors
            search_options = {
                "vectors": [{"value": source_embedding, "fields": "content_vector", "k": top * 2}],
                "select": ["id", "content", "metadata", "vector", "distance"],
                "top": min(top, self.config.max_results),
            }

            # Exclude source document if searching by ID
            if document_id:
                search_options["filter"] = f"id ne '{document_id}'"

            search_results = await self._perform_search(
                query=None,
                query_embedding=source_embedding,
                search_type=SearchType.VECTOR,
                options=search_options,
            )

            # Filter by similarity threshold
            filtered_results = [
                result for result in search_results if result.score >= min_similarity
            ]

            # Format results
            formatted_results = self._format_search_results(filtered_results)

            return PluginResult(
                success=True,
                data={
                    "source": document_id or "provided_content",
                    "source_embedding_dimensions": len(source_embedding),
                    "similarity_threshold": min_similarity,
                    "similar_documents_count": len(formatted_results),
                    "similar_documents": formatted_results,
                    "similarity_distribution": self._calculate_similarity_distribution(
                        filtered_results
                    ),
                },
            )

        except Exception as e:
            logger.error(f"Error finding similar documents: {str(e)}")
            return PluginResult(success=False, error=f"Similarity search failed: {str(e)}")

    @kernel_function(
        name="search_with_filters", description="Search with advanced filtering and faceting"
    )
    async def search_with_filters(
        self,
        query: str,
        filters: Dict[str, Any],
        facets: Optional[List[str]] = None,
        search_type: str = "hybrid",
        top: int = 10,
    ) -> PluginResult:
        """Search with advanced filtering and faceting."""
        try:
            # Build filter expression
            filter_expression = self._build_filter_expression(filters)

            # Generate query embedding for vector/hybrid search
            query_embedding = None
            if search_type in ["vector", "hybrid", "semantic"]:
                query_embedding = await self._generate_embedding(query)

            # Prepare search options
            search_options = {
                "top": min(top, self.config.max_results),
                "select": ["id", "content", "metadata", "category", "source", "last_updated"],
                "filter": filter_expression,
            }

            # Add facets if requested
            if facets:
                search_options["facets"] = facets

            # Add vector options for vector/hybrid search
            if search_type in ["vector", "hybrid"] and query_embedding:
                search_options["vectors"] = [
                    {"value": query_embedding, "fields": "content_vector", "k": top * 2}
                ]

            if search_type == "hybrid":
                search_options["query_type"] = "semantic"
                search_options["hybrid_search_weight"] = self.config.hybrid_search_weight

            # Perform search
            search_results = await self._perform_search(
                query=query if search_type != "vector" else None,
                query_embedding=query_embedding,
                search_type=SearchType(search_type),
                options=search_options,
            )

            # Format results
            formatted_results = self._format_search_results(search_results)

            # Get facet results
            facet_results = {}
            if facets:
                facet_results = await self._get_facet_results(facets, filter_expression)

            return PluginResult(
                success=True,
                data={
                    "query": query,
                    "search_type": search_type,
                    "filters_applied": filters,
                    "filter_expression": filter_expression,
                    "results_count": len(formatted_results),
                    "results": formatted_results,
                    "facets": facet_results,
                    "search_metadata": {
                        "has_vector_search": search_type in ["vector", "hybrid"],
                        "has_facets": bool(facets),
                        "filter_complexity": len(filters),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error in filtered search: {str(e)}")
            return PluginResult(success=False, error=f"Filtered search failed: {str(e)}")

    @kernel_function(
        name="get_search_statistics",
        description="Get statistics about the search index and performance",
    )
    async def get_search_statistics(self) -> PluginResult:
        """Get search index statistics."""
        try:
            # Get index statistics
            stats = await self._get_index_statistics()

            # Get performance metrics
            performance = await self._get_performance_metrics()

            # Get cache statistics
            cache_stats = self._get_cache_statistics()

            return PluginResult(
                success=True,
                data={
                    "index_statistics": stats,
                    "performance_metrics": performance,
                    "cache_statistics": cache_stats,
                    "configuration": {
                        "search_service": self.config.search_service_name,
                        "index_name": self.config.index_name,
                        "embedding_model": self.config.embedding_model,
                        "max_results": self.config.max_results,
                        "similarity_threshold": self.config.similarity_threshold,
                    },
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error getting search statistics: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get search statistics: {str(e)}")

    @kernel_function(name="clear_search_cache", description="Clear the search cache")
    async def clear_search_cache(self) -> PluginResult:
        """Clear the search cache."""
        try:
            cache_size = len(self._cache)
            self._cache.clear()

            return PluginResult(
                success=True,
                data={
                    "cache_cleared": True,
                    "entries_removed": cache_size,
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error clearing cache: {str(e)}")
            return PluginResult(success=False, error=f"Failed to clear cache: {str(e)}")

    @kernel_function(
        name="create_search_session", description="Create a search session with context tracking"
    )
    async def create_search_session(
        self,
        session_id: Optional[str] = None,
        user_context: Optional[Dict[str, Any]] = None,
        session_metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Create a search session for tracking context."""
        try:
            session_id = session_id or f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            session = {
                "session_id": session_id,
                "created_at": datetime.now().isoformat(),
                "user_context": user_context or {},
                "session_metadata": session_metadata or {},
                "search_history": [],
                "context_vectors": [],
                "last_activity": datetime.now().isoformat(),
            }

            # Store session (in production, would use persistent storage)
            self._cache[f"session_{session_id}"] = {
                "data": session,
                "created": datetime.now(),
                "expires": datetime.now().timestamp() + 3600,  # 1 hour TTL
            }

            return PluginResult(
                success=True,
                data={
                    "session_id": session_id,
                    "session_created": True,
                    "session_ttl_seconds": 3600,
                    "session_data": {
                        "created_at": session["created_at"],
                        "user_context_keys": list(user_context.keys()) if user_context else [],
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error creating search session: {str(e)}")
            return PluginResult(success=False, error=f"Failed to create search session: {str(e)}")

    # Helper methods
    async def _generate_embedding(self, text: str) -> List[float]:
        """Generate embedding for text."""
        cache_key = f"embedding_{hash(text)}"

        # Check cache
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            if datetime.now().timestamp() < cached["expires"]:
                return cached["data"]

        # Generate embedding
        embedding = await self._embedding_client.generate_embedding(text)

        # Cache result
        self._cache[cache_key] = {
            "data": embedding,
            "created": datetime.now(),
            "expires": datetime.now().timestamp() + self.config.cache_ttl_seconds,
        }

        return embedding

    async def _perform_search(
        self,
        query: Optional[str],
        query_embedding: Optional[List[float]],
        search_type: SearchType,
        options: Dict[str, Any],
    ) -> List[SearchResult]:
        """Perform search operation."""
        # Mock implementation
        return [
            SearchResult(
                document_id=f"doc_{i}",
                content=f"Sample document content {i} related to search",
                metadata={
                    "category": "banking",
                    "source": "internal",
                    "last_updated": datetime.now().isoformat(),
                },
                score=0.9 - (i * 0.1),
                vector_distance=0.1 + (i * 0.05),
            )
            for i in range(min(options.get("top", 5), 5))
        ]

    async def _rerank_results(self, query: str, results: List[SearchResult]) -> List[SearchResult]:
        """Rerank search results using cross-encoder."""
        # Mock implementation - in production, use cross-encoder model
        for i, result in enumerate(results):
            result.rerank_score = result.score * 0.9  # Simple adjustment

        # Sort by rerank score
        return sorted(results, key=lambda x: x.rerank_score or x.score, reverse=True)

    def _format_search_results(
        self, results: List[SearchResult], include_vectors: bool = False
    ) -> List[Dict[str, Any]]:
        """Format search results for response."""
        formatted = []

        for i, result in enumerate(results):
            formatted_result = {
                "rank": i + 1,
                "document_id": result.document_id,
                "content_preview": (
                    result.content[:200] + "..." if len(result.content) > 200 else result.content
                ),
                "content_length": len(result.content),
                "metadata": result.metadata,
                "score": round(result.score, 4),
                "vector_distance": (
                    round(result.vector_distance, 4) if result.vector_distance else None
                ),
                "rerank_score": round(result.rerank_score, 4) if result.rerank_score else None,
            }

            if include_vectors:
                formatted_result["vector"] = "..."  # Truncated for display

            formatted.append(formatted_result)

        return formatted

    async def _get_index_document_count(self) -> int:
        """Get total document count in index."""
        # Mock implementation
        return 1000

    async def _get_document_embedding(self, document_id: str) -> Optional[List[float]]:
        """Get embedding for a specific document."""
        # Mock implementation
        return [0.1] * self.config.embedding_dimensions

    def _calculate_similarity_distribution(self, results: List[SearchResult]) -> Dict[str, Any]:
        """Calculate similarity distribution statistics."""
        if not results:
            return {}

        scores = [result.score for result in results]

        return {
            "count": len(scores),
            "mean": sum(scores) / len(scores),
            "median": sorted(scores)[len(scores) // 2],
            "std_dev": np.std(scores) if len(scores) > 1 else 0,
            "min": min(scores),
            "max": max(scores),
        }

    def _build_filter_expression(self, filters: Dict[str, Any]) -> str:
        """Build OData filter expression from filters dict."""
        filter_parts = []

        for field, value in filters.items():
            if isinstance(value, list):
                # Multiple values - use "in" operator
                values_str = ", ".join([f"'{v}'" if isinstance(v, str) else str(v) for v in value])
                filter_parts.append(f"{field} in ({values_str})")
            elif isinstance(value, dict):
                # Range or comparison
                for op, op_value in value.items():
                    if op == "gt":
                        filter_parts.append(f"{field} gt {op_value}")
                    elif op == "gte":
                        filter_parts.append(f"{field} ge {op_value}")
                    elif op == "lt":
                        filter_parts.append(f"{field} lt {op_value}")
                    elif op == "lte":
                        filter_parts.append(f"{field} le {op_value}")
                    elif op == "eq":
                        filter_parts.append(
                            f"{field} eq '{op_value}'"
                            if isinstance(op_value, str)
                            else f"{field} eq {op_value}"
                        )
            else:
                # Simple equality
                filter_parts.append(
                    f"{field} eq '{value}'" if isinstance(value, str) else f"{field} eq {value}"
                )

        return " and ".join(filter_parts) if filter_parts else ""

    async def _get_facet_results(
        self, facets: List[str], filter_expression: Optional[str] = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Get facet results for specified fields."""
        # Mock implementation
        facet_results = {}

        for facet in facets:
            facet_results[facet] = [
                {"value": "value1", "count": 50},
                {"value": "value2", "count": 30},
                {"value": "value3", "count": 20},
            ]

        return facet_results

    async def _get_index_statistics(self) -> Dict[str, Any]:
        """Get index statistics."""
        # Mock implementation
        return {
            "document_count": 1250,
            "storage_size_mb": 245.7,
            "vector_index_size_mb": 180.2,
            "last_indexed": datetime.now().isoformat(),
            "index_health": "healthy",
            "shard_count": 3,
            "replica_count": 2,
        }

    async def _get_performance_metrics(self) -> Dict[str, Any]:
        """Get search performance metrics."""
        # Mock implementation
        return {
            "average_query_time_ms": 145.3,
            "p95_query_time_ms": 280.5,
            "p99_query_time_ms": 450.2,
            "queries_per_second": 125.7,
            "cache_hit_rate": 0.65,
            "error_rate": 0.002,
            "uptime_percentage": 99.98,
        }

    def _get_cache_statistics(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            "cache_size": len(self._cache),
            "cache_hits": 0,  # Would track in production
            "cache_misses": 0,
            "cache_hit_rate": 0.0,
            "memory_usage_mb": 0.0,
        }

    async def _fuse_results(
        self, all_results: List[Dict[str, Any]], method: str, top: int
    ) -> List[Dict[str, Any]]:
        """Fuse multiple result sets."""
        if method == "rrf":
            return self._reciprocal_rank_fusion(all_results, top)
        elif method == "comb_sum":
            return self._comb_sum_fusion(all_results, top)
        else:
            # Default: simple deduplication and sorting
            return self._simple_fusion(all_results, top)

    def _reciprocal_rank_fusion(
        self, all_results: List[Dict[str, Any]], top: int
    ) -> List[Dict[str, Any]]:
        """Apply reciprocal rank fusion."""
        scores = {}

        for result in all_results:
            doc_id = result["document_id"]
            rank = result["rank"]

            if doc_id not in scores:
                scores[doc_id] = {"document": result, "score": 0.0, "appearances": 0}

            # RRF formula: 1 / (60 + rank)
            scores[doc_id]["score"] += 1.0 / (60 + rank)
            scores[doc_id]["appearances"] += 1

        # Sort by RRF score
        sorted_docs = sorted(scores.values(), key=lambda x: x["score"], reverse=True)

        # Take top N and add fusion metadata
        fused_results = []
        for i, item in enumerate(sorted_docs[:top]):
            fused_result = item["document"].copy()
            fused_result["fusion_score"] = item["score"]
            fused_result["fusion_rank"] = i + 1
            fused_result["appearance_count"] = item["appearances"]
            fused_results.append(fused_result)

        return fused_results

    def _comb_sum_fusion(self, all_results: List[Dict[str, Any]], top: int) -> List[Dict[str, Any]]:
        """Apply combination sum fusion."""
        scores = {}

        for result in all_results:
            doc_id = result["document_id"]
            original_score = result["score"]

            if doc_id not in scores:
                scores[doc_id] = {"document": result, "score": 0.0, "max_score": original_score}

            scores[doc_id]["score"] += original_score
            scores[doc_id]["max_score"] = max(scores[doc_id]["max_score"], original_score)

        # Normalize scores
        max_total = max(item["score"] for item in scores.values())
        for item in scores.values():
            item["normalized_score"] = item["score"] / max_total if max_total > 0 else 0

        # Sort by normalized score
        sorted_docs = sorted(scores.values(), key=lambda x: x["normalized_score"], reverse=True)

        # Take top N
        fused_results = []
        for i, item in enumerate(sorted_docs[:top]):
            fused_result = item["document"].copy()
            fused_result["fusion_score"] = item["normalized_score"]
            fused_result["fusion_rank"] = i + 1
            fused_result["combined_score"] = item["score"]
            fused_result["max_original_score"] = item["max_score"]
            fused_results.append(fused_result)

        return fused_results

    def _simple_fusion(self, all_results: List[Dict[str, Any]], top: int) -> List[Dict[str, Any]]:
        """Simple fusion: deduplicate and sort by original score."""
        seen = set()
        unique_results = []

        for result in all_results:
            doc_id = result["document_id"]
            if doc_id not in seen:
                seen.add(doc_id)
                unique_results.append(result)

        # Sort by score
        unique_results.sort(key=lambda x: x["score"], reverse=True)

        # Add fusion metadata
        for i, result in enumerate(unique_results[:top]):
            result["fusion_rank"] = i + 1

        return unique_results[:top]


# Mock clients for demonstration
class MockSearchClient:
    """Mock search client for demonstration."""

    async def search(self, *args, **kwargs):
        """Mock search method."""
        return {"results": [], "total_count": 0, "facets": {}}


class MockEmbeddingClient:
    """Mock embedding client for demonstration."""

    def __init__(self, model: str, dimensions: int):
        self.model = model
        self.dimensions = dimensions

    async def generate_embedding(self, text: str) -> List[float]:
        """Generate mock embedding."""
        # Simple deterministic mock embedding based on text hash
        import hashlib

        hash_val = int(hashlib.md5(text.encode()).hexdigest(), 16)

        # Generate pseudo-random vector
        np.random.seed(hash_val % (2**32))
        return list(np.random.randn(self.dimensions))
