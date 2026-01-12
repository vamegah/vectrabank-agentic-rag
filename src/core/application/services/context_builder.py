# Context builder service
"""
Context building service for multi-agent conversations.
Extracts, enriches, and manages context for banking conversations.
"""

from typing import Dict, List, Optional, Any, Set
from uuid import UUID, uuid4
from datetime import datetime, timezone, timedelta
import re

from ...domain.value_objects.banking_context import (
    BankingContext,
    ConversationType,
    CustomerIntent,
    SessionContext,
    RegulatoryContext,
    ProductContext,
)
from ...domain.entities.banking_entities import Customer, Account
from ..ports import CustomerRepository, AccountRepository, VectorStore


class ContextExtractor:
    """Extracts context from user input and system state"""

    # Intent patterns
    INTENT_PATTERNS = {
        CustomerIntent.CHECK_BALANCE: [
            r"(?i)(balance|how much|available)",
            r"(?i)(account.*balance|check.*balance)",
            r"(?i)(what.*balance|current.*balance)",
        ],
        CustomerIntent.TRANSFER_MONEY: [
            r"(?i)(transfer|send.*money|move.*money)",
            r"(?i)(wire.*transfer|send.*to)",
            r"(?i)(pay.*person|send.*funds)",
        ],
        CustomerIntent.PAY_BILL: [
            r"(?i)(pay.*bill|make.*payment)",
            r"(?i)(bill.*payment|utility.*bill)",
            r"(?i)(schedule.*payment|automatic.*payment)",
        ],
        CustomerIntent.REPORT_FRAUD: [
            r"(?i)(fraud|unauthorized|stolen)",
            r"(?i)(suspicious.*transaction|did.*not.*make)",
            r"(?i)(report.*fraud|dispute.*charge)",
        ],
        CustomerIntent.APPLY_LOAN: [
            r"(?i)(apply.*loan|get.*loan)",
            r"(?i)(loan.*application|need.*loan)",
            r"(?i)(mortgage|personal.*loan)",
        ],
        CustomerIntent.OPEN_ACCOUNT: [
            r"(?i)(open.*account|new.*account)",
            r"(?i)(create.*account|start.*account)",
            r"(?i)(account.*opening|apply.*account)",
        ],
    }

    # Entity extraction patterns
    ENTITY_PATTERNS = {
        "amount": r"\$?\d+(?:,\d{3})*(?:\.\d{2})?",
        "account_number": r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",
        "routing_number": r"\b\d{9}\b",
        "date": r"\b(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}-\d{2}-\d{2})\b",
        "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
    }

    @classmethod
    def extract_intents(cls, text: str) -> Set[CustomerIntent]:
        """Extract customer intents from text"""
        intents = set()

        for intent, patterns in cls.INTENT_PATTERNS.items():
            for pattern in patterns:
                if re.search(pattern, text):
                    intents.add(intent)
                    break

        return intents

    @classmethod
    def extract_entities(cls, text: str) -> Dict[str, List[str]]:
        """Extract entities from text"""
        entities = {}

        for entity_type, pattern in cls.ENTITY_PATTERNS.items():
            matches = re.findall(pattern, text)
            if matches:
                entities[entity_type] = matches

        return entities

    @classmethod
    def detect_conversation_type(cls, text: str, intents: Set[CustomerIntent]) -> ConversationType:
        """Detect conversation type from text and intents"""

        if CustomerIntent.REPORT_FRAUD in intents:
            return ConversationType.FRAUD_REPORT

        if CustomerIntent.APPLY_LOAN in intents:
            return ConversationType.LOAN_APPLICATION

        if CustomerIntent.OPEN_ACCOUNT in intents:
            return ConversationType.ACCOUNT_INQUIRY

        if any(
            intent in intents
            for intent in [
                CustomerIntent.CHECK_BALANCE,
                CustomerIntent.TRANSFER_MONEY,
                CustomerIntent.PAY_BILL,
            ]
        ):
            return ConversationType.TRANSACTION_SUPPORT

        # Default to general inquiry
        return ConversationType.ACCOUNT_INQUIRY


