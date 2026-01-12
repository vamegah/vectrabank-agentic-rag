# FAQ agent
"""
FAQ Agent - Handles frequently asked questions and knowledge base queries.
"""
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
import re
import json

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent, RAGConfig, RetrievalResult
import logging

logger = logging.getLogger(__name__)


class FAQCategory(Enum):
    """FAQ categories."""

    ACCOUNTS = "accounts"
    TRANSACTIONS = "transactions"
    CARDS = "cards"
    LOANS = "loans"
    INVESTMENTS = "investments"
    SECURITY = "security"
    FEES = "fees"
    ONLINE_BANKING = "online_banking"
    MOBILE_APP = "mobile_app"
    BRANCH_SERVICES = "branch_services"
    INTERNATIONAL = "international"
    BUSINESS_BANKING = "business_banking"


class FAQDifficulty(Enum):
    """FAQ difficulty levels."""

    BASIC = "basic"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class FAQEntry(BaseModel):
    """FAQ entry model."""

    faq_id: str
    question: str
    answer: str
    category: FAQCategory
    difficulty: FAQDifficulty = FAQDifficulty.BASIC
    tags: List[str] = []
    views: int = 0
    helpful_count: int = 0
    not_helpful_count: int = 0
    last_asked: Optional[datetime] = None
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)
    source: str = "manual"
    related_faqs: List[str] = []
    version: str = "1.0"


class UserFeedback(BaseModel):
    """User feedback on FAQ answers."""

    feedback_id: str
    faq_id: str
    user_id: str
    was_helpful: bool
    feedback_text: Optional[str] = None
    suggested_improvement: Optional[str] = None
    rating: Optional[int] = None  # 1-5 scale
    created_at: datetime = datetime.utcnow()


class QueryPattern(BaseModel):
    """Pattern for matching user queries to FAQs."""

    pattern_id: str
    faq_id: str
    pattern: str  # Regex pattern or keyword list
    confidence: float = 0.8
    match_type: str = "keyword"  # keyword, regex, semantic
    created_at: datetime = datetime.utcnow()


class FAQAgent(RAGAgent):
    """
    FAQ Agent for handling frequently asked questions and knowledge base queries.

    Responsibilities:
    - FAQ management and curation
    - Natural language query understanding
    - Answer ranking and selection
    - User feedback collection and analysis
    - FAQ performance monitoring
    - Knowledge gap identification
    """

    def __init__(
        self,
        agent_id: str = "faq_agent_001",
        name: str = "FAQ Assistant",
        description: str = "Handles frequently asked questions and knowledge base queries",
        **kwargs,
    ):
        """
        Initialize FAQ Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for FAQ knowledge base
        rag_config = RAGConfig(
            retrieval_top_k=5,
            similarity_threshold=0.6,
            max_context_length=2500,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.FAQ,
            name=name,
            description=description,
            capabilities=[AgentCapability.TEXT_GENERATION, AgentCapability.DATA_RETRIEVAL],
            rag_config=rag_config,
            knowledge_base_name="banking_faq",
            **kwargs,
        )

        # FAQ management
        self.faq_entries: Dict[str, FAQEntry] = {}
        self.query_patterns: Dict[str, List[QueryPattern]] = defaultdict(list)
        self.user_feedback: List[UserFeedback] = []

        # Query understanding
        self.synonyms = self._initialize_synonyms()

        # Performance tracking
        self.query_log: List[Dict[str, Any]] = []

        # Initialize with sample FAQs
        self._initialize_sample_faqs()

    def _initialize_synonyms(self) -> Dict[str, List[str]]:
        """Initialize synonyms for query understanding."""
        return {
            "balance": ["amount", "money", "funds", "available"],
            "statement": ["transactions", "history", "record", "account activity"],
            "transfer": ["send", "move", "wire", "payment", "remit"],
            "fee": ["charge", "cost", "price", "commission"],
            "card": ["debit", "credit", "plastic", "ATM card"],
            "password": ["pin", "passcode", "security code", "login"],
            "account": ["bank account", "checking", "savings", "deposit"],
            "loan": ["mortgage", "borrow", "advance", "credit"],
            "interest": ["rate", "APR", "yield", "return"],
            "withdraw": ["take out", "pull out", "remove", "cash out"],
        }

    def _initialize_sample_faqs(self):
        """Initialize with sample FAQ entries."""
        sample_faqs = [
            {
                "faq_id": "FAQ001",
                "question": "How do I check my account balance?",
                "answer": """You can check your account balance through several methods:

