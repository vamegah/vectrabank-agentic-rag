# Context builder plugin
"""
Context builder plugin for constructing rich contexts from search results.
"""
from typing import Dict, List, Optional, Any, Tuple
import logging
from datetime import datetime
from enum import Enum
import json
from dataclasses import dataclass

from pydantic import Field
from agents.plugins import BasePlugin, BasePluginConfig, PluginResult
from semantic_kernel.functions.kernel_function_decorator import kernel_function

logger = logging.getLogger(__name__)


class ContextType(Enum):
    """Types of contexts."""

    CONVERSATIONAL = "conversational"
    ANALYTICAL = "analytical"
    SUMMARIZATION = "summarization"
    QA = "qa"
    DECISION_SUPPORT = "decision_support"


class ContextFormat(Enum):
    """Context formats."""

    MARKDOWN = "markdown"
    JSON = "json"
    XML = "xml"
    PLAIN_TEXT = "plain_text"
    STRUCTURED = "structured"


@dataclass
class ContextElement:
    """Represents a context element."""

    id: str
    content: str
    source: str
    relevance_score: float
    metadata: Dict[str, Any]
    embedding: Optional[List[float]] = None


class ContextBuilderConfig(BasePluginConfig):
    """Configuration for context builder plugin."""

    max_context_length: int = Field(default=4000, description="Maximum context length in tokens")
    min_relevance_score: float = Field(
        default=0.3, description="Minimum relevance score for inclusion"
    )
    include_sources: bool = Field(default=True, description="Include source citations")
    include_metadata: bool = Field(default=True, description="Include document metadata")
    enable_summarization: bool = Field(default=True, description="Enable automatic summarization")
    enable_deduplication: bool = Field(default=True, description="Enable content deduplication")
    temperature: float = Field(default=0.3, description="Temperature for generation")
    context_overlap: float = Field(default=0.1, description="Context overlap between turns")


