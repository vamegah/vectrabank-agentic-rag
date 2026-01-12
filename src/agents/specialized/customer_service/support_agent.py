# Support agent
"""
Support Agent - Handles customer support, complaints, and service issues.
"""
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
from enum import Enum

from pydantic import BaseModel

from agents.base.base_agent import (
    BaseAgent,
    AgentMessage,
    AgentResponse,
    AgentType,
    AgentCapability,
    AgentContext,
)
from agents.base.rag_agent import RAGAgent, RAGConfig
import logging

logger = logging.getLogger(__name__)


class SupportTicketStatus(Enum):
    """Support ticket status."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"
    ESCALATED = "escalated"


class SupportTicketPriority(Enum):
    """Support ticket priority."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class SupportTicket(BaseModel):
    """Support ticket model."""

    ticket_id: str
    customer_id: str
    subject: str
    description: str
    category: str
    priority: SupportTicketPriority = SupportTicketPriority.MEDIUM
    status: SupportTicketStatus = SupportTicketStatus.OPEN
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)
    assigned_to: Optional[str] = None
    resolution: Optional[str] = None
    resolution_date: Optional[datetime] = None
    customer_satisfaction: Optional[int] = None  # 1-5 scale
    related_accounts: List[str] = []
    attachments: List[str] = []  # URLs or references to attachments


class SupportKnowledge(BaseModel):
    """Support knowledge base article."""

    article_id: str
    title: str
    content: str
    category: str
    tags: List[str] = []
    views: int = 0
    helpful_count: int = 0
    not_helpful_count: int = 0
    created_at: datetime = datetime.now(timezone.utc)
    updated_at: datetime = datetime.now(timezone.utc)
    author: str = "support_system"
    status: str = "published"


class SupportAgent(RAGAgent):
    """
    Support agent for handling customer support issues and complaints.

    Responsibilities:
    - Ticket creation and management
    - Complaint resolution
    - Knowledge base lookup
    - Escalation to human agents
    - Customer satisfaction tracking
    - Service recovery
    """

    def __init__(
        self,
        agent_id: str = "support_agent_001",
        name: str = "Customer Support Specialist",
        description: str = "Handles customer complaints, support issues, and service recovery",
        **kwargs,
    ):
        """
        Initialize Support Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for support knowledge base
        rag_config = RAGConfig(
            retrieval_top_k=5,
            similarity_threshold=0.65,
            max_context_length=3500,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.SUPPORT,
            name=name,
            description=description,
            capabilities=[
                AgentCapability.TEXT_GENERATION,
                AgentCapability.DECISION_MAKING,
                AgentCapability.VALIDATION,
            ],
            rag_config=rag_config,
            knowledge_base_name="support_knowledge_base",
            **kwargs,
        )

        # Support ticket management
        self.support_tickets: Dict[str, SupportTicket] = {}
        self.knowledge_base: Dict[str, SupportKnowledge] = {}

        # Escalation matrix
        self.escalation_matrix = {
            "billing_dispute": ["billing_department", "compliance_officer"],
            "fraud_report": ["fraud_department", "security_team"],
            "legal_issue": ["legal_department", "compliance_officer"],
            "executive_complaint": ["executive_office", "customer_relations"],
            "technical_outage": ["it_department", "operations_team"],
        }

        # Resolution time targets (in hours)
        self.resolution_targets = {
            SupportTicketPriority.LOW: 72,
            SupportTicketPriority.MEDIUM: 48,
            SupportTicketPriority.HIGH: 24,
            SupportTicketPriority.CRITICAL: 4,
        }

        # Initialize with sample knowledge articles
        self._initialize_knowledge_base()
        self._initialize_sample_tickets()

    def _initialize_knowledge_base(self):
        """Initialize support knowledge base with common articles."""
        articles = [
            SupportKnowledge(
                article_id="KB001",
                title="How to Report a Lost or Stolen Card",
                content="""If your VectraBank card is lost or stolen:

Immediate Actions:
1. Freeze your card immediately through the mobile app or online banking
2. Report the loss by calling 1-800-VECTRA-1 (24/7)
3. Monitor your account for unauthorized transactions

Card Replacement:
- New card will arrive in 5-7 business days
- Emergency card available at any branch
- No fee for first replacement due to theft