1. **Online Banking**: Log in to your account at vectrabank.com
2. **Mobile App**: Use the VectraBank mobile app (available on iOS and Android)
3. **ATM**: Visit any VectraBank ATM and use your card
4. **Phone Banking**: Call 1-800-VECTRA-1 (available 24/7)
5. **Branch Visit**: Visit any VectraBank branch with your ID

For security, we recommend using our secure online channels.""",
                "category": FAQCategory.ACCOUNTS,
                "difficulty": FAQDifficulty.BASIC,
                "tags": ["balance", "account", "checking", "online", "mobile"],
            },
            {
                "faq_id": "FAQ002",
                "question": "What should I do if my card is lost or stolen?",
                "answer": """If your VectraBank card is lost or stolen, take these immediate steps:

**Immediate Actions:**
1. **Freeze your card** through the mobile app or online banking
2. **Report the loss** by calling 1-800-VECTRA-1 (available 24/7)
3. **Monitor your account** for unauthorized transactions

**Card Replacement:**
- New card will arrive in 5-7 business days
- Emergency card available at any branch during business hours
- No fee for first replacement due to theft or loss

**Security Tips:**
- Set up transaction alerts in the mobile app
- Use virtual cards for online purchases
- Enable two-factor authentication

**Important:** Report within 2 business days to limit liability to $50.""",
                "category": FAQCategory.CARDS,
                "difficulty": FAQDifficulty.BASIC,
                "tags": ["lost card", "stolen", "security", "replacement", "fraud"],
            },
            {
                "faq_id": "FAQ003",
                "question": "How long do wire transfers take?",
                "answer": """Wire transfer processing times depend on several factors:

**Domestic Wire Transfers:**
- **Same Day**: If initiated before 2 PM EST on business days
- **Next Day**: If initiated after 2 PM EST or on weekends/holidays
- **Fee**: $25 per transfer

**International Wire Transfers:**
- **1-2 Business Days**: Standard processing time
- **Fee**: $45 per transfer (additional intermediary bank fees may apply)
- **Requirements**: Complete recipient details including SWIFT/BIC code

**Cut-off Times:**
- Online/Mobile: 2 PM EST for same-day processing
- Branch: Varies by location, typically 3 PM EST

**Important:** Always verify recipient details before sending. Wire transfers cannot be cancelled once initiated.""",
                "category": FAQCategory.TRANSACTIONS,
                "difficulty": FAQDifficulty.INTERMEDIATE,
                "tags": ["wire transfer", "international", "processing time", "fees"],
            },
            {
                "faq_id": "FAQ004",
                "question": "What is the minimum balance for a savings account?",
                "answer": """VectraBank offers several savings account options with different minimum balance requirements:

**Basic Savings Account:**
- Minimum opening deposit: $100
- Monthly maintenance fee: $5 (waived with $300 minimum daily balance)
- Interest rate: 0.05% APY

**High-Yield Savings Account:**
- Minimum opening deposit: $1,000
- Monthly maintenance fee: $0 (no minimum balance requirement)
- Interest rate: 4.25% APY

**Money Market Account:**
- Minimum opening deposit: $2,500
- Monthly maintenance fee: $12 (waived with $10,000 minimum balance)
- Interest rate: 4.50% APY

**Student Savings Account:**
- Minimum opening deposit: $25
- Monthly maintenance fee: $0 for students under 25
- Interest rate: 0.10% APY

