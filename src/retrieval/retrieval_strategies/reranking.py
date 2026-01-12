# Reranking strategy
"""
Advanced reranking strategies for multi-agent RAG results.
Includes cross-encoder reranking, diversity optimization, and banking-specific ranking.
"""

from typing import List, Dict, Any, Optional, Tuple
import numpy as np
from numpy.linalg import norm
import logging
from dataclasses import dataclass
from datetime import datetime
import re
from sentence_transformers import CrossEncoder
import torch

logger = logging.getLogger(__name__)


@dataclass
class RerankingConfig:
    """Configuration for reranking strategies"""

    cross_encoder_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    diversity_weight: float = 0.3
    recency_weight: float = 0.2
    relevance_weight: float = 0.5
    max_diversity_penalty: float = 0.5
    min_relevance_threshold: float = 0.1
    banking_keyword_boost: Dict[str, float] = None
    enable_semantic_similarity: bool = True
    similarity_threshold: float = 0.8


class Reranker:
    """Base class for reranking strategies"""

    def __init__(self, config: RerankingConfig = None):
        self.config = config or RerankingConfig()
        if self.config.banking_keyword_boost is None:
            self.config.banking_keyword_boost = {
                "interest rate": 0.3,
                "apr": 0.3,
                "fee": 0.2,
                "charges": 0.2,
                "eligibility": 0.1,
                "requirement": 0.1,
                "limit": 0.1,
                "penalty": 0.2,
                "disclosure": 0.1,
                "regulation": 0.1,
            }

    def rerank(self, results: List[Dict[str, Any]], query: str = None) -> List[Dict[str, Any]]:
        """Rerank results (to be implemented by subclasses)"""
        raise NotImplementedError