Security Tips:
- Set up transaction alerts
- Use virtual cards for online purchases
- Enable two-factor authentication""",
                category="Card Services",
                tags=["lost_card", "stolen_card", "card_replacement", "security"],
            ),
            SupportKnowledge(
                article_id="KB002",
                title="Disputing a Transaction",
                content="""How to dispute an unauthorized or incorrect transaction:

Steps to Dispute:
1. Identify the transaction in your account statement
2. Gather supporting documents (receipts, emails)
3. File dispute within 60 days of statement date
4. Temporary credit issued within 10 business days

Dispute Reasons Accepted:
- Unauthorized charges
- Merchant errors
- Goods/services not received
- Quality issues with purchase

Timeline:
- Investigation: 45-90 days
- Provisional credit: 10 days
- Final resolution: 90 days maximum""",
                category="Disputes",
                tags=["dispute", "unauthorized", "chargeback", "fraud"],
            ),
            SupportKnowledge(
                article_id="KB003",
                title="How to Update Personal Information",
                content="""Updating your personal information with VectraBank:

Information You Can Update:
- Address change
- Phone number
- Email address
- Name (due to marriage/divorce)
- Employment information

Methods to Update:
1. Online banking: Profile > Personal Information
2. Mobile app: Settings > Account Details
3. Branch visit with valid ID
4. Secure message through banking portal

