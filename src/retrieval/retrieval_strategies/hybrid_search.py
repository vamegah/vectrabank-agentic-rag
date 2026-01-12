# Hybrid search strategy
"""
Hybrid search combining vector, keyword, and semantic search.
Optimized for banking domain with relevance scoring.
"""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import numpy as np
from numpy.linalg import norm
import logging
import time

from ..document_processing.embedding_generator import EmbeddingGenerator
from ..vector_store.azure_ai_search import AzureAISearchClient

logger = logging.getLogger(__name__)


class SearchType(Enum):
    """Types of search to combine"""

    VECTOR = "vector"
    KEYWORD = "keyword"
    SEMANTIC = "semantic"
    HYBRID = "hybrid"


@dataclass
class HybridSearchConfig:
    """Configuration for hybrid search"""

    vector_weight: float = 0.6
    keyword_weight: float = 0.2
    semantic_weight: float = 0.2
    rerank_top_k: int = 50
    final_top_k: int = 10
    use_filters: bool = True
    boost_recent: bool = True
    diversity_penalty: float = 0.1
    min_relevance_score: float = 0.1


class HybridSearchStrategy:
    """Hybrid search strategy combining multiple search methods"""

    def __init__(
        self,
        search_client: AzureAISearchClient,
        embedding_generator: EmbeddingGenerator,
        config: Optional[HybridSearchConfig] = None,
    ):
        self.search_client = search_client
        self.embedding_generator = embedding_generator
        self.config = config or HybridSearchConfig()

        # Performance tracking
        self.search_times = {"vector": [], "keyword": [], "semantic": [], "total": []}

        logger.info("Hybrid search strategy initialized")

    def search(
        self, query: str, context: Optional[Dict[str, Any]] = None, filters: Optional[str] = None
    ) -> Dict[str, Any]:
        """Execute hybrid search with query and context"""
        start_time = time.time()

        # Generate query embedding
        query_embedding_start = time.time()
        query_embedding = self.embedding_generator.generate_embedding(query)
        query_embedding_time = time.time() - query_embedding_start

        # Build filters from context
        search_filters = self._build_filters(filters, context)

        # Execute different search types
        search_results = {}
        search_times = {}

        # Vector search
        if self.config.vector_weight > 0:
            vector_start = time.time()
            search_results["vector"] = self._vector_search(query_embedding, search_filters)
            search_times["vector"] = time.time() - vector_start

        # Keyword search
        if self.config.keyword_weight > 0:
            keyword_start = time.time()
            search_results["keyword"] = self._keyword_search(query, search_filters)
            search_times["keyword"] = time.time() - keyword_start

        # Semantic search
        if self.config.semantic_weight > 0:
            semantic_start = time.time()
            search_results["semantic"] = self._semantic_search(query, search_filters)
            search_times["semantic"] = time.time() - semantic_start

        # Combine and rerank results
        combined_start = time.time()
        final_results = self._combine_and_rerank(search_results, query, query_embedding)
        search_times["combine"] = time.time() - combined_start

        total_time = time.time() - start_time

        # Update performance tracking
        self._update_performance_stats(search_times, total_time)

        return {
            "results": final_results[: self.config.final_top_k],
            "search_times": search_times,
            "total_time": total_time,
            "query_embedding_time": query_embedding_time,
            "search_breakdown": {type: len(results) for type, results in search_results.items()},
        }

    def _vector_search(
        self, query_embedding: List[float], filters: Optional[str]
    ) -> List[Dict[str, Any]]:
        """Execute vector similarity search"""
        try:
            result = self.search_client.search(
                query="",
                vector_query=query_embedding,
                filter_expression=filters,
                top=self.config.rerank_top_k,
                include_total_count=False,
                use_semantic_search=False,
            )

            # Normalize scores
            results = result.get("results", [])
            if results:
                max_score = max(r.get("score", 0) for r in results)
                if max_score > 0:
                    for r in results:
                        r["normalized_score"] = r.get("score", 0) / max_score

            return results

        except Exception as e:
            logger.error(f"Error in vector search: {e}")
            return []

    def _keyword_search(self, query: str, filters: Optional[str]) -> List[Dict[str, Any]]:
        """Execute keyword search"""
        try:
            result = self.search_client.search(
                query=query,
                vector_query=None,
                filter_expression=filters,
                top=self.config.rerank_top_k,
                include_total_count=False,
                use_semantic_search=False,
                scoring_profile="product-relevance",
            )

            # Normalize scores
            results = result.get("results", [])
            if results:
                max_score = max(r.get("score", 0) for r in results)
                if max_score > 0:
                    for r in results:
                        r["normalized_score"] = r.get("score", 0) / max_score

            return results

        except Exception as e:
            logger.error(f"Error in keyword search: {e}")
            return []

    def _semantic_search(self, query: str, filters: Optional[str]) -> List[Dict[str, Any]]:
        """Execute semantic search"""
        try:
            result = self.search_client.search(
                query=query,
                vector_query=None,
                filter_expression=filters,
                top=self.config.rerank_top_k,
                include_total_count=False,
                use_semantic_search=True,
            )

            # Normalize scores
            results = result.get("results", [])
            if results:
                max_score = max(r.get("reranker_score", 0) for r in results)
                if max_score > 0:
                    for r in results:
                        r["normalized_score"] = r.get("reranker_score", 0) / max_score

            return results

        except Exception as e:
            logger.error(f"Error in semantic search: {e}")
            return []

    def _combine_and_rerank(
        self,
        search_results: Dict[str, List[Dict[str, Any]]],
        query: str,
        query_embedding: List[float],
    ) -> List[Dict[str, Any]]:
        """Combine and rerank results from different search methods"""
        # Create map of unique documents
        doc_map = {}

        # Process each search type
        for search_type, results in search_results.items():
            weight = getattr(self.config, f"{search_type}_weight", 0)

            for result in results:
                doc_id = result.get("source_path") or result.get("content", "")[:50]

                if doc_id not in doc_map:
                    doc_map[doc_id] = {
                        "content": result.get("content"),
                        "title": result.get("title"),
                        "metadata": result.get("metadata", {}),
                        "source_path": result.get("source_path"),
                        "scores": {},
                        "combined_score": 0,
                    }

                # Store score for this search type
                doc_map[doc_id]["scores"][search_type] = result.get("normalized_score", 0) * weight

        # Calculate combined scores
        for doc_id, doc_info in doc_map.items():
            # Sum weighted scores
            combined = sum(doc_info["scores"].values())

            # Apply recency boost if enabled
            if self.config.boost_recent:
                recency_boost = self._calculate_recency_boost(doc_info.get("metadata", {}))
                combined *= 1 + recency_boost

            # Apply diversity penalty if too similar to top results
            if self.config.diversity_penalty > 0:
                # This would be computed after initial ranking
                pass

            doc_info["combined_score"] = combined

        # Convert to list and sort
        results_list = [
            {**doc_info, "document_id": doc_id, "search_types": list(doc_info["scores"].keys())}
            for doc_id, doc_info in doc_map.items()
        ]

        # Sort by combined score
        results_list.sort(key=lambda x: x["combined_score"], reverse=True)

        # Apply minimum relevance threshold
        results_list = [
            r for r in results_list if r["combined_score"] >= self.config.min_relevance_score
        ]

        return results_list

    def _build_filters(
        self, base_filters: Optional[str], context: Optional[Dict[str, Any]]
    ) -> Optional[str]:
        """Build filter expression from context"""
        filters_parts = []

        if base_filters:
            filters_parts.append(base_filters)

        if context:
            # Add context-based filters
            if context.get("product_type"):
                filters_parts.append(f"product_type eq '{context['product_type']}'")

            if context.get("region"):
                filters_parts.append(f"region eq '{context['region']}'")

            if context.get("confidentiality_level"):
                filters_parts.append(
                    f"confidentiality_level eq '{context['confidentiality_level']}'"
                )

            # Filter out documents with PII if not authorized
            if not context.get("authorized_for_pii", False):
                filters_parts.append("contains_pii eq false")

        if filters_parts:
            return " and ".join(filters_parts)

        return None

    def _calculate_recency_boost(self, metadata: Dict[str, Any]) -> float:
        """Calculate recency boost based on document date"""
        effective_date = metadata.get("effective_date")
        if not effective_date:
            return 0.0

        try:
            # Parse date if it's a string
            if isinstance(effective_date, str):
                from datetime import datetime

                doc_date = datetime.fromisoformat(effective_date.replace("Z", "+00:00"))
            else:
                doc_date = effective_date

            # Calculate days since document was effective
            from datetime import datetime

            days_old = (datetime.now(doc_date.tzinfo) - doc_date).days

            # Boost decreases linearly over 365 days
            if days_old < 0:
                return 0.2  # Future documents get small boost
            elif days_old <= 30:
                return 0.3  # Very recent
            elif days_old <= 90:
                return 0.2  # Recent
            elif days_old <= 365:
                return 0.1  # Within year
            else:
                return 0.0  # Old documents get no boost

        except Exception:
            return 0.0

    def _update_performance_stats(self, search_times: Dict[str, float], total_time: float) -> None:
        """Update performance tracking statistics"""
        for search_type, exec_time in search_times.items():
            if search_type in self.search_times:
                self.search_times[search_type].append(exec_time)
                # Keep only last 100 measurements
                if len(self.search_times[search_type]) > 100:
                    self.search_times[search_type].pop(0)

        self.search_times["total"].append(total_time)
        if len(self.search_times["total"]) > 100:
            self.search_times["total"].pop(0)

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        stats = {}

        for search_type, times in self.search_times.items():
            if times:
                stats[search_type] = {
                    "count": len(times),
                    "avg": np.mean(times),
                    "min": np.min(times),
                    "max": np.max(times),
                    "p95": np.percentile(times, 95),
                }

        return stats

    def optimize_weights(self, feedback_data: List[Dict[str, Any]]) -> None:
        """
        Optimize search weights based on feedback data

        Args:
            feedback_data: List of feedback entries with:
                - query: Original query
                - clicked_results: List of clicked result indices
                - relevance_scores: Optional manual relevance scores
        """
        if not feedback_data:
            return

        # Simple optimization: increase weight for search types
        # that produced clicked results
        search_type_performance = {t: [] for t in SearchType}

        for feedback in feedback_data:
            query = feedback["query"]
            clicked_indices = feedback.get("clicked_results", [])

            # Run search with current weights
            result = self.search(query)
            all_results = result.get("results", [])

            # Track which search types contributed to clicked results
            for idx in clicked_indices:
                if idx < len(all_results):
                    result_info = all_results[idx]
                    search_types = result_info.get("search_types", [])

                    for search_type in search_types:
                        if search_type in search_type_performance:
                            search_type_performance[search_type].append(1)

        # Calculate new weights based on performance
        total_clicks = sum(len(perf) for perf in search_type_performance.values())
        if total_clicks > 0:
            new_weights = {}

            for search_type, clicks in search_type_performance.items():
                click_rate = len(clicks) / total_clicks if total_clicks > 0 else 0.2

                # Smooth update (70% old weight, 30% new target)
                old_weight = getattr(self.config, f"{search_type}_weight", 0)
                target_weight = click_rate
                new_weight = 0.7 * old_weight + 0.3 * target_weight

                new_weights[f"{search_type}_weight"] = new_weight

            # Normalize weights
            total = sum(new_weights.values())
            if total > 0:
                for key in new_weights:
                    new_weights[key] /= total

                # Update config
                for key, value in new_weights.items():
                    setattr(self.config, key, value)

                logger.info(f"Updated search weights: {new_weights}")