class CrossEncoderReranker(Reranker):
    """Reranker using cross-encoder models for better relevance scoring"""

    def __init__(self, config: RerankingConfig = None):
        super().__init__(config)
        self.model = None
        self._load_model()

        # Cache for similarity scores
        self.similarity_cache = {}
        self.cache_hits = 0
        self.cache_misses = 0

    def _load_model(self):
        """Load cross-encoder model"""
        try:
            logger.info(f"Loading cross-encoder model: {self.config.cross_encoder_model}")
            self.model = CrossEncoder(self.config.cross_encoder_model)

            # Move to GPU if available
            if torch.cuda.is_available():
                self.model = self.model.cuda()
                logger.info("Cross-encoder model loaded on GPU")
            else:
                logger.info("Cross-encoder model loaded on CPU")

        except Exception as e:
            logger.error(f"Error loading cross-encoder model: {e}")
            self.model = None

    async def rerank(self, query: str, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rerank results using cross-encoder"""
        if not self.model or len(results) <= 1:
            return results

        try:
            # Prepare query-document pairs for scoring
            query_doc_pairs = [(query, result.get("content", "")[:512]) for result in results]

            # Get scores from cross-encoder
            scores = self.model.predict(query_doc_pairs)

            # Update results with cross-encoder scores
            for i, (result, score) in enumerate(zip(results, scores)):
                # Combine with original score
                original_score = result.get("relevance_score", result.get("combined_score", 0.5))
                combined_score = (
                    self.config.relevance_weight * score
                    + (1 - self.config.relevance_weight) * original_score
                )

                result["cross_encoder_score"] = float(score)
                result["reranked_score"] = combined_score

            # Sort by reranked score
            results.sort(key=lambda x: x.get("reranked_score", 0), reverse=True)

            logger.debug(
                f"Cross-encoder reranking complete. Top score: {results[0].get('reranked_score', 0):.3f}"
            )
            return results

        except Exception as e:
            logger.error(f"Error in cross-encoder reranking: {e}")
            return results

    def calculate_semantic_similarity(self, text1: str, text2: str) -> float:
        """Calculate semantic similarity between two texts"""
        if not self.config.enable_semantic_similarity:
            return 0.0

        # Check cache
        cache_key = hash((text1[:100], text2[:100]))
        if cache_key in self.similarity_cache:
            self.cache_hits += 1
            return self.similarity_cache[cache_key]

        self.cache_misses += 1

        try:
            # Use cross-encoder for similarity (query both ways)
            score1 = self.model.predict([(text1, text2)])[0]
            score2 = self.model.predict([(text2, text1)])[0]
            similarity = (score1 + score2) / 2

            # Cache result
            self.similarity_cache[cache_key] = float(similarity)

            return float(similarity)

        except Exception as e:
            logger.error(f"Error calculating semantic similarity: {e}")
            return 0.0


class DiversityReranker(Reranker):
    """Reranker that promotes diversity in results"""

    def rerank(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rerank results to promote diversity"""
        if len(results) <= 1:
            return results

        try:
            # Group results by source/similarity
            selected_results = []
            remaining_results = results.copy()

            while remaining_results and len(selected_results) < len(results):
                # Select best remaining result
                if not selected_results:
                    # First result: highest score
                    best_idx = max(
                        range(len(remaining_results)),
                        key=lambda i: remaining_results[i].get(
                            "reranked_score", remaining_results[i].get("relevance_score", 0)
                        ),
                    )
                else:
                    # Find result most different from already selected
                    best_idx = self._find_most_diverse(remaining_results, selected_results)

                # Add to selected
                selected_results.append(remaining_results[best_idx])
                remaining_results.pop(best_idx)

            # Apply banking-specific boosts
            boosted_results = self._apply_banking_boosts(selected_results)

            return boosted_results

        except Exception as e:
            logger.error(f"Error in diversity reranking: {e}")
            return results

    def _find_most_diverse(
        self, candidates: List[Dict[str, Any]], selected: List[Dict[str, Any]]
    ) -> int:
        """Find candidate most different from selected results"""
        if not selected:
            return 0

        diversity_scores = []

        for i, candidate in enumerate(candidates):
            candidate_text = candidate.get("content", "")
            candidate_source = candidate.get("source_agent", "")

            # Calculate similarity to selected results
            max_similarity = 0.0

            for selected_result in selected:
                selected_text = selected_result.get("content", "")
                selected_source = selected_result.get("source_agent", "")

                # Source diversity
                source_diversity = 0.0 if candidate_source == selected_source else 1.0

                # Content similarity (simple version)
                text_similarity = self._calculate_text_similarity(candidate_text, selected_text)

                # Combined similarity
                similarity = (text_similarity + (1 - source_diversity)) / 2
                max_similarity = max(max_similarity, similarity)

            # Diversity score: inverse of similarity
            diversity_score = 1.0 - max_similarity

            # Combine with relevance score
            relevance_score = candidate.get("reranked_score", candidate.get("relevance_score", 0.5))

            combined_score = (
                self.config.diversity_weight * diversity_score
                + (1 - self.config.diversity_weight) * relevance_score
            )

            diversity_scores.append(combined_score)

        return max(range(len(diversity_scores)), key=lambda i: diversity_scores[i])

    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """Calculate text similarity using simple methods"""
        if not text1 or not text2:
            return 0.0

        # Extract key terms (simple version)
        words1 = set(re.findall(r"\b\w+\b", text1.lower())[:20])
        words2 = set(re.findall(r"\b\w+\b", text2.lower())[:20])

        if not words1 or not words2:
            return 0.0

        # Jaccard similarity
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))

        return intersection / union if union > 0 else 0.0

    def _apply_banking_boosts(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply banking-specific boosts to results"""
        boosted_results = []

        for result in results:
            boosted_result = result.copy()
            content = result.get("content", "").lower()

            # Apply keyword boosts
            keyword_boost = 0.0
            for keyword, boost in self.config.banking_keyword_boost.items():
                if keyword in content:
                    keyword_boost += boost

            # Apply recency boost
            recency_boost = self._calculate_recency_boost(result.get("metadata", {}))

            # Calculate final boosted score
            base_score = result.get("reranked_score", result.get("relevance_score", 0.5))
            boosted_score = (
                base_score
                + (keyword_boost * self.config.relevance_weight)
                + (recency_boost * self.config.recency_weight)
            )

            boosted_result["boosted_score"] = boosted_score
            boosted_result["keyword_boost"] = keyword_boost
            boosted_result["recency_boost"] = recency_boost

            boosted_results.append(boosted_result)

        # Sort by boosted score
        boosted_results.sort(key=lambda x: x["boosted_score"], reverse=True)

        return boosted_results

    def _calculate_recency_boost(self, metadata: Dict[str, Any]) -> float:
        """Calculate recency boost based on document date"""
        effective_date = metadata.get("effective_date")
        if not effective_date:
            return 0.0

        try:
            # Parse date
            if isinstance(effective_date, str):
                from datetime import datetime

                doc_date = datetime.fromisoformat(effective_date.replace("Z", "+00:00"))
            else:
                doc_date = effective_date

            # Calculate recency
            from datetime import datetime

            days_old = (datetime.now(doc_date.tzinfo) - doc_date).days

            if days_old < 0:
                return 0.2  # Future documents
            elif days_old <= 30:
                return 0.3  # Very recent
            elif days_old <= 90:
                return 0.2  # Recent
            elif days_old <= 365:
                return 0.1  # Within year
            else:
                return 0.0  # Old documents

        except Exception:
            return 0.0


class BankingSpecificReranker(Reranker):
    """Reranker with banking-specific rules and optimizations"""

    def __init__(self, config: RerankingConfig = None):
        super().__init__(config)

        # Banking-specific rules
        self.compliance_keywords = [
            "fdic",
            "ncua",
            "insured",
            "coverage",
            "protection",
            "regulation",
            "compliant",
            "compliance",
            "oversight",
        ]

        self.risk_keywords = [
            "risk",
            "warning",
            "caution",
            "disclaimer",
            "limitation",
            "liability",
            "responsibility",
            "obligation",
        ]

    async def rerank(self, query: str, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply banking-specific reranking rules"""
        if not results:
            return results

        try:
            # Analyze query type
            query_type = self._analyze_query_type(query)

            # Apply type-specific reranking
            if query_type == "compliance":
                reranked_results = self._rerank_for_compliance(results)
            elif query_type == "risk":
                reranked_results = self._rerank_for_risk(results)
            elif query_type == "product":
                reranked_results = self._rerank_for_product(results, query)
            else:
                reranked_results = self._rerank_general(results, query)

            # Ensure important disclosures are included
            reranked_results = self._ensure_disclosures(reranked_results)

            return reranked_results

        except Exception as e:
            logger.error(f"Error in banking-specific reranking: {e}")
            return results

    def _analyze_query_type(self, query: str) -> str:
        """Analyze query type for banking-specific reranking"""
        query_lower = query.lower()

        if any(keyword in query_lower for keyword in self.compliance_keywords):
            return "compliance"
        elif any(keyword in query_lower for keyword in self.risk_keywords):
            return "risk"
        elif any(word in query_lower for word in ["loan", "account", "card", "mortgage"]):
            return "product"
        else:
            return "general"

    def _rerank_for_compliance(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rerank for compliance-related queries"""
        scored_results = []

        for result in results:
            score = result.get("reranked_score", result.get("relevance_score", 0.5))
            content = result.get("content", "").lower()
            metadata = result.get("metadata", {})

            # Boost compliance-related content
            compliance_boost = 0.0
            for keyword in self.compliance_keywords:
                if keyword in content:
                    compliance_boost += 0.1

            # Boost regulatory documents
            doc_type = metadata.get("document_type", "")
            if doc_type in ["regulatory", "disclosure"]:
                compliance_boost += 0.2

            # Boost recent compliance info
            recency_boost = self._calculate_recency_boost(metadata)

            # Calculate final score
            final_score = score + compliance_boost + (recency_boost * 0.1)

            scored_result = result.copy()
            scored_result["compliance_score"] = final_score
            scored_results.append(scored_result)

        # Sort by compliance score
        scored_results.sort(key=lambda x: x["compliance_score"], reverse=True)
        return scored_results

    def _rerank_for_risk(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Rerank for risk-related queries"""
        scored_results = []

        for result in results:
            score = result.get("reranked_score", result.get("relevance_score", 0.5))
            content = result.get("content", "").lower()
            metadata = result.get("metadata", {})

            # Boost risk-related content
            risk_boost = 0.0
            for keyword in self.risk_keywords:
                if keyword in content:
                    risk_boost += 0.15

            # Boost disclosures and warnings
            doc_type = metadata.get("document_type", "")
            if doc_type == "disclosure":
                risk_boost += 0.3

            # Calculate final score
            final_score = score + risk_boost

            scored_result = result.copy()
            scored_result["risk_awareness_score"] = final_score
            scored_results.append(scored_result)

        # Sort by risk awareness score
        scored_results.sort(key=lambda x: x["risk_awareness_score"], reverse=True)
        return scored_results

    def _rerank_for_product(
        self, results: List[Dict[str, Any]], query: str
    ) -> List[Dict[str, Any]]:
        """Rerank for product-specific queries"""
        scored_results = []

        # Detect product type from query
        query_lower = query.lower()
        product_type = None

        if "loan" in query_lower:
            product_type = "loan"
        elif "account" in query_lower:
            product_type = "account"
        elif "card" in query_lower:
            product_type = "card"
        elif "mortgage" in query_lower:
            product_type = "mortgage"

        for result in results:
            score = result.get("reranked_score", result.get("relevance_score", 0.5))
            content = result.get("content", "").lower()
            metadata = result.get("metadata", {})

            # Product-specific boost
            product_boost = 0.0
            if product_type and product_type in content:
                product_boost += 0.2

            # Boost for specific product features
            if product_type == "loan":
                if any(term in content for term in ["interest rate", "apr", "term", "emi"]):
                    product_boost += 0.1
            elif product_type == "account":
                if any(term in content for term in ["fees", "minimum balance", "withdrawal"]):
                    product_boost += 0.1

            # Boost recent product info
            recency_boost = self._calculate_recency_boost(metadata)

            # Calculate final score
            final_score = score + product_boost + (recency_boost * 0.15)

            scored_result = result.copy()
            scored_result["product_relevance_score"] = final_score
            scored_results.append(scored_result)

        # Sort by product relevance score
        scored_results.sort(key=lambda x: x["product_relevance_score"], reverse=True)
        return scored_results

    def _rerank_general(self, results: List[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
        """General banking reranking"""
        # Use diversity reranking as base
        diversity_reranker = DiversityReranker(self.config)
        reranked_results = diversity_reranker.rerank(results)

        # Apply additional banking-specific adjustments
        for result in reranked_results:
            metadata = result.get("metadata", {})

            # Boost for authoritative sources
            doc_type = metadata.get("document_type", "")
            if doc_type in ["terms_conditions", "account_agreement"]:
                result["authority_boost"] = 0.1
                current_score = result.get("boosted_score", result.get("reranked_score", 0))
                result["boosted_score"] = current_score + 0.1

        return reranked_results

    def _ensure_disclosures(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Ensure important disclosures are included in results"""
        # Check if we have any disclosure documents
        disclosures = []
        other_results = []

        for result in results:
            metadata = result.get("metadata", {})
            if metadata.get("document_type") == "disclosure":
                disclosures.append(result)
            else:
                other_results.append(result)

        # If we have disclosures, ensure at least one is in top results
        if disclosures and len(disclosures) > 0:
            # Take best disclosure
            best_disclosure = max(
                disclosures, key=lambda x: x.get("boosted_score", x.get("reranked_score", 0))
            )

            # Insert disclosure in top 3 if not already there
            if best_disclosure not in results[:3]:
                # Insert at position 2 (third position)
                results.insert(2, best_disclosure)
                # Remove duplicate if it exists later
                for i in range(3, len(results)):
                    if results[i] == best_disclosure:
                        results.pop(i)
                        break

        return results[:10]  # Return top 10 results

    def _calculate_recency_boost(self, metadata: Dict[str, Any]) -> float:
        """Calculate recency boost (reuse from DiversityReranker)"""
        diversity_reranker = DiversityReranker()
        return diversity_reranker._calculate_recency_boost(metadata)


class EnsembleReranker:
    """Ensemble reranker combining multiple strategies"""

    def __init__(self, rerankers: List[Reranker] = None, weights: List[float] = None):
        self.rerankers = rerankers or []
        self.weights = weights or [1.0] * len(self.rerankers)

        # Normalize weights
        total_weight = sum(self.weights)
        if total_weight > 0:
            self.weights = [w / total_weight for w in self.weights]

        logger.info(f"Initialized ensemble reranker with {len(self.rerankers)} strategies")

    async def rerank(self, query: str, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply ensemble reranking"""
        if not self.rerankers or len(results) <= 1:
            return results

        try:
            # Apply each reranker
            all_reranked_results = []

            for reranker in self.rerankers:
                if isinstance(reranker, CrossEncoderReranker):
                    reranked = await reranker.rerank(query, results.copy())
                else:
                    reranked = reranker.rerank(results.copy())
                all_reranked_results.append(reranked)

            # Combine scores using weighted average
            final_results = self._combine_results(all_reranked_results)

            # Sort by ensemble score
            final_results.sort(key=lambda x: x.get("ensemble_score", 0), reverse=True)

            return final_results

        except Exception as e:
            logger.error(f"Error in ensemble reranking: {e}")
            return results

    def _combine_results(self, all_results: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """Combine results from multiple rerankers"""
        if not all_results:
            return []

        # Create map of result ID to result data
        result_map = {}

        for i, results in enumerate(all_results):
            weight = self.weights[i] if i < len(self.weights) else 1.0

            for rank, result in enumerate(results):
                result_id = result.get("result_id", hash(result.get("content", "")))

                if result_id not in result_map:
                    result_map[result_id] = {"result": result.copy(), "scores": [], "ranks": []}

                # Store score and rank from this reranker
                score = result.get(
                    "reranked_score",
                    result.get("relevance_score", result.get("combined_score", 0.5)),
                )
                result_map[result_id]["scores"].append(score * weight)
                result_map[result_id]["ranks"].append(rank)

        # Calculate ensemble scores
        ensemble_results = []

        for result_id, data in result_map.items():
            result = data["result"]

            # Calculate weighted average score
            if data["scores"]:
                ensemble_score = sum(data["scores"]) / len(data["scores"])
            else:
                ensemble_score = result.get("relevance_score", 0.5)

            # Calculate average rank
            if data["ranks"]:
                avg_rank = sum(data["ranks"]) / len(data["ranks"])
            else:
                avg_rank = 0

            # Update result with ensemble metrics
            result["ensemble_score"] = ensemble_score
            result["average_rank"] = avg_rank
            result["reranker_count"] = len(data["scores"])

            ensemble_results.append(result)

        return ensemble_results