Required Documents:
- Government-issued photo ID
- Proof of address (utility bill, lease)
- Legal documents for name changes""",
                category="Account Management",
                tags=["address_change", "profile_update", "personal_info"],
            ),
        ]

        for article in articles:
            self.knowledge_base[article.article_id] = article

    def _initialize_sample_tickets(self):
        """Initialize with sample support tickets."""
        sample_tickets = [
            SupportTicket(
                ticket_id="TKT001",
                customer_id="cust_001",
                subject="Unauthorized charge on my account",
                description="I see a charge for $299.99 from 'TechStore Online' that I didn't make. Please investigate and refund.",
                category="fraud_report",
                priority=SupportTicketPriority.HIGH,
                status=SupportTicketStatus.IN_PROGRESS,
                assigned_to="support_agent_001",
                related_accounts=["acc_001"],
            ),
            SupportTicket(
                ticket_id="TKT002",
                customer_id="cust_002",
                subject="Can't access online banking",
                description="Getting error 'Invalid credentials' when trying to log in. Reset password didn't work.",
                category="technical_issue",
                priority=SupportTicketPriority.MEDIUM,
                status=SupportTicketStatus.OPEN,
                related_accounts=["acc_003", "acc_004"],
            ),
        ]

        for ticket in sample_tickets:
            self.support_tickets[ticket.ticket_id] = ticket

    async def create_support_ticket(
        self,
        customer_id: str,
        subject: str,
        description: str,
        category: str,
        priority: SupportTicketPriority = SupportTicketPriority.MEDIUM,
        related_accounts: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """
        Create a new support ticket.

        Args:
            customer_id: Customer identifier
            subject: Ticket subject
            description: Ticket description
            category: Ticket category
            priority: Ticket priority
            related_accounts: Related account IDs

        Returns:
            Ticket creation result
        """
        # Generate ticket ID
        ticket_id = f"TKT{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.support_tickets) + 1:04d}"

        # Auto-categorize if not provided
        if not category:
            category = self._auto_categorize_ticket(subject, description)

        # Auto-assign priority if not specified
        if not priority:
            priority = self._auto_assign_priority(subject, description, category)

        ticket = SupportTicket(
            ticket_id=ticket_id,
            customer_id=customer_id,
            subject=subject,
            description=description,
            category=category,
            priority=priority,
            status=SupportTicketStatus.OPEN,
            related_accounts=related_accounts or [],
        )

        self.support_tickets[ticket_id] = ticket

        logger.info(f"Created support ticket {ticket_id} for customer {customer_id}")

        # Check if escalation is needed
        escalation_path = self._check_escalation_need(ticket)

        return {
            "success": True,
            "ticket_id": ticket_id,
            "status": ticket.status.value,
            "priority": ticket.priority.value,
            "category": ticket.category,
            "created_at": ticket.created_at.isoformat(),
            "estimated_resolution_time": self.resolution_targets[ticket.priority],
            "escalation_needed": len(escalation_path) > 0,
            "escalation_path": escalation_path,
        }

    def _auto_categorize_ticket(self, subject: str, description: str) -> str:
        """Auto-categorize ticket based on content."""
        content = f"{subject} {description}".lower()

        categories = {
            "fraud_report": ["fraud", "unauthorized", "stolen", "hacked", "scam"],
            "billing_dispute": ["charge", "bill", "invoice", "overcharge", "duplicate"],
            "technical_issue": ["login", "password", "app", "website", "error", "crash"],
            "account_issue": ["account", "balance", "statement", "transaction", "transfer"],
            "card_issue": ["card", "debit", "credit", "pin", "atm", "declined"],
            "loan_issue": ["loan", "mortgage", "interest", "payment", "foreclosure"],
            "service_complaint": ["complaint", "dissatisfied", "poor", "terrible", "angry"],
        }

        for category, keywords in categories.items():
            if any(keyword in content for keyword in keywords):
                return category

        return "general_inquiry"

    def _auto_assign_priority(
        self, subject: str, description: str, category: str
    ) -> SupportTicketPriority:
        """Auto-assign priority based on content and category."""
        content = f"{subject} {description}".lower()

        # Critical keywords
        critical_keywords = ["emergency", "urgent", "stolen", "hacked", "legal", "sue", "police"]
        if any(keyword in content for keyword in critical_keywords):
            return SupportTicketPriority.CRITICAL

        # High priority based on category
        high_priority_categories = ["fraud_report", "legal_issue", "security_breach"]
        if category in high_priority_categories:
            return SupportTicketPriority.HIGH

        # Medium priority
        medium_keywords = ["not working", "can't access", "error", "problem", "issue"]
        if any(keyword in content for keyword in medium_keywords):
            return SupportTicketPriority.MEDIUM

        return SupportTicketPriority.LOW

    def _check_escalation_need(self, ticket: SupportTicket) -> List[str]:
        """Check if ticket needs escalation."""
        if ticket.category in self.escalation_matrix:
            return self.escalation_matrix[ticket.category]
        return []

    async def search_knowledge_base(
        self, query: str, category: Optional[str] = None, limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base for solutions.

        Args:
            query: Search query
            category: Optional category filter
            limit: Maximum results to return

        Returns:
            List of knowledge base articles
        """
        results = []

        for article_id, article in self.knowledge_base.items():
            # Skip if category filter doesn't match
            if category and article.category != category:
                continue

            # Simple keyword matching (would use vector search in production)
            query_lower = query.lower()
            article_lower = f"{article.title} {article.content}".lower()

            # Calculate relevance score
            relevance = 0
            query_words = set(query_lower.split())
            article_words = set(article_lower.split())

            if query_words and article_words:
                # Jaccard similarity
                intersection = len(query_words.intersection(article_words))
                union = len(query_words.union(article_words))
                relevance = intersection / union if union > 0 else 0

            # Boost if query in title
            if any(word in article.title.lower() for word in query_words):
                relevance *= 1.5

            if relevance > 0.1:  # Minimum relevance threshold
                results.append(
                    {
                        "article_id": article_id,
                        "title": article.title,
                        "content": (
                            article.content[:500] + "..."
                            if len(article.content) > 500
                            else article.content
                        ),
                        "category": article.category,
                        "relevance": round(relevance, 2),
                        "views": article.views,
                        "helpful_count": article.helpful_count,
                    }
                )

        # Sort by relevance
        results.sort(key=lambda x: x["relevance"], reverse=True)

        return results[:limit]

    async def update_ticket_status(
        self,
        ticket_id: str,
        status: SupportTicketStatus,
        resolution: Optional[str] = None,
        assigned_to: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update support ticket status.

        Args:
            ticket_id: Ticket identifier
            status: New status
            resolution: Resolution description
            assigned_to: Agent to assign ticket to

        Returns:
            Update result
        """
        if ticket_id not in self.support_tickets:
            return {"success": False, "error": "Ticket not found"}

        ticket = self.support_tickets[ticket_id]
        ticket.status = status
        ticket.updated_at = datetime.now(timezone.utc)

        if resolution:
            ticket.resolution = resolution
            if status == SupportTicketStatus.RESOLVED:
                ticket.resolution_date = datetime.now(timezone.utc)

        if assigned_to:
            ticket.assigned_to = assigned_to

        logger.info(f"Updated ticket {ticket_id} to status {status.value}")

        return {
            "success": True,
            "ticket_id": ticket_id,
            "status": ticket.status.value,
            "updated_at": ticket.updated_at.isoformat(),
            "assigned_to": ticket.assigned_to,
            "resolution_provided": resolution is not None,
        }

    async def get_ticket_status(self, ticket_id: str) -> Dict[str, Any]:
        """
        Get ticket status and details.

        Args:
            ticket_id: Ticket identifier

        Returns:
            Ticket details
        """
        if ticket_id not in self.support_tickets:
            return {"success": False, "error": "Ticket not found"}

        ticket = self.support_tickets[ticket_id]

        # Calculate SLA status
        target_hours = self.resolution_targets[ticket.priority]
        created_at = ticket.created_at
        now = datetime.now(timezone.utc)

        hours_elapsed = (now - created_at).total_seconds() / 3600
        sla_status = "within_sla" if hours_elapsed <= target_hours else "breached"

        return {
            "success": True,
            "ticket_id": ticket_id,
            "customer_id": ticket.customer_id,
            "subject": ticket.subject,
            "status": ticket.status.value,
            "priority": ticket.priority.value,
            "category": ticket.category,
            "created_at": ticket.created_at.isoformat(),
            "updated_at": ticket.updated_at.isoformat(),
            "assigned_to": ticket.assigned_to,
            "resolution": ticket.resolution,
            "sla_status": sla_status,
            "hours_elapsed": round(hours_elapsed, 1),
            "target_hours": target_hours,
        }

    async def suggest_solutions(self, ticket_description: str, category: str) -> Dict[str, Any]:
        """
        Suggest solutions based on ticket description.

        Args:
            ticket_description: Ticket description
            category: Ticket category

        Returns:
            Suggested solutions
        """
        # Search knowledge base
        kb_results = await self.search_knowledge_base(ticket_description, category, limit=3)

        # Generate suggested actions
        suggestions = []

        if kb_results:
            for result in kb_results:
                suggestions.append(
                    {
                        "type": "knowledge_base",
                        "title": result["title"],
                        "summary": (
                            result["content"][:200] + "..."
                            if len(result["content"]) > 200
                            else result["content"]
                        ),
                        "relevance": result["relevance"],
                        "article_id": result["article_id"],
                    }
                )

        # Add category-specific suggestions
        category_suggestions = self._get_category_suggestions(category)
        suggestions.extend(category_suggestions)

        # Add escalation suggestion if needed
        escalation_path = self._check_escalation_need_by_category(category)
        if escalation_path:
            suggestions.append(
                {
                    "type": "escalation",
                    "title": "Escalate to Specialist",
                    "summary": f"This issue should be escalated to: {', '.join(escalation_path)}",
                    "priority": "high",
                }
            )

        return {
            "success": True,
            "suggestions": suggestions,
            "total_suggestions": len(suggestions),
            "primary_category": category,
        }

    def _get_category_suggestions(self, category: str) -> List[Dict[str, Any]]:
        """Get category-specific suggestions."""
        suggestions_map = {
            "fraud_report": [
                {
                    "type": "immediate_action",
                    "title": "Immediate Actions Required",
                    "summary": "1. Freeze affected accounts 2. Change online banking credentials 3. File police report if necessary",
                    "priority": "critical",
                }
            ],
            "technical_issue": [
                {
                    "type": "troubleshooting",
                    "title": "Basic Troubleshooting",
                    "summary": "1. Clear browser cache 2. Try incognito mode 3. Test with different device 4. Check internet connection",
                    "priority": "medium",
                }
            ],
            "billing_dispute": [
                {
                    "type": "documentation",
                    "title": "Required Documentation",
                    "summary": "Gather: 1. Transaction receipts 2. Correspondence with merchant 3. Bank statements",
                    "priority": "medium",
                }
            ],
        }

        return suggestions_map.get(category, [])

    def _check_escalation_need_by_category(self, category: str) -> List[str]:
        """Check escalation need by category."""
        return self.escalation_matrix.get(category, [])

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process support-related queries.

        Args:
            message: AgentMessage with support query

        Returns:
            AgentResponse with support information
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

            if action == "create_ticket":
                required_fields = ["customer_id", "subject", "description"]
                missing_fields = [field for field in required_fields if field not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                category = content.get("category", "")
                priority_str = content.get("priority", "medium")
                related_accounts = content.get("related_accounts", [])

                try:
                    priority = SupportTicketPriority(priority_str)
                except ValueError:
                    priority = SupportTicketPriority.MEDIUM

                result = await self.create_support_ticket(
                    content["customer_id"],
                    content["subject"],
                    content["description"],
                    category,
                    priority,
                    related_accounts,
                )

            elif action == "get_ticket_status":
                ticket_id = content.get("ticket_id")

                if not ticket_id:
                    return AgentResponse(
                        success=False,
                        error="ticket_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.get_ticket_status(ticket_id)

            elif action == "update_ticket":
                ticket_id = content.get("ticket_id")
                status_str = content.get("status")
                resolution = content.get("resolution")
                assigned_to = content.get("assigned_to")

                if not ticket_id or not status_str:
                    return AgentResponse(
                        success=False,
                        error="ticket_id and status are required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                try:
                    status = SupportTicketStatus(status_str)
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid status: {status_str}. Valid values: {[s.value for s in SupportTicketStatus]}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.update_ticket_status(ticket_id, status, resolution, assigned_to)

            elif action == "search_knowledge":
                query = content.get("query")
                category = content.get("category")
                limit = content.get("limit", 5)

                if not query:
                    return AgentResponse(
                        success=False,
                        error="query is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                kb_results = await self.search_knowledge_base(query, category, limit)
                result = {
                    "success": True,
                    "results": kb_results,
                    "count": len(kb_results),
                    "query": query,
                }

            elif action == "suggest_solutions":
                description = content.get("description")
                category = content.get("category", "")

                if not description:
                    return AgentResponse(
                        success=False,
                        error="description is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                result = await self.suggest_solutions(description, category)

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: create_ticket, get_ticket_status, update_ticket, search_knowledge, suggest_solutions",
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
                    next_actions=["retry", "escalate_to_human"],
                )

        except Exception as e:
            return await self.handle_error(e, message)

    def get_support_stats(self) -> Dict[str, Any]:
        """Get support agent statistics."""
        total_tickets = len(self.support_tickets)

        # Count by status
        status_counts = {}
        for ticket in self.support_tickets.values():
            status = ticket.status.value
            status_counts[status] = status_counts.get(status, 0) + 1

        # Count by priority
        priority_counts = {}
        for ticket in self.support_tickets.values():
            priority = ticket.priority.value
            priority_counts[priority] = priority_counts.get(priority, 0) + 1

        # Calculate average resolution time for closed tickets
        closed_tickets = [
            t
            for t in self.support_tickets.values()
            if t.status == SupportTicketStatus.RESOLVED and t.resolution_date
        ]

        avg_resolution_time = None
        if closed_tickets:
            total_hours = sum(
                (t.resolution_date - t.created_at).total_seconds() / 3600 for t in closed_tickets
            )
            avg_resolution_time = total_hours / len(closed_tickets)

        # Calculate SLA compliance
        sla_compliant = 0
        for ticket in closed_tickets:
            if ticket.resolution_date:
                resolution_hours = (
                    ticket.resolution_date - ticket.created_at
                ).total_seconds() / 3600
                target_hours = self.resolution_targets[ticket.priority]
                if resolution_hours <= target_hours:
                    sla_compliant += 1

        sla_compliance_rate = sla_compliant / len(closed_tickets) if closed_tickets else 0

        return {
            "total_tickets": total_tickets,
            "status_distribution": status_counts,
            "priority_distribution": priority_counts,
            "knowledge_base_articles": len(self.knowledge_base),
            "average_resolution_time_hours": (
                round(avg_resolution_time, 1) if avg_resolution_time else None
            ),
            "sla_compliance_rate": round(sla_compliance_rate * 100, 1),
            "active_customers": len(set(t.customer_id for t in self.support_tickets.values())),
        }
