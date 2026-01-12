# Query handler agent
"""
Query Handler Agent - General purpose agent for handling customer queries.
Acts as the primary interface for customer interactions.
"""
from typing import Dict, List, Any, Optional, Tuple
import re
from datetime import datetime, timedelta, timezone
from collections import defaultdict

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent, RetrievalResult, RAGConfig
import logging

logger = logging.getLogger(__name__)


class CustomerQuery(BaseModel):
    """Customer query model."""

    query_id: str
    query_text: str
    customer_id: Optional[str] = None
    session_id: str
    timestamp: datetime = datetime.now(timezone.utc)
    channel: str = "web"  # web, mobile, phone, chat
    language: str = "en"
    sentiment: Optional[str] = None
    urgency: str = "normal"  # low, normal, high, critical


class ConversationHistory(BaseModel):
    """Conversation history for a session."""

    session_id: str
    customer_id: Optional[str]
    messages: List[Dict[str, Any]] = []
    start_time: datetime = datetime.now(timezone.utc)
    last_updated: datetime = datetime.now(timezone.utc)
    context: Dict[str, Any] = {}


class QueryHandlerAgent(RAGAgent):
    """
    Primary customer query handler agent.

    Responsibilities:
    - First point of contact for customer queries
    - Natural language understanding
    - Intent classification
    - Context management across conversation turns
    - Basic query resolution using RAG
    - Escalation to specialized agents
    """

    def __init__(
        self,
        agent_id: str = "query_handler_001",
        name: str = "Customer Query Handler",
        description: str = "Primary agent for handling customer banking queries with RAG support",
        **kwargs,
    ):
        """
        Initialize Query Handler Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for banking knowledge
        rag_config = RAGConfig(
            retrieval_top_k=3,
            similarity_threshold=0.75,
            max_context_length=3000,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.QUERY_HANDLER,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.TEXT_GENERATION,
                AgentCapability.DATA_RETRIEVAL,
                AgentCapability.DECISION_MAKING,
            ],
            rag_config=rag_config,
            knowledge_base_name="banking_faq_policies",
            **kwargs,
        )

        # Conversation management
        self.conversations: Dict[str, ConversationHistory] = {}
        self.query_patterns = self._initialize_query_patterns()

        # Intent classification patterns
        self.intent_patterns = {
            "account_balance": r"(?i)(balance|how much.*account|available.*fund)",
            "account_statement": r"(?i)(statement|transaction.*history|past.*transaction)",
            "fund_transfer": r"(?i)(transfer|send.*money|wire.*payment|ach)",
            "bill_payment": r"(?i)(pay.*bill|bill.*payment|utility.*payment)",
            "card_issue": r"(?i)(lost.*card|stolen.*card|new.*card|card.*not.*working)",
            "loan_inquiry": r"(?i)(loan|mortgage|interest.*rate|borrow.*money)",
            "investment": r"(?i)(invest|investment|portfolio|stock|mutual.*fund)",
            "fraud_report": r"(?i)(fraud|unauthorized|suspicious.*charge|identity.*theft)",
            "service_complaint": r"(?i)(complaint|dissatisfied|unhappy|poor.*service)",
            "general_inquiry": r"(?i)(what is|how to|can i|tell me about|explain)",
        }

        # Escalation thresholds
        self.escalation_config = {
            "fraud_report": "fraud_detection_agent",
            "service_complaint": "support_agent",
            "loan_inquiry": "loan_agent",
            "investment": "investment_agent",
            "complex_account": "account_agent",
        }

        # Response templates
        self.response_templates = self._initialize_response_templates()

    def _initialize_query_patterns(self) -> Dict[str, re.Pattern]:
        """Initialize regex patterns for query understanding."""
        patterns = {
            "account_number": re.compile(r"\b\d{10,12}\b"),
            "amount": re.compile(
                r"\$\d+(?:\.\d{2})?\b|\b\d+(?:\.\d{2})?\s*(dollars|USD)\b", re.IGNORECASE
            ),
            "date": re.compile(
                r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{1,2},? \d{4}\b",
                re.IGNORECASE,
            ),
            "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
            "phone": re.compile(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b"),
            "ssn": re.compile(r"\b\d{3}[-.]?\d{2}[-.]?\d{4}\b"),
            "routing_number": re.compile(r"\b\d{9}\b"),
        }
        return patterns

    def _initialize_response_templates(self) -> Dict[str, str]:
        """Initialize response templates for common queries."""
        return {
            "greeting": """Hello! I'm VectraBank Assistant. I can help you with:
- Account balances and statements
- Fund transfers and bill payments
- Card services and issues
- Loan and investment inquiries
- Fraud reporting
- General banking questions

How can I assist you today?""",
            "account_balance": """I can help you check your account balance. For security reasons, I'll need to verify your identity first.