**Note:** Minimum balance requirements are checked monthly. Falling below may result in fees.""",
                "category": FAQCategory.ACCOUNTS,
                "difficulty": FAQDifficulty.BASIC,
                "tags": ["savings", "minimum balance", "fees", "interest", "accounts"],
            },
        ]

        for faq_data in sample_faqs:
            self._add_faq_internal(faq_data)

    def _add_faq_internal(self, faq_data: Dict[str, Any]):
        """Add FAQ internally."""
        faq_entry = FAQEntry(**faq_data)
        self.faq_entries[faq_entry.faq_id] = faq_entry

        # Create query patterns
        self._create_query_patterns(faq_entry)

    def _create_query_patterns(self, faq_entry: FAQEntry):
        """Create query patterns for FAQ matching."""
        patterns = []

        # Create keyword patterns from question
        question_words = set(re.findall(r"\b\w+\b", faq_entry.question.lower()))

        # Remove common stop words
        stop_words = {"how", "do", "i", "what", "is", "the", "a", "an", "for", "to", "with"}
        keywords = [word for word in question_words if word not in stop_words and len(word) > 2]

        # Create patterns for top keywords
        for keyword in keywords[:5]:  # Use top 5 keywords
            pattern = QueryPattern(
                pattern_id=f"PAT{faq_entry.faq_id}_{keyword}",
                faq_id=faq_entry.faq_id,
                pattern=keyword,
                confidence=0.7,
                match_type="keyword",
            )
            patterns.append(pattern)

        # Add synonyms patterns
        for keyword in keywords:
            if keyword in self.synonyms:
                for synonym in self.synonyms[keyword]:
                    pattern = QueryPattern(
                        pattern_id=f"PAT{faq_entry.faq_id}_syn_{synonym}",
                        faq_id=faq_entry.faq_id,
                        pattern=synonym,
                        confidence=0.6,
                        match_type="keyword",
                    )
                    patterns.append(pattern)

        # Store patterns
        self.query_patterns[faq_entry.faq_id] = patterns

    async def find_matching_faqs(
        self, query: str, category: Optional[FAQCategory] = None, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Find matching FAQs for a query.

        Args:
            query: User query
            category: Optional category filter
            limit: Maximum results

        Returns:
            List of matching FAQs with scores
        """
        query_lower = query.lower()
        matched_faqs = []

        for faq_id, faq in self.faq_entries.items():
            # Apply category filter
            if category and faq.category != category:
                continue

            # Calculate match score
            score = await self._calculate_match_score(query_lower, faq)

            if score > 0.3:  # Minimum threshold
                matched_faqs.append(
                    {
                        "faq": faq,
                        "score": score,
                        "match_reason": self._get_match_reason(query_lower, faq),
                    }
                )

        # Sort by score
        matched_faqs.sort(key=lambda x: x["score"], reverse=True)

        # Format results
        results = []
        for match in matched_faqs[:limit]:
            faq = match["faq"]
            results.append(
                {
                    "faq_id": faq.faq_id,
                    "question": faq.question,
                    "answer": faq.answer,
                    "category": faq.category.value,
                    "difficulty": faq.difficulty.value,
                    "match_score": match["score"],
                    "match_reason": match["match_reason"],
                    "views": faq.views,
                    "helpful_rate": (
                        faq.helpful_count / (faq.helpful_count + faq.not_helpful_count)
                        if (faq.helpful_count + faq.not_helpful_count) > 0
                        else 0
                    ),
                    "last_asked": faq.last_asked.isoformat() if faq.last_asked else None,
                }
            )

        return results

    async def _calculate_match_score(self, query: str, faq: FAQEntry) -> float:
        """Calculate match score between query and FAQ."""
        score = 0.0

        # Check query patterns
        patterns = self.query_patterns.get(faq.faq_id, [])
        for pattern in patterns:
            if pattern.match_type == "keyword":
                if pattern.pattern in query:
                    score += pattern.confidence * 0.3

        # Direct question match (highest weight)
        faq_question_lower = faq.question.lower()
        if query in faq_question_lower or faq_question_lower in query:
            score += 0.5

        # Word overlap with question
        query_words = set(re.findall(r"\b\w+\b", query))
        question_words = set(re.findall(r"\b\w+\b", faq_question_lower))

        if query_words and question_words:
            intersection = len(query_words.intersection(question_words))
            union = len(query_words.union(question_words))
            if union > 0:
                score += (intersection / union) * 0.4

        # Word overlap with answer (lower weight)
        answer_words = set(re.findall(r"\b\w+\b", faq.answer.lower()))
        if query_words and answer_words:
            intersection = len(query_words.intersection(answer_words))
            union = len(query_words.union(answer_words))
            if union > 0:
                score += (intersection / union) * 0.2

        # Tag match
        for tag in faq.tags:
            if tag.lower() in query:
                score += 0.1

        # Popularity bonus (more viewed FAQs slightly favored)
        if faq.views > 100:
            score += 0.05
        elif faq.views > 10:
            score += 0.02

        # Helpfulness bonus
        total_feedback = faq.helpful_count + faq.not_helpful_count
        if total_feedback > 0:
            helpful_rate = faq.helpful_count / total_feedback
            if helpful_rate > 0.8:
                score += 0.05

        return min(score, 1.0)

    def _get_match_reason(self, query: str, faq: FAQEntry) -> str:
        """Get reason for match."""
        query_words = set(re.findall(r"\b\w+\b", query))
        question_words = set(re.findall(r"\b\w+\b", faq.question.lower()))

        common_words = query_words.intersection(question_words)
        if len(common_words) > 3:
            return f"Matched keywords: {', '.join(list(common_words)[:3])}"

        # Check tag matches
        for tag in faq.tags:
            if tag.lower() in query:
                return f"Matched tag: {tag}"

        return "General relevance match"

    async def add_faq_feedback(
        self,
        faq_id: str,
        user_id: str,
        was_helpful: bool,
        feedback_text: Optional[str] = None,
        suggested_improvement: Optional[str] = None,
        rating: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Add feedback for an FAQ answer.

        Args:
            faq_id: FAQ identifier
            user_id: User identifier
            was_helpful: Whether answer was helpful
            feedback_text: Optional feedback text
            suggested_improvement: Optional improvement suggestion
            rating: Optional rating (1-5)

        Returns:
            Feedback submission result
        """
        if faq_id not in self.faq_entries:
            return {"success": False, "error": "FAQ not found"}

        # Create feedback
        feedback = UserFeedback(
            feedback_id=f"FB{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
            faq_id=faq_id,
            user_id=user_id,
            was_helpful=was_helpful,
            feedback_text=feedback_text,
            suggested_improvement=suggested_improvement,
            rating=rating,
        )

        self.user_feedback.append(feedback)

        # Update FAQ stats
        faq = self.faq_entries[faq_id]
        if was_helpful:
            faq.helpful_count += 1
        else:
            faq.not_helpful_count += 1

        faq.updated_at = datetime.now(timezone.utc)

        logger.info(f"Added feedback for FAQ {faq_id}: helpful={was_helpful}")

        return {
            "success": True,
            "feedback_id": feedback.feedback_id,
            "faq_id": faq_id,
            "helpful": was_helpful,
            "new_helpful_count": faq.helpful_count,
            "new_not_helpful_count": faq.not_helpful_count,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    async def create_faq_entry(
        self,
        question: str,
        answer: str,
        category: FAQCategory,
        difficulty: FAQDifficulty = FAQDifficulty.BASIC,
        tags: Optional[List[str]] = None,
        source: str = "manual",
        related_faqs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new FAQ entry.

        Args:
            question: FAQ question
            answer: FAQ answer
            category: FAQ category
            difficulty: Difficulty level
            tags: FAQ tags
            source: Source of FAQ
            related_faqs: Related FAQ IDs

        Returns:
            FAQ creation result
        """
        # Generate FAQ ID
        faq_id = f"FAQ{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.faq_entries) + 1:04d}"

        # Create FAQ entry
        faq_entry = FAQEntry(
            faq_id=faq_id,
            question=question,
            answer=answer,
            category=category,
            difficulty=difficulty,
            tags=tags or [],
            source=source,
            related_faqs=related_faqs or [],
        )

        self.faq_entries[faq_id] = faq_entry

        # Create query patterns
        self._create_query_patterns(faq_entry)

        logger.info(f"Created FAQ: {faq_id} - {question[:50]}...")

        return {
            "success": True,
            "faq_id": faq_id,
            "question": question,
            "category": category.value,
            "difficulty": difficulty.value,
            "tags": tags or [],
            "patterns_created": len(self.query_patterns[faq_id]),
            "created_at": faq_entry.created_at.isoformat(),
        }

    async def update_faq_entry(
        self,
        faq_id: str,
        question: Optional[str] = None,
        answer: Optional[str] = None,
        category: Optional[FAQCategory] = None,
        difficulty: Optional[FAQDifficulty] = None,
        tags: Optional[List[str]] = None,
        related_faqs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Update an existing FAQ entry.

        Args:
            faq_id: FAQ identifier
            question: Updated question
            answer: Updated answer
            category: Updated category
            difficulty: Updated difficulty
            tags: Updated tags
            related_faqs: Updated related FAQs

        Returns:
            Update result
        """
        if faq_id not in self.faq_entries:
            return {"success": False, "error": "FAQ not found"}

        faq = self.faq_entries[faq_id]

        # Update fields
        if question is not None:
            faq.question = question

        if answer is not None:
            faq.answer = answer

        if category is not None:
            faq.category = category

        if difficulty is not None:
            faq.difficulty = difficulty

        if tags is not None:
            faq.tags = tags

        if related_faqs is not None:
            faq.related_faqs = related_faqs

        faq.updated_at = datetime.utcnow()
        faq.version = f"{float(faq.version) + 0.1:.1f}"

        # Update query patterns
        if question is not None:
            # Clear old patterns and create new ones
            if faq_id in self.query_patterns:
                del self.query_patterns[faq_id]
            self._create_query_patterns(faq)

        logger.info(f"Updated FAQ: {faq_id}")

        return {
            "success": True,
            "faq_id": faq_id,
            "version": faq.version,
            "updated_at": faq.updated_at.isoformat(),
            "patterns_updated": question is not None,
        }

    async def get_faq_insights(self) -> Dict[str, Any]:
        """
        Get insights about FAQ performance.

        Returns:
            FAQ insights and statistics
        """
        total_faqs = len(self.faq_entries)

        # Count by category
        category_counts = defaultdict(int)
        for faq in self.faq_entries.values():
            category_counts[faq.category.value] += 1

        # Count by difficulty
        difficulty_counts = defaultdict(int)
        for faq in self.faq_entries.values():
            difficulty_counts[faq.difficulty.value] += 1

        # Most viewed FAQs
        most_viewed = sorted(self.faq_entries.values(), key=lambda x: x.views, reverse=True)[:5]

        # Most helpful FAQs
        faqs_with_feedback = [
            faq
            for faq in self.faq_entries.values()
            if (faq.helpful_count + faq.not_helpful_count) > 0
        ]

        most_helpful = sorted(
            faqs_with_feedback,
            key=lambda x: x.helpful_count / (x.helpful_count + x.not_helpful_count),
            reverse=True,
        )[:5]

        # Recent feedback
        recent_feedback = sorted(self.user_feedback, key=lambda x: x.created_at, reverse=True)[:10]

        # Query pattern statistics
        total_patterns = sum(len(patterns) for patterns in self.query_patterns.values())

        # Calculate average helpful rate
        total_helpful = sum(faq.helpful_count for faq in self.faq_entries.values())
        total_not_helpful = sum(faq.not_helpful_count for faq in self.faq_entries.values())
        total_feedback = total_helpful + total_not_helpful

        helpful_rate = total_helpful / total_feedback if total_feedback > 0 else 0

        return {
            "total_faqs": total_faqs,
            "category_distribution": dict(category_counts),
            "difficulty_distribution": dict(difficulty_counts),
            "most_viewed_faqs": [
                {
                    "faq_id": faq.faq_id,
                    "question": (
                        faq.question[:50] + "..." if len(faq.question) > 50 else faq.question
                    ),
                    "views": faq.views,
                    "category": faq.category.value,
                }
                for faq in most_viewed
            ],
            "most_helpful_faqs": [
                {
                    "faq_id": faq.faq_id,
                    "question": (
                        faq.question[:50] + "..." if len(faq.question) > 50 else faq.question
                    ),
                    "helpful_rate": round(
                        faq.helpful_count / (faq.helpful_count + faq.not_helpful_count), 2
                    ),
                    "total_feedback": faq.helpful_count + faq.not_helpful_count,
                }
                for faq in most_helpful
            ],
            "total_patterns": total_patterns,
            "total_feedback": total_feedback,
            "overall_helpful_rate": round(helpful_rate, 2),
            "recent_feedback_count": len(recent_feedback),
            "query_patterns_per_faq": (
                round(total_patterns / total_faqs, 1) if total_faqs > 0 else 0
            ),
        }

    async def _perform_retrieval(
        self, query: str, context: Optional[AgentContext]
    ) -> List[RetrievalResult]:
        """
        Perform FAQ retrieval for RAG.

        Args:
            query: Search query
            context: Agent context

        Returns:
            List of retrieval results
        """
        # Find matching FAQs
        matching_faqs = await self.find_matching_faqs(query, limit=self.rag_config.retrieval_top_k)

        # Convert to RetrievalResult format
        results = []
        for faq_result in matching_faqs:
            faq = faq_result["faq"]

            # Update view count
            faq.views += 1
            faq.last_asked = datetime.now(timezone.utc)

            result = RetrievalResult(
                document_id=faq.faq_id,
                content=faq.answer,
                relevance_score=faq_result["match_score"],
                metadata={
                    "question": faq.question,
                    "category": faq.category.value,
                    "difficulty": faq.difficulty.value,
                    "views": faq.views,
                    "helpful_count": faq.helpful_count,
                    "tags": faq.tags,
                    "version": faq.version,
                },
                source=f"FAQ: {faq.question}",
                chunk_index=0,
            )
            results.append(result)

        return results

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process FAQ-related requests.

        Args:
            message: AgentMessage with FAQ request

        Returns:
            AgentResponse with FAQ results
        """
        start_time = datetime.now(timezone.utc)

        try:
            content = message.content
            if not isinstance(content, dict):
                return AgentResponse(
                    success=False,
                    error="Message content must be a dictionary",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                )

            action = content.get("action", "")

            if action == "search_faqs":
                query = content.get("query")

                if not query:
                    return AgentResponse(
                        success=False,
                        error="query is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse category if provided
                category = None
                if "category" in content:
                    try:
                        category = FAQCategory(content["category"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid category: {content['category']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                limit = content.get("limit", 5)

                # Log query
                self.query_log.append(
                    {
                        "query": query,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "category": category.value if category else None,
                    }
                )

                # Keep only last 1000 queries
                if len(self.query_log) > 1000:
                    self.query_log = self.query_log[-1000:]

                # Find matching FAQs
                results = await self.find_matching_faqs(query, category, limit)

                result = {
                    "success": True,
                    "results": results,
                    "count": len(results),
                    "query": query,
                }

            elif action == "add_feedback":
                faq_id = content.get("faq_id")
                user_id = content.get("user_id")
                was_helpful = content.get("was_helpful")

                if not all([faq_id, user_id, was_helpful is not None]):
                    return AgentResponse(
                        success=False,
                        error="faq_id, user_id, and was_helpful are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse rating if provided
                rating = content.get("rating")
                if rating is not None:
                    try:
                        rating = int(rating)
                        if not (1 <= rating <= 5):
                            return AgentResponse(
                                success=False,
                                error="rating must be between 1 and 5",
                                agent_id=self.agent_id,
                                execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                            )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid rating format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.add_faq_feedback(
                    faq_id=faq_id,
                    user_id=user_id,
                    was_helpful=was_helpful,
                    feedback_text=content.get("feedback_text"),
                    suggested_improvement=content.get("suggested_improvement"),
                    rating=rating,
                )

            elif action == "create_faq":
                required_fields = ["question", "answer", "category"]
                missing_fields = [f for f in required_fields if f not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse category
                try:
                    category = FAQCategory(content["category"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid category: {content['category']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse difficulty
                difficulty = FAQDifficulty.BASIC
                if "difficulty" in content:
                    try:
                        difficulty = FAQDifficulty(content["difficulty"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid difficulty: {content['difficulty']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.create_faq_entry(
                    question=content["question"],
                    answer=content["answer"],
                    category=category,
                    difficulty=difficulty,
                    tags=content.get("tags"),
                    source=content.get("source", "manual"),
                    related_faqs=content.get("related_faqs"),
                )

            elif action == "update_faq":
                faq_id = content.get("faq_id")

                if not faq_id:
                    return AgentResponse(
                        success=False,
                        error="faq_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse category if provided
                category = None
                if "category" in content:
                    try:
                        category = FAQCategory(content["category"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid category: {content['category']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                # Parse difficulty if provided
                difficulty = None
                if "difficulty" in content:
                    try:
                        difficulty = FAQDifficulty(content["difficulty"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid difficulty: {content['difficulty']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.update_faq_entry(
                    faq_id=faq_id,
                    question=content.get("question"),
                    answer=content.get("answer"),
                    category=category,
                    difficulty=difficulty,
                    tags=content.get("tags"),
                    related_faqs=content.get("related_faqs"),
                )

            elif action == "get_insights":
                result = await self.get_faq_insights()

            elif action == "get_faq":
                faq_id = content.get("faq_id")

                if not faq_id:
                    return AgentResponse(
                        success=False,
                        error="faq_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                if faq_id not in self.faq_entries:
                    result = {"success": False, "error": "FAQ not found"}
                else:
                    faq = self.faq_entries[faq_id]

                    # Get related FAQs
                    related_faqs = []
                    for related_id in faq.related_faqs:
                        if related_id in self.faq_entries:
                            related_faq = self.faq_entries[related_id]
                            related_faqs.append(
                                {
                                    "faq_id": related_faq.faq_id,
                                    "question": related_faq.question,
                                    "category": related_faq.category.value,
                                }
                            )

                    result = {
                        "success": True,
                        "faq_id": faq_id,
                        "question": faq.question,
                        "answer": faq.answer,
                        "category": faq.category.value,
                        "difficulty": faq.difficulty.value,
                        "tags": faq.tags,
                        "views": faq.views,
                        "helpful_count": faq.helpful_count,
                        "not_helpful_count": faq.not_helpful_count,
                        "helpful_rate": (
                            faq.helpful_count / (faq.helpful_count + faq.not_helpful_count)
                            if (faq.helpful_count + faq.not_helpful_count) > 0
                            else 0
                        ),
                        "last_asked": faq.last_asked.isoformat() if faq.last_asked else None,
                        "created_at": faq.created_at.isoformat(),
                        "updated_at": faq.updated_at.isoformat(),
                        "version": faq.version,
                        "source": faq.source,
                        "related_faqs": related_faqs,
                        "query_patterns": len(self.query_patterns.get(faq_id, [])),
                    }

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: search_faqs, add_feedback, create_faq, update_faq, get_insights, get_faq",
                    agent_id=self.agent_id,
                    execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                )

            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            if result.get("success", False):
                return AgentResponse(
                    success=True,
                    data=result,
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=[],
                )
            else:
                return AgentResponse(
                    success=False,
                    error=result.get("error", "Unknown error"),
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=["retry", "contact_knowledge_admin"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_faq_stats(self) -> Dict[str, Any]:
        """Get FAQ agent statistics."""
        total_faqs = len(self.faq_entries)

        # Calculate total views
        total_views = sum(faq.views for faq in self.faq_entries.values())

        # Calculate total feedback
        total_helpful = sum(faq.helpful_count for faq in self.faq_entries.values())
        total_not_helpful = sum(faq.not_helpful_count for faq in self.faq_entries.values())
        total_feedback = total_helpful + total_not_helpful

        # Query pattern statistics
        total_patterns = sum(len(patterns) for patterns in self.query_patterns.values())

        # Category distribution
        category_counts = defaultdict(int)
        for faq in self.faq_entries.values():
            category_counts[faq.category.value] += 1

        # Recent queries
        recent_queries = len(self.query_log)

        # Average FAQ age
        now = datetime.now(timezone.utc)
        total_age_days = sum((now - faq.created_at).days for faq in self.faq_entries.values())
        avg_faq_age = total_age_days / total_faqs if total_faqs > 0 else 0

        return {
            "total_faqs": total_faqs,
            "total_views": total_views,
            "total_feedback": total_feedback,
            "helpful_feedback": total_helpful,
            "not_helpful_feedback": total_not_helpful,
            "helpful_rate": round(total_helpful / total_feedback, 2) if total_feedback > 0 else 0,
            "total_patterns": total_patterns,
            "average_patterns_per_faq": (
                round(total_patterns / total_faqs, 1) if total_faqs > 0 else 0
            ),
            "category_distribution": dict(category_counts),
            "recent_queries": recent_queries,
            "average_faq_age_days": round(avg_faq_age, 1),
            "synonyms_defined": len(self.synonyms),
        }
