# RAG agent base class
"""
Base RAG (Retrieval Augmented Generation) Agent class.
"""
from typing import List, Optional, Dict, Any

from pydantic import BaseModel
from .base_agent import BaseAgent, AgentMessage, AgentResponse, AgentType, AgentContext
import logging

logger = logging.getLogger(__name__)


class RetrievalResult(BaseModel):
    """Result from document retrieval."""

    document_id: str
    content: str
    relevance_score: float
    metadata: Dict[str, Any]
    source: str
    chunk_index: int


class RAGConfig(BaseModel):
    """Configuration for RAG agents."""

    retrieval_top_k: int = 5
    similarity_threshold: float = 0.7
    max_context_length: int = 4000
    include_sources: bool = True
    rerank_results: bool = True
    hybrid_search: bool = True
    use_citations: bool = True


class RAGAgent(BaseAgent):
    """
    Base class for agents using Retrieval Augmented Generation.

    Extends BaseAgent with RAG-specific functionality including:
    - Document retrieval
    - Context building
    - Source citation
    - Relevance scoring
    """

    def __init__(
        self,
        agent_id: str,
        agent_type: AgentType,
        name: str,
        description: str = "",
        rag_config: Optional[RAGConfig] = None,
        knowledge_base_name: str = "default",
        **kwargs,
    ):
        """
        Initialize RAG agent.

        Args:
            agent_id: Unique identifier for the agent
            agent_type: Type of agent
            name: Human-readable name
            description: Agent description
            rag_config: RAG-specific configuration
            knowledge_base_name: Name of the knowledge base to use
        """
        super().__init__(agent_id, agent_type, name, description, **kwargs)

        self.rag_config = rag_config or RAGConfig()
        self.knowledge_base_name = knowledge_base_name

        # Initialize RAG components
        self._vector_store = None
        self._embedding_model = None
        self._retriever = None

        # Cache for frequent queries
        self._query_cache = {}

    async def retrieve_documents(
        self, query: str, context: Optional[AgentContext] = None
    ) -> List[RetrievalResult]:
        """
        Retrieve relevant documents for a query.

        Args:
            query: Search query
            context: Optional agent context

        Returns:
            List of retrieval results
        """
        try:
            # Check cache first
            cache_key = self._generate_cache_key(query, context)
            if cache_key in self._query_cache:
                logger.debug(f"Cache hit for query: {query[:50]}...")
                return self._query_cache[cache_key]

            # Perform retrieval
            results = await self._perform_retrieval(query, context)

            # Filter by similarity threshold
            filtered_results = [
                r for r in results if r.relevance_score >= self.rag_config.similarity_threshold
            ]

            # Sort by relevance score
            filtered_results.sort(key=lambda x: x.relevance_score, reverse=True)

            # Limit to top_k
            final_results = filtered_results[: self.rag_config.retrieval_top_k]

            # Cache the results
            self._query_cache[cache_key] = final_results

            return final_results

        except Exception as e:
            logger.error(f"Error retrieving documents: {e}")
            return []

    async def _perform_retrieval(
        self, query: str, context: Optional[AgentContext]
    ) -> List[RetrievalResult]:
        """
        Perform the actual document retrieval.

        This method should be implemented by subclasses for specific retrieval strategies.

        Args:
            query: Search query
            context: Optional agent context

        Returns:
            List of retrieval results
        """
        # This is a placeholder implementation
        # Subclasses should override this with actual retrieval logic
        logger.warning("_perform_retrieval not implemented, returning empty results")
        return []

    def build_context(self, query: str, retrieval_results: List[RetrievalResult]) -> str:
        """
        Build context string from retrieval results.

        Args:
            query: Original query
            retrieval_results: List of retrieval results

        Returns:
            Context string for LLM
        """
        if not retrieval_results:
            return f"Query: {query}\n\nNo relevant documents found in knowledge base."

        context_parts = [f"Query: {query}\n\nRelevant documents:"]

        for i, result in enumerate(retrieval_results, 1):
            citation = f"[{i}]" if self.rag_config.use_citations else ""

            context_parts.append(f"\n{citation} Source: {result.source}")
            context_parts.append(f"Relevance: {result.relevance_score:.2f}")
            context_parts.append(f"Content: {result.content}")

            # Add metadata if available
            if result.metadata:
                metadata_str = ", ".join([f"{k}: {v}" for k, v in result.metadata.items()])
                context_parts.append(f"Metadata: {metadata_str}")

        # Truncate context if too long
        context_str = "\n".join(context_parts)
        if len(context_str) > self.rag_config.max_context_length:
            context_str = context_str[: self.rag_config.max_context_length] + "..."

        return context_str

    def format_response_with_sources(
        self, response_text: str, retrieval_results: List[RetrievalResult]
    ) -> str:
        """
        Format response with source citations.

        Args:
            response_text: LLM-generated response
            retrieval_results: List of retrieval results used

        Returns:
            Formatted response with citations
        """
        if not self.rag_config.include_sources or not retrieval_results:
            return response_text

        # Add source citations
        sources_section = "\n\n---\n**Sources:**\n"
        for i, result in enumerate(retrieval_results, 1):
            sources_section += f"\n{i}. {result.source} (Relevance: {result.relevance_score:.2f})"
            if result.metadata.get("document_type"):
                sources_section += f" - {result.metadata['document_type']}"

        return response_text + sources_section

    def _generate_cache_key(self, query: str, context: Optional[AgentContext]) -> str:
        """Generate cache key for query."""
        import hashlib

        # Create a hash of query and context metadata
        key_data = query

        if context:
            key_data += f"_{context.tenant_id or 'global'}"
            key_data += f"_{context.user_id or 'anonymous'}"

        return hashlib.md5(key_data.encode()).hexdigest()[:16]

    def clear_cache(self):
        """Clear the query cache."""
        self._query_cache.clear()
        logger.info("Query cache cleared")

    async def update_knowledge_base(self, documents: List[Dict[str, Any]], **kwargs) -> bool:
        """
        Update the knowledge base with new documents.

        Args:
            documents: List of documents to add
            **kwargs: Additional parameters

        Returns:
            bool: Success status
        """
        # This should be implemented by subclasses
        logger.warning("update_knowledge_base not implemented")
        return False

    def get_retrieval_metrics(self) -> Dict[str, Any]:
        """Get RAG-specific metrics."""
        return {
            "cache_size": len(self._query_cache),
            "cache_hit_ratio": self._calculate_cache_hit_ratio(),
            "knowledge_base": self.knowledge_base_name,
            "config": self.rag_config.dict(),
        }

    def _calculate_cache_hit_ratio(self) -> float:
        """Calculate cache hit ratio."""
        # This would need to track cache hits/misses
        # For now, return a placeholder
        return 0.0

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process message with RAG capabilities.

        Args:
            message: AgentMessage to process

        Returns:
            AgentResponse with RAG-enhanced results
        """
        # Implementation would depend on specific agent functionality
        # This is a template method to be overridden
        raise NotImplementedError("RAGAgent subclasses must implement process method")