Could you please provide:
1. Your account number or the last 4 digits of your account
2. Your date of birth
3. The last transaction amount on your account

Or you can check your balance directly through:
- Online banking
- Mobile app
- ATM""",
            "statement_request": """I can help you with account statements. You can:
1. Download your statement from online banking
2. Request a mailed statement
3. View recent transactions in the mobile app

For which account would you like the statement, and what time period (e.g., last month, Q1 2024)?""",
            "fund_transfer": """I can assist with fund transfers. You can transfer money by:
1. Using online banking: Transfers > Send Money
2. Mobile app: Payments > Transfer
3. Calling our transfer hotline: 1-800-VECTRA-1

To process a transfer, I'll need:
- Recipient name and account number
- Transfer amount
- Transfer date (today or future date)
- From account details""",
            "fallback": """Thank you for your question. I'm checking our knowledge base for the most accurate information.

Based on what I found: {answer}

{source_info}

Is there anything specific about this that you'd like me to clarify?""",
            "escalation": """I understand you're asking about {topic}. This requires specialized assistance.

I'm connecting you with our {specialist} who can provide more detailed help. They'll be with you shortly.

In the meantime, here's some general information that might be helpful:
{preliminary_info}""",
        }

    async def classify_intent(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Classify the intent of a customer query.

        Args:
            query: Customer query
            context: Conversation context

        Returns:
            Intent classification with confidence
        """
        query_lower = query.lower().strip()
        intent_scores = defaultdict(float)

        # Check against intent patterns
        for intent, pattern in self.intent_patterns.items():
            if re.search(pattern, query_lower):
                # Calculate match strength
                matches = re.findall(pattern, query_lower)
                score = len(matches) / max(len(query_lower.split()), 1)
                intent_scores[intent] = min(score * 2, 1.0)  # Normalize to 0-1

        # Consider conversation context
        if context:
            if "previous_intent" in context:
                # Give bonus to previous intent (conversation continuity)
                intent_scores[context["previous_intent"]] += 0.2

        # If no strong matches, default to general_inquiry
        if not intent_scores or max(intent_scores.values()) < 0.3:
            intent_scores["general_inquiry"] = 0.5

        # Get top intent
        sorted_intents = sorted(intent_scores.items(), key=lambda x: x[1], reverse=True)
        top_intent, top_confidence = (
            sorted_intents[0] if sorted_intents else ("general_inquiry", 0.5)
        )

        # Extract entities
        entities = self._extract_entities(query)

        # Determine urgency
        urgency_keywords = ["urgent", "asap", "immediately", "emergency", "critical"]
        urgency = "critical" if any(kw in query_lower for kw in urgency_keywords) else "normal"

        return {
            "primary_intent": top_intent,
            "confidence": round(top_confidence, 2),
            "all_intents": dict(sorted_intents[:3]),  # Top 3 intents
            "entities": entities,
            "urgency": urgency,
            "requires_escalation": top_intent in self.escalation_config and top_confidence > 0.7,
        }

    def _extract_entities(self, query: str) -> Dict[str, List[str]]:
        """
        Extract entities from query using regex patterns.

        Args:
            query: Customer query

        Returns:
            Dictionary of extracted entities
        """
        entities = {}

        for entity_type, pattern in self.query_patterns.items():
            matches = pattern.findall(query)
            if matches:
                entities[entity_type] = matches

        # Extract currency amounts
        currency_pattern = r"\$\s*(\d+(?:\.\d{2})?)"
        currency_matches = re.findall(currency_pattern, query)
        if currency_matches:
            entities["currency_amounts"] = currency_matches

        # Extract account types
        account_types = ["checking", "savings", "credit", "loan", "mortgage", "investment"]
        found_types = [at for at in account_types if at in query.lower()]
        if found_types:
            entities["account_types"] = found_types

        return entities

    async def get_or_create_conversation(
        self, session_id: str, customer_id: Optional[str] = None
    ) -> ConversationHistory:
        """
        Get existing conversation or create new one.

        Args:
            session_id: Session identifier
            customer_id: Optional customer identifier

        Returns:
            ConversationHistory object
        """
        if session_id not in self.conversations:
            self.conversations[session_id] = ConversationHistory(
                session_id=session_id, customer_id=customer_id
            )
            logger.info(f"Created new conversation: {session_id}")

        return self.conversations[session_id]

    async def add_to_conversation(
        self, session_id: str, role: str, content: str, metadata: Optional[Dict] = None
    ):
        """
        Add message to conversation history.

        Args:
            session_id: Session identifier
            role: Message role (user, assistant, system)
            content: Message content
            metadata: Additional metadata
        """
        conversation = await self.get_or_create_conversation(session_id)

        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "metadata": metadata or {},
        }

        conversation.messages.append(message)
        conversation.last_updated = datetime.now(timezone.utc)

        # Keep only last 20 messages to manage memory
        if len(conversation.messages) > 20:
            conversation.messages = conversation.messages[-20:]

    async def build_conversation_context(self, session_id: str) -> Dict[str, Any]:
        """
        Build context from conversation history.

        Args:
            session_id: Session identifier

        Returns:
            Context dictionary
        """
        if session_id not in self.conversations:
            return {}

        conversation = self.conversations[session_id]

        # Extract key information from conversation
        context = {
            "message_count": len(conversation.messages),
            "session_start": conversation.start_time.isoformat(),
            "last_interaction": conversation.last_updated.isoformat(),
            "mentioned_topics": [],
            "customer_preferences": {},
        }

        # Analyze last few messages for context
        recent_messages = conversation.messages[-5:]  # Last 5 messages
        for msg in recent_messages:
            if msg["role"] == "user":
                intent_info = await self.classify_intent(msg["content"])
                context["mentioned_topics"].append(intent_info["primary_intent"])

                # Extract entities for context
                entities = self._extract_entities(msg["content"])
                for entity_type, values in entities.items():
                    if entity_type not in context:
                        context[entity_type] = []
                    context[entity_type].extend(values)

        # Remove duplicates
        context["mentioned_topics"] = list(set(context["mentioned_topics"]))

        return {**conversation.context, **context}

    async def generate_response(
        self,
        query: str,
        intent_info: Dict[str, Any],
        retrieval_results: Optional[List[RetrievalResult]] = None,
        conversation_context: Optional[Dict] = None,
    ) -> str:
        """
        Generate response based on query, intent, and retrieved information.

        Args:
            query: Original query
            intent_info: Intent classification results
            retrieval_results: Retrieved documents from RAG
            conversation_context: Conversation context

        Returns:
            Generated response
        """
        primary_intent = intent_info["primary_intent"]
        requires_escalation = intent_info.get("requires_escalation", False)

        # Check if we have a template response
        if primary_intent in self.response_templates and not requires_escalation:
            response = self.response_templates[primary_intent]

            # Personalize if we have customer info
            if conversation_context and "customer_name" in conversation_context:
                response = f"Hello {conversation_context['customer_name']},\n\n" + response

            return response

        # Check if escalation is needed
        if requires_escalation and primary_intent in self.escalation_config:
            specialist = self.escalation_config[primary_intent]
            preliminary_info = ""

            if retrieval_results:
                # Provide preliminary info from retrieved documents
                preliminary_info = "\n".join(
                    [f"- {result.content[:200]}..." for result in retrieval_results[:2]]
                )

            return self.response_templates["escalation"].format(
                topic=primary_intent.replace("_", " "),
                specialist=specialist.replace("_", " ").title(),
                preliminary_info=preliminary_info,
            )

        # Use RAG-based response
        if retrieval_results:
            # Build comprehensive answer from retrieved documents
            answer_parts = []
            for i, result in enumerate(retrieval_results, 1):
                answer_parts.append(f"{result.content}")

            answer = "\n\n".join(answer_parts[:2])  # Use top 2 results

            # Add source information
            source_info = (
                "\nSources:\n"
                + "\n".join(
                    [
                        f"{i}. {r.source} (Relevance: {r.relevance_score:.2f})"
                        for i, r in enumerate(retrieval_results, 1)
                    ]
                )
                if self.rag_config.include_sources
                else ""
            )

            return self.response_templates["fallback"].format(
                answer=answer[:1000], source_info=source_info  # Limit length
            )

        # Fallback to generic response
        return """I understand you're asking about banking services. While I don't have specific information about your query at the moment, I can help you with:

1. General banking information
2. Connecting you with the right specialist
3. Basic account inquiries

Could you please provide more details or rephrase your question? Alternatively, you can:
- Visit our help center at help.vectrabank.com
- Call customer service at 1-800-VECTRA-1
- Visit a local branch"""

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process customer query.

        Args:
            message: AgentMessage with customer query

        Returns:
            AgentResponse with answer
        """
        start_time = datetime.now(timezone.utc)

        try:
            # Extract query and context
            content = message.content
            if isinstance(content, dict):
                query = content.get("query", "")
                session_id = content.get(
                    "session_id",
                    message.context.session_id if message.context else str(hash(query)),
                )
                customer_id = content.get("customer_id")
            else:
                query = str(content)
                session_id = message.context.session_id if message.context else str(hash(query))
                customer_id = None

            if not query:
                return AgentResponse(
                    success=False,
                    error="Query is required",
                    agent_id=self.agent_id,
                    execution_time=(datetime.utcnow() - start_time).total_seconds(),
                )

            # Get or create conversation
            conversation = await self.get_or_create_conversation(session_id, customer_id)

            # Add user message to conversation
            await self.add_to_conversation(
                session_id,
                "user",
                query,
                metadata={"channel": "agent", "timestamp": datetime.now(timezone.utc).isoformat()},
            )

            # Classify intent
            intent_info = await self.classify_intent(query)

            # Get conversation context
            conversation_context = await self.build_conversation_context(session_id)

            # Check if this is a greeting
            greeting_keywords = ["hello", "hi", "hey", "greetings", "help"]
            is_greeting = any(keyword in query.lower() for keyword in greeting_keywords)

            if is_greeting and len(conversation.messages) <= 2:
                # Return greeting template
                response = self.response_templates["greeting"]

                await self.add_to_conversation(
                    session_id, "assistant", response, metadata={"intent": "greeting"}
                )

                execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

                return AgentResponse(
                    success=True,
                    data={
                        "response": response,
                        "intent": "greeting",
                        "session_id": session_id,
                        "requires_escalation": False,
                        "confidence": 1.0,
                    },
                    agent_id=self.agent_id,
                    execution_time=execution_time,
                    next_actions=[],
                )

            # Retrieve relevant documents using RAG
            retrieval_results = await self.retrieve_documents(query, message.context)

            # Generate response
            response = await self.generate_response(
                query, intent_info, retrieval_results, conversation_context
            )

            # Add assistant response to conversation
            await self.add_to_conversation(
                session_id,
                "assistant",
                response,
                metadata={
                    "intent": intent_info["primary_intent"],
                    "confidence": intent_info["confidence"],
                    "requires_escalation": intent_info.get("requires_escalation", False),
                    "retrieval_count": len(retrieval_results),
                },
            )

            # Update conversation context
            conversation.context.update(
                {
                    "last_intent": intent_info["primary_intent"],
                    "last_confidence": intent_info["confidence"],
                    "last_response_time": datetime.now(timezone.utc).isoformat(),
                }
            )

            execution_time = (datetime.now(timezone.utc) - start_time).total_seconds()

            # Build response data
            response_data = {
                "response": response,
                "intent": intent_info["primary_intent"],
                "confidence": intent_info["confidence"],
                "session_id": session_id,
                "requires_escalation": intent_info.get("requires_escalation", False),
                "retrieved_documents": len(retrieval_results),
                "conversation_length": len(conversation.messages),
            }

            # Determine next actions
            next_actions = []
            if intent_info.get("requires_escalation"):
                target_agent = self.escalation_config.get(intent_info["primary_intent"])
                if target_agent:
                    next_actions.append(f"escalate_to_{target_agent}")
            else:
                next_actions.append("continue_conversation")

            return AgentResponse(
                success=True,
                data=response_data,
                agent_id=self.agent_id,
                execution_time=execution_time,
                next_actions=next_actions,
            )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_conversation_stats(self) -> Dict[str, Any]:
        """Get statistics about active conversations."""
        active_conversations = len(self.conversations)

        # Count conversations by recency
        now = datetime.now(timezone.utc)
        recent_threshold = now - timedelta(hours=1)

        recent_conversations = sum(
            1 for conv in self.conversations.values() if conv.last_updated > recent_threshold
        )

        # Calculate average conversation length
        avg_messages = 0
        if active_conversations > 0:
            total_messages = sum(len(conv.messages) for conv in self.conversations.values())
            avg_messages = total_messages / active_conversations

        return {
            "active_conversations": active_conversations,
            "recent_conversations": recent_conversations,
            "average_messages_per_conversation": round(avg_messages, 1),
            "oldest_conversation": min(
                (conv.start_time for conv in self.conversations.values()), default=None
            ),
            "intent_distribution": self._get_intent_distribution(),
        }

    def _get_intent_distribution(self) -> Dict[str, int]:
        """Get distribution of intents in recent conversations."""
        intent_counts = defaultdict(int)

        for conversation in self.conversations.values():
            for message in conversation.messages:
                if message["role"] == "assistant" and "metadata" in message:
                    metadata = message["metadata"]
                    if "intent" in metadata:
                        intent_counts[metadata["intent"]] += 1

        return dict(intent_counts)

    def cleanup_old_conversations(self, max_age_hours: int = 24):
        """
        Clean up old conversations.

        Args:
            max_age_hours: Maximum age in hours to keep conversations
        """
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        removed_count = 0

        session_ids = list(self.conversations.keys())
        for session_id in session_ids:
            conversation = self.conversations[session_id]
            if conversation.last_updated < cutoff:
                del self.conversations[session_id]
                removed_count += 1

        if removed_count > 0:
            logger.info(f"Cleaned up {removed_count} old conversations")