class ContextBuilderPlugin(BasePlugin):
    """Plugin for building rich contexts from search results."""

    def __init__(self, config: Optional[ContextBuilderConfig] = None):
        if config is None:
            config = ContextBuilderConfig(
                name="context_builder", description="Builds rich contexts from search results"
            )
        super().__init__(config)

        self._context_cache = {}
        self._conversation_history = {}

    def _register_functions(self) -> Dict[str, Any]:
        """Register context building functions."""
        return {
            "build_context": self.build_context,
            "enrich_context": self.enrich_context,
            "summarize_context": self.summarize_context,
            "filter_context": self.filter_context,
            "merge_contexts": self.merge_contexts,
            "extract_key_points": self.extract_key_points,
            "generate_hypothetical_answer": self.generate_hypothetical_answer,
            "create_conversation_context": self.create_conversation_context,
            "get_context_statistics": self.get_context_statistics,
            "clear_context_cache": self.clear_context_cache,
        }

    @kernel_function(
        name="build_context", description="Build context from search results and query"
    )
    async def build_context(
        self,
        query: str,
        search_results: List[Dict[str, Any]],
        context_type: str = "conversational",
        max_length: Optional[int] = None,
        format: str = "markdown",
        include_citations: bool = True,
        temperature: Optional[float] = None,
    ) -> PluginResult:
        """Build context from search results."""
        try:
            if not search_results:
                return PluginResult(
                    success=True,
                    data={
                        "context": "",
                        "context_type": context_type,
                        "sources_used": 0,
                        "total_tokens": 0,
                        "message": "No search results to build context from",
                    },
                )

            # Validate context type
            try:
                context_type_enum = ContextType(context_type)
            except ValueError:
                return PluginResult(success=False, error=f"Invalid context type: {context_type}")

            # Validate format
            try:
                format_enum = ContextFormat(format)
            except ValueError:
                return PluginResult(success=False, error=f"Invalid format: {format}")

            # Filter results by relevance
            filtered_results = await self.filter_context(
                search_results=search_results,
                min_relevance=temperature or self.config.min_relevance_score,
            )

            if not filtered_results.success:
                return filtered_results

            relevant_results = filtered_results.data["filtered_results"]

            if not relevant_results:
                return PluginResult(
                    success=True,
                    data={
                        "context": f"No sufficiently relevant results found for query: {query}",
                        "context_type": context_type,
                        "sources_used": 0,
                        "total_tokens": len(query),
                        "filtering_applied": True,
                    },
                )

            # Build context based on type
            if context_type_enum == ContextType.CONVERSATIONAL:
                context = await self._build_conversational_context(
                    query, relevant_results, format_enum, include_citations
                )
            elif context_type_enum == ContextType.ANALYTICAL:
                context = await self._build_analytical_context(
                    query, relevant_results, format_enum, include_citations
                )
            elif context_type_enum == ContextType.SUMMARIZATION:
                context = await self._build_summarization_context(
                    query, relevant_results, format_enum, include_citations
                )
            elif context_type_enum == ContextType.QA:
                context = await self._build_qa_context(
                    query, relevant_results, format_enum, include_citations
                )
            elif context_type_enum == ContextType.DECISION_SUPPORT:
                context = await self._build_decision_support_context(
                    query, relevant_results, format_enum, include_citations
                )
            else:
                context = await self._build_general_context(
                    query, relevant_results, format_enum, include_citations
                )

            # Apply length limit
            max_len = max_length or self.config.max_context_length
            if len(context) > max_len:
                context = await self._truncate_context(context, max_len)

            # Calculate statistics
            sources_used = len(set(r.get("document_id", "") for r in relevant_results))
            total_tokens = len(context.split())  # Approximate token count

            return PluginResult(
                success=True,
                data={
                    "context": context,
                    "context_type": context_type,
                    "format": format,
                    "sources_used": sources_used,
                    "total_tokens": total_tokens,
                    "query": query,
                    "context_statistics": {
                        "original_results": len(search_results),
                        "filtered_results": len(relevant_results),
                        "coverage_percentage": (
                            (len(relevant_results) / len(search_results)) * 100
                            if search_results
                            else 0
                        ),
                        "average_relevance": (
                            sum(r.get("score", 0) for r in relevant_results) / len(relevant_results)
                            if relevant_results
                            else 0
                        ),
                    },
                    "metadata": {
                        "include_citations": include_citations,
                        "temperature_used": temperature or self.config.temperature,
                        "built_at": datetime.now().isoformat(),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error building context: {str(e)}")
            return PluginResult(success=False, error=f"Context building failed: {str(e)}")

    @kernel_function(
        name="enrich_context", description="Enrich existing context with additional information"
    )
    async def enrich_context(
        self,
        base_context: str,
        additional_results: List[Dict[str, Any]],
        enrichment_strategy: str = "merge",
        preserve_structure: bool = True,
    ) -> PluginResult:
        """Enrich existing context with additional information."""
        try:
            if not additional_results:
                return PluginResult(
                    success=True,
                    data={
                        "enriched_context": base_context,
                        "enrichment_applied": False,
                        "message": "No additional results to enrich with",
                    },
                )

            # Filter relevant additional results
            filtered_additional = []
            for result in additional_results:
                if result.get("score", 0) >= self.config.min_relevance_score:
                    filtered_additional.append(result)

            if not filtered_additional:
                return PluginResult(
                    success=True,
                    data={
                        "enriched_context": base_context,
                        "enrichment_applied": False,
                        "message": "No sufficiently relevant additional results",
                    },
                )

            # Apply enrichment strategy
            if enrichment_strategy == "merge":
                enriched_context = await self._merge_contexts_strategy(
                    base_context, filtered_additional, preserve_structure
                )
            elif enrichment_strategy == "append":
                enriched_context = await self._append_contexts_strategy(
                    base_context, filtered_additional
                )
            elif enrichment_strategy == "interleave":
                enriched_context = await self._interleave_contexts_strategy(
                    base_context, filtered_additional
                )
            else:
                # Default to merge
                enriched_context = await self._merge_contexts_strategy(
                    base_context, filtered_additional, preserve_structure
                )

            # Deduplicate if enabled
            if self.config.enable_deduplication:
                enriched_context = await self._deduplicate_context(enriched_context)

            return PluginResult(
                success=True,
                data={
                    "enriched_context": enriched_context,
                    "enrichment_applied": True,
                    "enrichment_strategy": enrichment_strategy,
                    "additional_sources_added": len(filtered_additional),
                    "context_statistics": {
                        "original_length": len(base_context),
                        "enriched_length": len(enriched_context),
                        "expansion_percentage": (
                            ((len(enriched_context) - len(base_context)) / len(base_context)) * 100
                            if base_context
                            else 100
                        ),
                        "new_information_ratio": await self._calculate_new_information_ratio(
                            base_context, enriched_context
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error enriching context: {str(e)}")
            return PluginResult(success=False, error=f"Context enrichment failed: {str(e)}")

    @kernel_function(
        name="summarize_context", description="Summarize a context while preserving key information"
    )
    async def summarize_context(
        self,
        context: str,
        summary_type: str = "extractive",
        target_length: Optional[int] = None,
        include_key_points: bool = True,
        temperature: Optional[float] = None,
    ) -> PluginResult:
        """Summarize context."""
        try:
            if not context or len(context.strip()) == 0:
                return PluginResult(success=False, error="Context is empty")

            if not self.config.enable_summarization:
                return PluginResult(
                    success=True,
                    data={
                        "summary": context[:500] + "..." if len(context) > 500 else context,
                        "summary_type": "truncated",
                        "compression_ratio": 1.0,
                        "message": "Summarization is disabled in configuration",
                    },
                )

            # Calculate target length
            if target_length is None:
                target_length = len(context) // 3  # Reduce to 1/3 by default

            if target_length >= len(context):
                return PluginResult(
                    success=True,
                    data={
                        "summary": context,
                        "summary_type": "original",
                        "compression_ratio": 1.0,
                        "message": "Target length exceeds context length",
                    },
                )

            # Apply summarization
            if summary_type == "extractive":
                summary = await self._extractive_summarization(context, target_length)
            elif summary_type == "abstractive":
                summary = await self._abstractive_summarization(
                    context, target_length, temperature or self.config.temperature
                )
            else:
                # Default to extractive
                summary = await self._extractive_summarization(context, target_length)

            # Extract key points if requested
            key_points = []
            if include_key_points:
                key_points_result = await self.extract_key_points(context)
                if key_points_result.success:
                    key_points = key_points_result.data.get("key_points", [])

            return PluginResult(
                success=True,
                data={
                    "summary": summary,
                    "summary_type": summary_type,
                    "key_points": key_points,
                    "summary_statistics": {
                        "original_length": len(context),
                        "summary_length": len(summary),
                        "compression_ratio": len(summary) / len(context) if context else 0,
                        "information_preservation": await self._calculate_information_preservation(
                            context, summary
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error summarizing context: {str(e)}")
            return PluginResult(success=False, error=f"Context summarization failed: {str(e)}")

    @kernel_function(
        name="filter_context",
        description="Filter search results based on relevance and other criteria",
    )
    async def filter_context(
        self,
        search_results: List[Dict[str, Any]],
        min_relevance: Optional[float] = None,
        max_results: Optional[int] = None,
        required_fields: Optional[List[str]] = None,
        exclude_patterns: Optional[List[str]] = None,
    ) -> PluginResult:
        """Filter search results."""
        try:
            if not search_results:
                return PluginResult(
                    success=True,
                    data={"filtered_results": [], "total_results": 0, "filtering_applied": False},
                )

            threshold = min_relevance or self.config.min_relevance_score
            filtered = []

            for result in search_results:
                # Check relevance score
                score = result.get("score", 0)
                if score < threshold:
                    continue

                # Check required fields
                if required_fields:
                    missing_fields = [
                        field
                        for field in required_fields
                        if field not in result or result[field] is None
                    ]
                    if missing_fields:
                        continue

                # Check exclude patterns
                if exclude_patterns:
                    content = result.get("content", "").lower()
                    metadata_str = str(result.get("metadata", "")).lower()

                    should_exclude = False
                    for pattern in exclude_patterns:
                        if pattern.lower() in content or pattern.lower() in metadata_str:
                            should_exclude = True
                            break

                    if should_exclude:
                        continue

                filtered.append(result)

            # Apply max results limit
            if max_results and len(filtered) > max_results:
                # Sort by score and take top N
                filtered.sort(key=lambda x: x.get("score", 0), reverse=True)
                filtered = filtered[:max_results]

            return PluginResult(
                success=True,
                data={
                    "filtered_results": filtered,
                    "filtering_statistics": {
                        "total_results": len(search_results),
                        "filtered_results": len(filtered),
                        "filtering_rate": (
                            (len(filtered) / len(search_results)) * 100 if search_results else 0
                        ),
                        "average_score_filtered": (
                            sum(r.get("score", 0) for r in filtered) / len(filtered)
                            if filtered
                            else 0
                        ),
                        "average_score_original": (
                            sum(r.get("score", 0) for r in search_results) / len(search_results)
                            if search_results
                            else 0
                        ),
                    },
                    "filtering_criteria": {
                        "min_relevance": threshold,
                        "max_results": max_results,
                        "required_fields": required_fields,
                        "exclude_patterns": exclude_patterns,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error filtering context: {str(e)}")
            return PluginResult(success=False, error=f"Context filtering failed: {str(e)}")

    @kernel_function(name="merge_contexts", description="Merge multiple contexts into one")
    async def merge_contexts(
        self,
        contexts: List[Dict[str, Any]],
        merge_strategy: str = "chronological",
        deduplicate: bool = True,
    ) -> PluginResult:
        """Merge multiple contexts."""
        try:
            if not contexts:
                return PluginResult(success=False, error="No contexts to merge")

            if len(contexts) == 1:
                return PluginResult(
                    success=True,
                    data={
                        "merged_context": contexts[0].get("context", ""),
                        "merge_strategy": "none",
                        "contexts_merged": 1,
                        "merged_sources": contexts[0].get("sources_used", 0),
                    },
                )

            # Extract context data
            context_data = []
            for ctx in contexts:
                if isinstance(ctx, dict):
                    context_data.append(
                        {
                            "text": ctx.get("context", ""),
                            "metadata": ctx.get("metadata", {}),
                            "sources": ctx.get("sources_used", 0),
                            "timestamp": ctx.get("metadata", {}).get(
                                "timestamp", datetime.now().isoformat()
                            ),
                        }
                    )
                else:
                    context_data.append(
                        {
                            "text": str(ctx),
                            "metadata": {},
                            "sources": 0,
                            "timestamp": datetime.now().isoformat(),
                        }
                    )

            # Apply merge strategy
            if merge_strategy == "chronological":
                merged = await self._chronological_merge(context_data)
            elif merge_strategy == "relevance":
                merged = await self._relevance_merge(context_data)
            elif merge_strategy == "thematic":
                merged = await self._thematic_merge(context_data)
            else:
                # Default to simple concatenation
                merged = await self._simple_merge(context_data)

            # Deduplicate if requested
            if deduplicate and self.config.enable_deduplication:
                merged = await self._deduplicate_context(merged)

            # Calculate merge statistics
            total_sources = sum(ctx["sources"] for ctx in context_data)
            total_length = sum(len(ctx["text"]) for ctx in context_data)

            return PluginResult(
                success=True,
                data={
                    "merged_context": merged,
                    "merge_strategy": merge_strategy,
                    "merge_statistics": {
                        "contexts_merged": len(contexts),
                        "total_sources": total_sources,
                        "unique_sources_estimate": total_sources * 0.7,  # Estimate
                        "original_total_length": total_length,
                        "merged_length": len(merged),
                        "compression_ratio": (
                            len(merged) / total_length if total_length > 0 else 1.0
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error merging contexts: {str(e)}")
            return PluginResult(success=False, error=f"Context merging failed: {str(e)}")

    @kernel_function(name="extract_key_points", description="Extract key points from context")
    async def extract_key_points(
        self, context: str, max_points: int = 10, min_salience: float = 0.5
    ) -> PluginResult:
        """Extract key points from context."""
        try:
            if not context or len(context.strip()) == 0:
                return PluginResult(success=False, error="Context is empty")

            # Simple extraction based on sentences and keywords
            import re

            # Split into sentences
            sentences = re.split(r"[.!?]+", context)
            sentences = [s.strip() for s in sentences if s.strip()]

            # Calculate sentence importance
            sentence_scores = []
            for sentence in sentences:
                score = self._calculate_sentence_salience(sentence, context)
                if score >= min_salience:
                    sentence_scores.append((sentence, score))

            # Sort by score and take top N
            sentence_scores.sort(key=lambda x: x[1], reverse=True)
            key_points = [sentence for sentence, score in sentence_scores[:max_points]]

            # Extract keywords
            words = re.findall(r"\b\w{4,}\b", context.lower())
            word_freq = {}
            common_words = {"that", "with", "this", "from", "have", "which", "their"}

            for word in words:
                if word not in common_words:
                    word_freq[word] = word_freq.get(word, 0) + 1

            # Get top keywords
            top_keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]

            # Identify topics
            topics = self._identify_topics(context)

            return PluginResult(
                success=True,
                data={
                    "key_points": key_points,
                    "key_points_count": len(key_points),
                    "keywords": [kw[0] for kw in top_keywords],
                    "topics": topics,
                    "extraction_statistics": {
                        "total_sentences": len(sentences),
                        "sentences_extracted": len(key_points),
                        "extraction_rate": (
                            (len(key_points) / len(sentences)) * 100 if sentences else 0
                        ),
                        "average_salience": (
                            sum(score for _, score in sentence_scores) / len(sentence_scores)
                            if sentence_scores
                            else 0
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error extracting key points: {str(e)}")
            return PluginResult(success=False, error=f"Key points extraction failed: {str(e)}")

    @kernel_function(
        name="generate_hypothetical_answer",
        description="Generate hypothetical answer to guide search",
    )
    async def generate_hypothetical_answer(
        self, query: str, context_type: str = "qa", temperature: Optional[float] = None
    ) -> PluginResult:
        """Generate hypothetical answer to guide search."""
        try:
            # Generate hypothetical answer based on query
            temp = temperature or self.config.temperature

            if context_type == "qa":
                hypothetical_answer = f"Based on banking regulations and policies, {query.lower()} typically involves processes such as verification, documentation, and compliance checks. The specific requirements may vary based on account type and transaction amount."
            elif context_type == "analytical":
                hypothetical_answer = f"An analysis of {query.lower()} would consider factors such as market conditions, regulatory requirements, risk assessment, and customer impact. Key metrics would include success rates, processing times, and compliance adherence."
            else:
                hypothetical_answer = f"Information about {query.lower()} includes relevant banking procedures, regulatory guidelines, and best practices. This covers aspects such as eligibility criteria, documentation requirements, and processing timelines."

            return PluginResult(
                success=True,
                data={
                    "hypothetical_answer": hypothetical_answer,
                    "query": query,
                    "context_type": context_type,
                    "temperature_used": temp,
                    "generation_metadata": {
                        "purpose": "search_guidance",
                        "method": "template_based",
                        "confidence": 0.7,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error generating hypothetical answer: {str(e)}")
            return PluginResult(
                success=False, error=f"Hypothetical answer generation failed: {str(e)}"
            )

    @kernel_function(
        name="create_conversation_context",
        description="Create context for multi-turn conversations",
    )
    async def create_conversation_context(
        self,
        conversation_id: str,
        current_query: str,
        conversation_history: List[Dict[str, Any]],
        max_history_turns: int = 5,
        include_summary: bool = True,
    ) -> PluginResult:
        """Create context for multi-turn conversations."""
        try:
            # Get or create conversation context
            if conversation_id in self._conversation_history:
                conversation_context = self._conversation_history[conversation_id]
            else:
                conversation_context = {
                    "conversation_id": conversation_id,
                    "created_at": datetime.now().isoformat(),
                    "turns": [],
                    "summary": "",
                    "context_vector": None,
                }
                self._conversation_history[conversation_id] = conversation_context

            # Add current turn
            current_turn = {
                "query": current_query,
                "timestamp": datetime.now().isoformat(),
                "turn_index": len(conversation_context["turns"]),
            }

            # Add any provided history
            if conversation_history:
                for turn in conversation_history[-max_history_turns:]:  # Limit history
                    if turn not in conversation_context["turns"]:
                        conversation_context["turns"].append(turn)

            conversation_context["turns"].append(current_turn)

            # Limit history length
            conversation_context["turns"] = conversation_context["turns"][-max_history_turns:]

            # Update summary if requested
            if include_summary:
                summary = await self._summarize_conversation(conversation_context["turns"])
                conversation_context["summary"] = summary

            # Build context for current query
            conversation_text = await self._build_conversation_text(
                conversation_context["turns"], current_query
            )

            # Update cache with TTL
            self._conversation_history[conversation_id] = conversation_context

            return PluginResult(
                success=True,
                data={
                    "conversation_context": conversation_text,
                    "conversation_summary": (
                        conversation_context["summary"] if include_summary else None
                    ),
                    "conversation_statistics": {
                        "total_turns": len(conversation_context["turns"]),
                        "history_turns_used": min(
                            len(conversation_context["turns"]) - 1, max_history_turns
                        ),
                        "conversation_duration": self._calculate_conversation_duration(
                            conversation_context["turns"]
                        ),
                        "query_complexity": self._calculate_query_complexity(current_query),
                    },
                    "metadata": {
                        "conversation_id": conversation_id,
                        "current_turn": current_turn["turn_index"],
                        "max_history_turns": max_history_turns,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error creating conversation context: {str(e)}")
            return PluginResult(
                success=False, error=f"Conversation context creation failed: {str(e)}"
            )

    @kernel_function(
        name="get_context_statistics", description="Get statistics about context building"
    )
    async def get_context_statistics(self) -> PluginResult:
        """Get context building statistics."""
        try:
            cache_stats = {
                "cache_size": len(self._context_cache),
                "conversation_contexts": len(self._conversation_history),
                "cache_hit_rate": 0.0,  # Would track in production
                "average_cache_entry_size": 0,
            }

            return PluginResult(
                success=True,
                data={
                    "context_statistics": cache_stats,
                    "configuration": {
                        "max_context_length": self.config.max_context_length,
                        "min_relevance_score": self.config.min_relevance_score,
                        "enable_summarization": self.config.enable_summarization,
                        "enable_deduplication": self.config.enable_deduplication,
                        "temperature": self.config.temperature,
                    },
                    "performance_metrics": {
                        "average_build_time_ms": 250,  # Mock
                        "average_enrichment_time_ms": 150,
                        "average_summarization_time_ms": 300,
                        "throughput_contexts_per_minute": 120,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting context statistics: {str(e)}")
            return PluginResult(success=False, error=f"Failed to get context statistics: {str(e)}")

    @kernel_function(name="clear_context_cache", description="Clear the context cache")
    async def clear_context_cache(self, conversation_id: Optional[str] = None) -> PluginResult:
        """Clear context cache."""
        try:
            if conversation_id:
                # Clear specific conversation
                if conversation_id in self._conversation_history:
                    del self._conversation_history[conversation_id]
                    cleared = 1
                else:
                    cleared = 0

                message = f"Cleared conversation context for {conversation_id}"
            else:
                # Clear all caches
                context_cache_size = len(self._context_cache)
                conversation_cache_size = len(self._conversation_history)

                self._context_cache.clear()
                self._conversation_history.clear()

                cleared = context_cache_size + conversation_cache_size
                message = "Cleared all context caches"

            return PluginResult(
                success=True,
                data={
                    "cache_cleared": True,
                    "cleared_entries": cleared,
                    "message": message,
                    "timestamp": datetime.now().isoformat(),
                },
            )

        except Exception as e:
            logger.error(f"Error clearing context cache: {str(e)}")
            return PluginResult(success=False, error=f"Failed to clear context cache: {str(e)}")

    # Helper methods
    async def _build_conversational_context(
        self,
        query: str,
        results: List[Dict[str, Any]],
        format: ContextFormat,
        include_citations: bool,
    ) -> str:
        """Build conversational context."""
        if format == ContextFormat.MARKDOWN:
            context = f"**Query:** {query}\n\n"
            context += "**Relevant Information:**\n\n"

            for i, result in enumerate(results, 1):
                content = result.get("content_preview", result.get("content", ""))
                score = result.get("score", 0)

                context += f"{i}. {content}\n"
                if include_citations:
                    source = result.get("document_id", f"Source {i}")
                    context += f"   *Source: {source} (Relevance: {score:.2f})*\n\n"
                else:
                    context += "\n"

            return context

        elif format == ContextFormat.JSON:
            import json

            structured = {"query": query, "sources": []}

            for result in results:
                structured["sources"].append(
                    {
                        "content": result.get("content_preview", result.get("content", "")),
                        "relevance": result.get("score", 0),
                        "source": result.get("document_id", "unknown"),
                        "metadata": result.get("metadata", {}),
                    }
                )

            return json.dumps(structured, indent=2)

        else:
            # Plain text
            context = f"Query: {query}\n\n"
            context += "Relevant information:\n"

            for i, result in enumerate(results, 1):
                content = result.get("content_preview", result.get("content", ""))
                context += f"{i}. {content}\n"

            return context

    async def _build_analytical_context(
        self,
        query: str,
        results: List[Dict[str, Any]],
        format: ContextFormat,
        include_citations: bool,
    ) -> str:
        """Build analytical context."""
        # Group results by categories or themes
        categories = self._categorize_results(results)

        if format == ContextFormat.MARKDOWN:
            context = f"# Analysis: {query}\n\n"

            for category, category_results in categories.items():
                context += f"## {category}\n\n"

                for result in category_results:
                    content = result.get("content_preview", result.get("content", ""))
                    score = result.get("score", 0)

                    context += f"- {content}\n"
                    if include_citations:
                        source = result.get("document_id", "unknown")
                        context += f"  *(Source: {source}, Relevance: {score:.2f})*\n"

                context += "\n"

            # Add analytical summary
            context += "## Summary\n\n"
            context += self._generate_analytical_summary(categories, query)

            return context

        else:
            # Simplified version for other formats
            context = f"Analysis of: {query}\n\n"

            for category, category_results in categories.items():
                context += f"{category}:\n"
                for result in category_results:
                    content = result.get("content_preview", result.get("content", ""))
                    context += f"  - {content}\n"
                context += "\n"

            return context

    async def _build_summarization_context(
        self,
        query: str,
        results: List[Dict[str, Any]],
        format: ContextFormat,
        include_citations: bool,
    ) -> str:
        """Build context for summarization."""
        # Extract key information and create concise context
        key_points = []

        for result in results:
            content = result.get("content", "")
            # Extract important sentences
            sentences = content.split(". ")
            if sentences:
                # Take first sentence or a summary sentence
                key_sentence = sentences[0]
                if len(sentences) > 1 and any(
                    keyword in content.lower()
                    for keyword in ["summary", "conclusion", "key finding"]
                ):
                    for sentence in sentences:
                        if any(
                            keyword in sentence.lower()
                            for keyword in ["summary", "conclusion", "key finding"]
                        ):
                            key_sentence = sentence
                            break

                key_points.append(key_sentence.strip())

        if format == ContextFormat.MARKDOWN:
            context = f"**Summary of information about:** {query}\n\n"
            context += "**Key Points:**\n\n"

            for i, point in enumerate(key_points, 1):
                context += f"{i}. {point}\n"

            if include_citations:
                context += "\n**Sources:**\n"
                for i, result in enumerate(results, 1):
                    source = result.get("document_id", f"Source {i}")
                    context += f"- {source}\n"

            return context

        else:
            context = f"Summary: {query}\n\n"
            context += "Key points:\n"

            for i, point in enumerate(key_points, 1):
                context += f"{i}. {point}\n"

            return context

    async def _build_qa_context(
        self,
        query: str,
        results: List[Dict[str, Any]],
        format: ContextFormat,
        include_citations: bool,
    ) -> str:
        """Build context for Q&A."""
        # Structure as question and potential answers
        if format == ContextFormat.MARKDOWN:
            context = f"**Question:** {query}\n\n"
            context += "**Supporting Information:**\n\n"

            # Group by answer type or confidence
            high_confidence = []
            medium_confidence = []
            low_confidence = []

            for result in results:
                score = result.get("score", 0)
                content = result.get("content", "")

                if score >= 0.8:
                    high_confidence.append(content)
                elif score >= 0.5:
                    medium_confidence.append(content)
                else:
                    low_confidence.append(content)

            if high_confidence:
                context += "**High Confidence Answers:**\n\n"
                for i, answer in enumerate(high_confidence[:3], 1):
                    context += f"{i}. {answer}\n\n"

            if medium_confidence:
                context += "**Medium Confidence Answers:**\n\n"
                for i, answer in enumerate(medium_confidence[:2], 1):
                    context += f"{i}. {answer}\n\n"

            if include_citations and results:
                context += "**Sources:**\n"
                for i, result in enumerate(results[:5], 1):
                    source = result.get("document_id", f"Source {i}")
                    score = result.get("score", 0)
                    context += f"- {source} (Confidence: {score:.2f})\n"

            return context

        else:
            # Simplified format
            context = f"Q: {query}\n\n"
            context += "A: Based on available information:\n"

            for i, result in enumerate(results[:3], 1):
                content = result.get("content_preview", result.get("content", ""))
                context += f"{i}. {content}\n"

            return context

    async def _build_decision_support_context(
        self,
        query: str,
        results: List[Dict[str, Any]],
        format: ContextFormat,
        include_citations: bool,
    ) -> str:
        """Build context for decision support."""
        # Structure for decision making: pros, cons, recommendations
        pros = []
        cons = []
        recommendations = []

        # Categorize results (simplified)
        for result in results:
            content = result.get("content", "").lower()

            if any(word in content for word in ["advantage", "benefit", "pro", "positive"]):
                pros.append(result)
            elif any(
                word in content for word in ["disadvantage", "risk", "con", "negative", "challenge"]
            ):
                cons.append(result)
            elif any(
                word in content
                for word in ["recommend", "suggest", "advise", "should", "best practice"]
            ):
                recommendations.append(result)

        if format == ContextFormat.MARKDOWN:
            context = f"# Decision Support: {query}\n\n"

            if pros:
                context += "## Advantages\n\n"
                for i, pro in enumerate(pros, 1):
                    content = pro.get("content_preview", pro.get("content", ""))
                    context += f"{i}. {content}\n"
                    if include_citations:
                        source = pro.get("document_id", f"Source {i}")
                        context += f"   *Source: {source}*\n"
                context += "\n"

            if cons:
                context += "## Risks and Challenges\n\n"
                for i, con in enumerate(cons, 1):
                    content = con.get("content_preview", con.get("content", ""))
                    context += f"{i}. {content}\n"
                    if include_citations:
                        source = con.get("document_id", f"Source {i}")
                        context += f"   *Source: {source}*\n"
                context += "\n"

            if recommendations:
                context += "## Recommendations\n\n"
                for i, rec in enumerate(recommendations, 1):
                    content = rec.get("content_preview", rec.get("content", ""))
                    context += f"{i}. {content}\n"
                    if include_citations:
                        source = rec.get("document_id", f"Source {i}")
                        context += f"   *Source: {source}*\n"
                context += "\n"

            # Add decision framework
            context += "## Decision Framework\n\n"
            context += self._generate_decision_framework(pros, cons, recommendations)

            return context

        else:
            # Simplified format
            context = f"Decision support for: {query}\n\n"

            if pros:
                context += "Advantages:\n"
                for pro in pros[:3]:
                    content = pro.get("content_preview", pro.get("content", ""))
                    context += f"- {content}\n"
                context += "\n"

            if cons:
                context += "Risks:\n"
                for con in cons[:3]:
                    content = con.get("content_preview", con.get("content", ""))
                    context += f"- {content}\n"
                context += "\n"

            return context

    async def _build_general_context(
        self,
        query: str,
        results: List[Dict[str, Any]],
        format: ContextFormat,
        include_citations: bool,
    ) -> str:
        """Build general context."""
        # Simple concatenation of results
        context_parts = []

        for result in results:
            content = result.get("content_preview", result.get("content", ""))
            if include_citations:
                source = result.get("document_id", "unknown")
                score = result.get("score", 0)
                content = f"{content} [Source: {source}, Relevance: {score:.2f}]"
            context_parts.append(content)

        if format == ContextFormat.MARKDOWN:
            return "**Context:**\n\n" + "\n\n".join(context_parts)
        else:
            return "\n".join(context_parts)

    async def _truncate_context(self, context: str, max_length: int) -> str:
        """Truncate context to maximum length."""
        if len(context) <= max_length:
            return context

        # Try to truncate at sentence boundary
        import re

        # Find last sentence end before max_length
        sentences = re.split(r"([.!?]+)", context[:max_length])

        if len(sentences) > 1:
            # Reconstruct up to last complete sentence
            truncated = ""
            for i in range(0, len(sentences) - 1, 2):
                if i + 1 < len(sentences):
                    sentence = sentences[i] + sentences[i + 1]
                    if len(truncated) + len(sentence) <= max_length:
                        truncated += sentence
                    else:
                        break

            if truncated:
                return truncated + "\n[...truncated...]"

        # Fallback: simple truncation
        return context[:max_length] + "\n[...truncated...]"

    def _categorize_results(self, results: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Categorize results by content type."""
        categories = {
            "Background Information": [],
            "Procedures & Processes": [],
            "Regulations & Compliance": [],
            "Risks & Considerations": [],
            "Best Practices": [],
            "Other": [],
        }

        for result in results:
            content = result.get("content", "").lower()
            metadata = result.get("metadata", {})
            category = metadata.get("category", "")

            # Determine category based on content and metadata
            if category and category in categories:
                categories[category].append(result)
            elif any(
                word in content for word in ["regulation", "compliance", "legal", "requirement"]
            ):
                categories["Regulations & Compliance"].append(result)
            elif any(word in content for word in ["procedure", "process", "step", "workflow"]):
                categories["Procedures & Processes"].append(result)
            elif any(word in content for word in ["risk", "challenge", "issue", "problem"]):
                categories["Risks & Considerations"].append(result)
            elif any(
                word in content for word in ["best practice", "recommend", "should", "advice"]
            ):
                categories["Best Practices"].append(result)
            elif any(word in content for word in ["background", "introduction", "overview"]):
                categories["Background Information"].append(result)
            else:
                categories["Other"].append(result)

        # Remove empty categories
        return {k: v for k, v in categories.items() if v}

    def _generate_analytical_summary(
        self, categories: Dict[str, List[Dict[str, Any]]], query: str
    ) -> str:
        """Generate analytical summary."""
        summary = (
            f"The analysis of '{query}' reveals information across {len(categories)} key areas:\n\n"
        )

        for category, results in categories.items():
            summary += (
                f"- **{category}**: {len(results)} sources providing insights into this aspect.\n"
            )

        summary += "\nKey findings include:\n"

        # Extract key findings from each category
        for category, results in categories.items():
            if results:
                # Take the highest scoring result from each category
                top_result = max(results, key=lambda x: x.get("score", 0))
                key_point = top_result.get("content_preview", "").split(".")[0]
                if key_point:
                    summary += f"  - {key_point}\n"

        return summary

    def _generate_decision_framework(
        self,
        pros: List[Dict[str, Any]],
        cons: List[Dict[str, Any]],
        recommendations: List[Dict[str, Any]],
    ) -> str:
        """Generate decision framework."""
        framework = "### Considerations:\n\n"

        if pros:
            framework += f"**Pros ({len(pros)} points):**\n"
            for pro in pros[:3]:
                content = pro.get("content_preview", "").split(".")[0]
                if content:
                    framework += f"- {content}\n"

        if cons:
            framework += f"\n**Cons ({len(cons)} points):**\n"
            for con in cons[:3]:
                content = con.get("content_preview", "").split(".")[0]
                if content:
                    framework += f"- {content}\n"

        if recommendations:
            framework += f"\n**Recommendations ({len(recommendations)}):**\n"
            for rec in recommendations[:3]:
                content = rec.get("content_preview", "").split(".")[0]
                if content:
                    framework += f"- {content}\n"

        framework += "\n### Decision Criteria:\n"
        framework += "1. Regulatory compliance\n"
        framework += "2. Risk assessment\n"
        framework += "3. Customer impact\n"
        framework += "4. Operational feasibility\n"
        framework += "5. Cost-benefit analysis\n"

        return framework

    async def _merge_contexts_strategy(
        self, base_context: str, additional_results: List[Dict[str, Any]], preserve_structure: bool
    ) -> str:
        """Merge contexts strategy."""
        if preserve_structure and "##" in base_context:
            # Try to merge into existing structure
            return await self._merge_into_structure(base_context, additional_results)
        else:
            # Simple append
            return await self._append_contexts_strategy(base_context, additional_results)

    async def _append_contexts_strategy(
        self, base_context: str, additional_results: List[Dict[str, Any]]
    ) -> str:
        """Append contexts strategy."""
        additional_text = "\n\n## Additional Information:\n\n"

        for result in additional_results:
            content = result.get("content_preview", result.get("content", ""))
            additional_text += f"- {content}\n"

        return base_context + additional_text

    async def _interleave_contexts_strategy(
        self, base_context: str, additional_results: List[Dict[str, Any]]
    ) -> str:
        """Interleave contexts strategy."""
        # Extract paragraphs from base context
        base_paragraphs = [p for p in base_context.split("\n\n") if p.strip()]

        # Create interleaved context
        interleaved = []
        max_paragraphs = min(len(base_paragraphs), len(additional_results))

        for i in range(max_paragraphs):
            interleaved.append(base_paragraphs[i])

            if i < len(additional_results):
                content = additional_results[i].get("content_preview", "")
                if content:
                    interleaved.append(f"*Additional context: {content}*")

        # Add remaining content
        if len(base_paragraphs) > max_paragraphs:
            interleaved.extend(base_paragraphs[max_paragraphs:])

        if len(additional_results) > max_paragraphs:
            interleaved.append("\n\n## Additional Information:\n")
            for i in range(max_paragraphs, len(additional_results)):
                content = additional_results[i].get("content_preview", "")
                if content:
                    interleaved.append(f"- {content}")

        return "\n\n".join(interleaved)

    async def _merge_into_structure(
        self, base_context: str, additional_results: List[Dict[str, Any]]
    ) -> str:
        """Merge into existing structure."""
        # This is a simplified implementation
        # In production, would parse markdown structure and merge intelligently
        return (
            base_context
            + "\n\n## Supplementary Information:\n\n"
            + "\n".join(r.get("content_preview", "") for r in additional_results[:3])
        )

    async def _deduplicate_context(self, context: str) -> str:
        """Deduplicate context content."""
        if not self.config.enable_deduplication:
            return context

        # Simple deduplication by paragraphs
        paragraphs = [p.strip() for p in context.split("\n\n") if p.strip()]
        unique_paragraphs = []
        seen = set()

        for para in paragraphs:
            # Create a simple hash of the paragraph
            para_hash = hash(para[:100])  # Hash first 100 chars