class ContextBuilder:
    """
    Builds and manages context for banking conversations.
    Combines user input, customer data, and system state.
    """

    def __init__(
        self,
        customer_repository: CustomerRepository,
        account_repository: AccountRepository,
        vector_store: VectorStore,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.customer_repo = customer_repository
        self.account_repo = account_repository
        self.vector_store = vector_store
        self.config = config or {}
        self.extractor = ContextExtractor()

        # Cache for frequently accessed data
        self._customer_cache: Dict[UUID, Customer] = {}
        self._account_cache: Dict[UUID, List[Account]] = {}

    async def build_banking_context(
        self,
        conversation_id: UUID,
        user_input: str,
        customer_id: Optional[UUID] = None,
        session_data: Optional[Dict[str, Any]] = None,
        previous_context: Optional[Dict[str, Any]] = None,
    ) -> BankingContext:
        """
        Build comprehensive banking context.

        Args:
            conversation_id: Unique conversation identifier
            user_input: User's message
            customer_id: Optional customer identifier
            session_data: Optional session information
            previous_context: Optional previous context for continuity

        Returns:
            BankingContext object
        """
        # Extract intents and entities
        intents = self.extractor.extract_intents(user_input)
        entities = self.extractor.extract_entities(user_input)

        # Detect conversation type
        conversation_type = self.extractor.detect_conversation_type(user_input, intents)

        # Get customer information if available
        customer = None
        customer_tier = "standard"

        if customer_id:
            customer = await self._get_customer(customer_id)
            if customer:
                customer_tier = customer.customer_tier.value

        # Build session context if provided
        session_context = None
        if session_data:
            session_context = await self._build_session_context(session_data)

        # Build regulatory context based on customer location
        regulatory_context = await self._build_regulatory_context(customer)

        # Determine if authentication is required
        requires_authentication = self._requires_authentication(
            conversation_type, intents, customer
        )

        # Determine if topic is sensitive
        is_sensitive_topic = self._is_sensitive_topic(conversation_type, intents)

        # Determine if compliance review is needed
        requires_compliance_review = self._requires_compliance_review(
            conversation_type, intents, customer
        )

        # Retrieve relevant knowledge base documents
        retrieved_docs = await self._retrieve_relevant_documents(
            user_input, conversation_type, customer
        )

        # Build the banking context
        context = BankingContext(
            conversation_id=conversation_id,
            customer_id=customer_id,
            conversation_type=conversation_type,
            detected_intents=frozenset(intents),
            customer_tier=customer_tier,
            language=session_data.get("language", "en") if session_data else "en",
            timezone=session_data.get("timezone", "UTC") if session_data else "UTC",
            regulatory_region=regulatory_context.jurisdiction if regulatory_context else "US",
            requires_authentication=requires_authentication,
            is_sensitive_topic=is_sensitive_topic,
            requires_compliance_review=requires_compliance_review,
            needs_human_escalation=self._needs_human_escalation(
                conversation_type, intents, customer
            ),
        )

        # Add metadata
        metadata = {
            "extracted_entities": entities,
            "retrieved_documents": retrieved_docs,
            "session_context": session_context.__dict__ if session_context else None,
            "regulatory_context": regulatory_context.__dict__ if regulatory_context else None,
            "customer_risk_score": customer.risk_score if customer else None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        # Merge with previous context if provided
        if previous_context:
            metadata["previous_context"] = previous_context

        # Add metadata as an attribute (in real implementation, this would be handled differently)
        context._metadata = metadata

        return context

    async def _get_customer(self, customer_id: UUID) -> Optional[Customer]:
        """Get customer with caching"""
        if customer_id in self._customer_cache:
            return self._customer_cache[customer_id]

        customer = await self.customer_repo.get_by_id(customer_id)
        if customer:
            self._customer_cache[customer_id] = customer

        return customer

    async def _build_session_context(self, session_data: Dict[str, Any]) -> SessionContext:
        """Build session context from session data"""
        return SessionContext(
            session_id=UUID(session_data.get("session_id", str(uuid4()))),
            user_id=UUID(session_data.get("user_id", str(uuid4()))),
            device_id=session_data.get("device_id"),
            ip_address=session_data.get("ip_address"),
            user_agent=session_data.get("user_agent"),
            authentication_level=session_data.get("authentication_level", "basic"),
            authentication_time=datetime.fromisoformat(
                session_data.get("authentication_time", datetime.now(timezone.utc).isoformat())
            ),
            session_expiry=datetime.fromisoformat(
                session_data.get(
                    "session_expiry", (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
                )
            ),
            preferred_channels=frozenset(session_data.get("preferred_channels", ["web"])),
            accessibility_needs=frozenset(session_data.get("accessibility_needs", [])),
        )

    async def _build_regulatory_context(self, customer: Optional[Customer]) -> RegulatoryContext:
        """Build regulatory context based on customer location"""
        # In a real implementation, this would query a regulatory database
        # based on customer address or other location data

        default_regulations = frozenset(["gdpr", "ccpa", "pci_dss"])

        return RegulatoryContext(
            jurisdiction="US",  # Default to US
            regulations=default_regulations,
            compliance_level="high",
            data_retention_period_days=365 * 7,  # 7 years
            requires_consent=True,
            consent_given=True,  # Assume consent given for banking
            requires_data_masking=True,
            requires_encryption=True,
            allows_data_export=False,
        )

    def _requires_authentication(
        self,
        conversation_type: ConversationType,
        intents: Set[CustomerIntent],
        customer: Optional[Customer],
    ) -> bool:
        """Determine if authentication is required"""
        # Always require authentication for sensitive operations
        sensitive_intents = {
            CustomerIntent.TRANSFER_MONEY,
            CustomerIntent.PAY_BILL,
            CustomerIntent.REPORT_FRAUD,
            CustomerIntent.APPLY_LOAN,
            CustomerIntent.CLOSE_ACCOUNT,
            CustomerIntent.CHANGE_LIMITS,
        }

        if intents.intersection(sensitive_intents):
            return True

        # Require authentication for high-risk customers
        if customer and customer.risk_score > 70:
            return True

        # Some conversation types always require auth
        if conversation_type in [
            ConversationType.TRANSACTION_SUPPORT,
            ConversationType.LOAN_APPLICATION,
            ConversationType.FRAUD_REPORT,
        ]:
            return True

        return False

    def _is_sensitive_topic(
        self, conversation_type: ConversationType, intents: Set[CustomerIntent]
    ) -> bool:
        """Determine if the topic is sensitive"""
        sensitive_conversations = {
            ConversationType.FRAUD_REPORT,
            ConversationType.COMPLAINT,
            ConversationType.KYC_VERIFICATION,
        }

        sensitive_intents = {CustomerIntent.REPORT_FRAUD, CustomerIntent.DISPUTE_CHARGE}

        return conversation_type in sensitive_conversations or bool(
            intents.intersection(sensitive_intents)
        )

    def _requires_compliance_review(
        self,
        conversation_type: ConversationType,
        intents: Set[CustomerIntent],
        customer: Optional[Customer],
    ) -> bool:
        """Determine if compliance review is required"""
        # Always review high-risk operations
        if conversation_type == ConversationType.FRAUD_REPORT:
            return True

        # Review for high-risk customers
        if customer and customer.risk_score > 80:
            return True

        # Review large transactions (extracted from entities in real implementation)
        large_amount_intents = {CustomerIntent.TRANSFER_MONEY, CustomerIntent.PAY_BILL}

        if intents.intersection(large_amount_intents):
            return True

        return False

    def _needs_human_escalation(
        self,
        conversation_type: ConversationType,
        intents: Set[CustomerIntent],
        customer: Optional[Customer],
    ) -> bool:
        """Determine if human escalation is needed"""
        # Always escalate complaints
        if conversation_type == ConversationType.COMPLAINT:
            return True

        # Escalate for very high risk customers
        if customer and customer.risk_score > 90:
            return True

        # Escalate complex multi-intent conversations
        if len(intents) > 2:
            return True

        return False

    async def _retrieve_relevant_documents(
        self, user_input: str, conversation_type: ConversationType, customer: Optional[Customer]
    ) -> List[Dict[str, Any]]:
        """Retrieve relevant documents from knowledge base"""
        try:
            # Build search query
            search_terms = [user_input]

            # Add conversation type as context
            search_terms.append(conversation_type.value)

            # Add customer tier if available
            if customer:
                search_terms.append(customer.customer_tier.value)

            # Combine search terms
            search_query = " ".join(search_terms)

            # Apply filters based on conversation type
            filters = {}
            if conversation_type == ConversationType.LOAN_APPLICATION:
                filters["document_type"] = "loan_policy"
            elif conversation_type == ConversationType.FRAUD_REPORT:
                filters["document_type"] = "fraud_procedure"

            # Search vector store
            documents = await self.vector_store.search(
                query=search_query, top_k=5, filters=filters if filters else None
            )

            return documents

        except Exception as e:
            # Log error but don't fail context building
            print(f"Error retrieving documents: {e}")
            return []

    async def enrich_context_with_customer_data(
        self, context: BankingContext, customer_id: UUID
    ) -> BankingContext:
        """
        Enrich context with detailed customer data.

        Args:
            context: Existing banking context
            customer_id: Customer identifier

        Returns:
            Enriched BankingContext
        """
        customer = await self._get_customer(customer_id)
        if not customer:
            return context

        # Get customer accounts
        accounts = await self.account_repo.get_by_customer(customer_id)

        # Update metadata with customer data
        if hasattr(context, "_metadata"):
            context._metadata.update(
                {
                    "customer_details": {
                        "full_name": customer.get_full_name(),
                        "risk_score": customer.risk_score,
                        "kyc_status": customer.kyc_status,
                        "account_count": len(accounts),
                        "total_balance": sum(acc.balance for acc in accounts),
                        "accounts": [
                            {
                                "account_id": str(acc.account_id),
                                "type": acc.account_type.value,
                                "balance": acc.balance,
                                "account_number_masked": self._mask_account_number(
                                    acc.account_number
                                ),
                            }
                            for acc in accounts
                        ],
                    }
                }
            )

        return context

    def _mask_account_number(self, account_number: str) -> str:
        """Mask account number for display"""
        if len(account_number) > 4:
            return f"****{account_number[-4:]}"
        return "****"

    async def update_context_with_response(
        self, context: BankingContext, agent_response: str, agent_type: str, confidence: float
    ) -> BankingContext:
        """
        Update context with agent response.

        Args:
            context: Existing context
            agent_response: Agent's response
            agent_type: Type of agent that responded
            confidence: Confidence score of response

        Returns:
            Updated BankingContext
        """
        # In a real implementation, this would update the context
        # based on the agent's response and confidence

        if hasattr(context, "_metadata"):
            context._metadata["last_response"] = {
                "agent_type": agent_type,
                "confidence": confidence,
                "timestamp": datetime.utcnow().isoformat(),
            }

            # Update authentication requirement based on response
            if "authenticated" in agent_response.lower():
                context.requires_authentication = False

        return context

    async def build_product_context(
        self, product_ids: List[UUID], customer_attributes: Dict[str, Any]
    ) -> ProductContext:
        """
        Build product context for product-related conversations.

        Args:
            product_ids: List of product identifiers
            customer_attributes: Customer attributes for eligibility checking

        Returns:
            ProductContext object
        """
        # In a real implementation, this would query a product database
        # For now, return a mock ProductContext

        return ProductContext(
            product_type="checking_account",
            product_ids=frozenset(product_ids),
            features=frozenset(
                ["no_monthly_fee", "free_atm_withdrawals", "mobile_check_deposit", "bill_pay"]
            ),
            eligibility_criteria={
                "minimum_age": 18,
                "minimum_deposit": 25.0,
                "credit_score": {"min": 600},
            },
            fees={"monthly_maintenance": 0.0, "atm_fee": 0.0, "overdraft_fee": 35.0},
            interest_rates={"apy": 0.01, "apr": 0.015},
        )

    async def validate_context(self, context: BankingContext) -> Dict[str, Any]:
        """
        Validate context for consistency and completeness.

        Args:
            context: BankingContext to validate

        Returns:
            Dictionary with validation results
        """
        validation_results = {"is_valid": True, "warnings": [], "errors": []}

        # Check for missing customer ID when required
        if context.requires_authentication and not context.customer_id:
            validation_results["is_valid"] = False
            validation_results["errors"].append("Customer ID required for authenticated operations")

        # Check for sensitive operations without proper flags
        if context.is_sensitive_topic and not context.requires_compliance_review:
            validation_results["warnings"].append("Sensitive topic may require compliance review")

        # Check for multiple intents without escalation
        if context.has_multiple_intents and not context.needs_human_escalation:
            validation_results["warnings"].append(
                "Multiple intents detected, consider human escalation"
            )

        # Validate regulatory compliance
        if context.regulatory_region == "EU" and not hasattr(context, "_metadata"):
            validation_results["warnings"].append(
                "GDPR compliance requires proper metadata handling"
            )

        return validation_results
