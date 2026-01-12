# Multi-agent retrieval strategy
"""
Multi-agent retrieval coordination system for banking RAG.
Coordinates specialized agents for different banking domains.
"""

from typing import List, Dict, Any, Optional, Tuple, Callable
from dataclasses import dataclass, field
from enum import Enum
import asyncio
import concurrent.futures
from datetime import datetime
import logging
import json
from abc import ABC, abstractmethod
import uuid

from ..document_processing.embedding_generator import EmbeddingGenerator, AzureOpenAIEmbedding
from ..vector_store.azure_ai_search import AzureAISearchClient
from .hybrid_search import HybridSearchStrategy
from .reranking import CrossEncoderReranker, DiversityReranker

logger = logging.getLogger(__name__)


class AgentSpecialization(Enum):
    """Specialization areas for retrieval agents"""

    ACCOUNT_SERVICES = "account_services"
    LOAN_PRODUCTS = "loan_products"
    CREDIT_CARDS = "credit_cards"
    INVESTMENTS = "investments"
    FRAUD_SECURITY = "fraud_security"
    COMPLIANCE_REGULATORY = "compliance_regulatory"
    FEE_CHARGES = "fee_charges"
    CUSTOMER_SUPPORT = "customer_support"
    TERMS_CONDITIONS = "terms_conditions"
    GENERAL_BANKING = "general_banking"


@dataclass
class AgentConfig:
    """Configuration for retrieval agents"""

    agent_id: str
    specialization: AgentSpecialization
    description: str
    search_filters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 1  # 1=highest, 5=lowest
    max_results: int = 5
    confidence_threshold: float = 0.7
    active: bool = True
    fallback_agents: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RetrievalResult:
    """Result from a retrieval agent"""

    agent_id: str
    specialization: AgentSpecialization
    query: str
    results: List[Dict[str, Any]]
    confidence: float
    processing_time: float
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


class RetrievalAgent(ABC):
    """Abstract base class for retrieval agents"""

    def __init__(self, config: AgentConfig, search_client: AzureAISearchClient):
        self.config = config
        self.search_client = search_client
        self.embedding_generator = AzureOpenAIEmbedding()
        self.hybrid_search = HybridSearchStrategy(search_client, self.embedding_generator)

        # Agent statistics
        self.query_count = 0
        self.success_count = 0
        self.average_confidence = 0.0
        self.total_processing_time = 0.0

        logger.info(
            f"Initialized retrieval agent: {config.agent_id} ({config.specialization.value})"
        )

    @abstractmethod
    async def retrieve(self, query: str, context: Dict[str, Any] = None) -> RetrievalResult:
        """Execute retrieval with agent specialization"""
        pass

    @abstractmethod
    def analyze_query(self, query: str) -> Tuple[float, Dict[str, Any]]:
        """Analyze query relevance to agent specialization"""
        pass

    def build_filters(self, context: Dict[str, Any] = None) -> str:
        """Build search filters for agent specialization"""
        filters = []

        # Add agent-specific filters
        if self.config.search_filters:
            for key, value in self.config.search_filters.items():
                if isinstance(value, list):
                    if value:
                        value_str = ",".join([f"'{v}'" for v in value])
                        filters.append(f"{key} in ({value_str})")
                else:
                    filters.append(f"{key} eq '{value}'")

        # Add context filters
        if context:
            if context.get("customer_segment"):
                filters.append(f"customer_segment eq '{context['customer_segment']}'")
            if context.get("region"):
                filters.append(f"region eq '{context['region']}'")
            if context.get("product_type"):
                filters.append(f"product_type eq '{context['product_type']}'")

        return " and ".join(filters) if filters else None

    def update_statistics(self, confidence: float, processing_time: float, success: bool = True):
        """Update agent performance statistics"""
        self.query_count += 1
        if success:
            self.success_count += 1

        # Update running average of confidence
        self.average_confidence = (
            self.average_confidence * (self.query_count - 1) + confidence
        ) / self.query_count

        self.total_processing_time += processing_time

    def get_statistics(self) -> Dict[str, Any]:
        """Get agent performance statistics"""
        return {
            "agent_id": self.config.agent_id,
            "specialization": self.config.specialization.value,
            "query_count": self.query_count,
            "success_count": self.success_count,
            "error_count": self.query_count - self.success_count,
            "success_rate": self.success_count / self.query_count if self.query_count > 0 else 0,
            "average_confidence": self.average_confidence,
            "total_processing_time": self.total_processing_time,
            "average_processing_time": (
                self.total_processing_time / self.query_count if self.query_count > 0 else 0
            ),
            "active": self.config.active,
        }


class AccountServicesAgent(RetrievalAgent):
    """Agent for account-related queries (checking, savings, etc.)"""

    def __init__(self, config: AgentConfig, search_client: AzureAISearchClient):
        super().__init__(config, search_client)
        self.account_keywords = [
            "checking",
            "savings",
            "account",
            "balance",
            "deposit",
            "withdrawal",
            "overdraft",
            "minimum balance",
            "interest rate",
            "statement",
            "fees",
        ]

    async def retrieve(self, query: str, context: Dict[str, Any] = None) -> RetrievalResult:
        start_time = datetime.now()

        try:
            # Analyze query relevance
            confidence, analysis = self.analyze_query(query)

            if confidence < self.config.confidence_threshold:
                return RetrievalResult(
                    agent_id=self.config.agent_id,
                    specialization=self.config.specialization,
                    query=query,
                    results=[],
                    confidence=confidence,
                    processing_time=(datetime.now() - start_time).total_seconds(),
                    metadata={"analysis": analysis, "reason": "Low confidence"},
                )

            # Build specialized filters
            filters = self.build_filters(context)

            # Execute search with account-specific boosting
            search_context = {
                "product_type": "checking" if "checking" in query.lower() else "savings",
                "boost_account_docs": True,
            }

            if context:
                search_context.update(context)

            search_results = self.hybrid_search.search(
                query=query, context=search_context, filters=filters
            )

            # Process and filter results
            processed_results = self._process_results(search_results["results"])

            result = RetrievalResult(
                agent_id=self.config.agent_id,
                specialization=self.config.specialization,
                query=query,
                results=processed_results[: self.config.max_results],
                confidence=confidence,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={
                    "analysis": analysis,
                    "search_times": search_results.get("search_times", {}),
                    "total_results": len(processed_results),
                },
            )

            self.update_statistics(confidence, result.processing_time, True)
            return result

        except Exception as e:
            logger.error(f"Error in AccountServicesAgent.retrieve: {e}")
            self.update_statistics(0.0, (datetime.now() - start_time).total_seconds(), False)

            return RetrievalResult(
                agent_id=self.config.agent_id,
                specialization=self.config.specialization,
                query=query,
                results=[],
                confidence=0.0,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={"error": str(e)},
                error=str(e),
            )

    def analyze_query(self, query: str) -> Tuple[float, Dict[str, Any]]:
        """Analyze query relevance to account services"""
        query_lower = query.lower()

        # Check for account-related keywords
        keyword_matches = []
        for keyword in self.account_keywords:
            if keyword in query_lower:
                keyword_matches.append(keyword)

        # Calculate confidence based on keyword matches
        base_confidence = len(keyword_matches) / len(self.account_keywords)

        # Boost confidence for specific account types
        if any(word in query_lower for word in ["checking", "current account"]):
            base_confidence = min(1.0, base_confidence + 0.3)
        elif any(word in query_lower for word in ["savings", "deposit account"]):
            base_confidence = min(1.0, base_confidence + 0.2)

        # Check for transaction-related terms
        transaction_terms = ["transfer", "transaction", "payment", "bill pay"]
        if any(term in query_lower for term in transaction_terms):
            base_confidence = min(1.0, base_confidence + 0.1)

        analysis = {
            "keyword_matches": keyword_matches,
            "is_account_query": base_confidence > 0.3,
            "query_category": "account_services",
        }

        return base_confidence, analysis

    def _process_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Process and enrich account-related results"""
        processed = []

        for result in results:
            metadata = result.get("metadata", {})

            # Add account-specific metadata
            enriched_metadata = metadata.copy()
            enriched_metadata.update(
                {
                    "agent_processed": True,
                    "agent_specialization": self.config.specialization.value,
                    "processing_timestamp": datetime.now().isoformat(),
                }
            )

            # Add relevance score based on account type
            content_lower = result.get("content", "").lower()
            account_type_score = 0

            if "checking" in content_lower or "current account" in content_lower:
                account_type_score += 0.2
            if "savings" in content_lower:
                account_type_score += 0.1
            if "interest" in content_lower:
                account_type_score += 0.1

            processed_result = result.copy()
            processed_result["metadata"] = enriched_metadata
            processed_result["relevance_score"] = (
                result.get("combined_score", 0) + account_type_score
            )

            processed.append(processed_result)

        return processed


class LoanProductsAgent(RetrievalAgent):
    """Agent for loan-related queries (personal, mortgage, business loans)"""

    def __init__(self, config: AgentConfig, search_client: AzureAISearchClient):
        super().__init__(config, search_client)
        self.loan_keywords = [
            "loan",
            "mortgage",
            "credit",
            "interest rate",
            "apr",
            "term",
            "principal",
            "emi",
            "down payment",
            "collateral",
            "approval",
            "refinance",
            "home equity",
            "personal loan",
            "business loan",
        ]
        self.loan_types = {
            "personal": ["personal loan", "unsecured loan"],
            "mortgage": ["mortgage", "home loan", "housing loan"],
            "auto": ["auto loan", "car loan", "vehicle loan"],
            "business": ["business loan", "commercial loan", "sme loan"],
        }

    async def retrieve(self, query: str, context: Dict[str, Any] = None) -> RetrievalResult:
        start_time = datetime.now()

        try:
            confidence, analysis = self.analyze_query(query)

            if confidence < self.config.confidence_threshold:
                return RetrievalResult(
                    agent_id=self.config.agent_id,
                    specialization=self.config.specialization,
                    query=query,
                    results=[],
                    confidence=confidence,
                    processing_time=(datetime.now() - start_time).total_seconds(),
                    metadata={"analysis": analysis},
                )

            # Determine loan type from query
            loan_type = self._detect_loan_type(query)

            # Build filters
            filters = self.build_filters(context)
            if loan_type and filters:
                filters += f" and loan_type eq '{loan_type}'"
            elif loan_type:
                filters = f"loan_type eq '{loan_type}'"

            # Execute search
            search_context = {
                "product_type": "loan",
                "loan_type": loan_type,
                "boost_loan_docs": True,
            }

            if context:
                search_context.update(context)

            search_results = self.hybrid_search.search(
                query=query, context=search_context, filters=filters
            )

            # Process results
            processed_results = self._process_results(search_results["results"], loan_type)

            result = RetrievalResult(
                agent_id=self.config.agent_id,
                specialization=self.config.specialization,
                query=query,
                results=processed_results[: self.config.max_results],
                confidence=confidence,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={
                    "analysis": analysis,
                    "loan_type": loan_type,
                    "search_times": search_results.get("search_times", {}),
                },
            )

            self.update_statistics(confidence, result.processing_time, True)
            return result

        except Exception as e:
            logger.error(f"Error in LoanProductsAgent.retrieve: {e}")
            self.update_statistics(0.0, (datetime.now() - start_time).total_seconds(), False)

            return RetrievalResult(
                agent_id=self.config.agent_id,
                specialization=self.config.specialization,
                query=query,
                results=[],
                confidence=0.0,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={"error": str(e)},
                error=str(e),
            )

    def analyze_query(self, query: str) -> Tuple[float, Dict[str, Any]]:
        """Analyze query relevance to loan products"""
        query_lower = query.lower()

        # Check for loan-related keywords
        keyword_matches = []
        for keyword in self.loan_keywords:
            if keyword in query_lower:
                keyword_matches.append(keyword)

        # Calculate base confidence
        base_confidence = len(keyword_matches) / len(self.loan_keywords)

        # Detect loan type for additional confidence
        loan_type = self._detect_loan_type(query)
        if loan_type:
            base_confidence = min(1.0, base_confidence + 0.3)

        # Check for rate-related terms
        rate_terms = ["rate", "apr", "interest", "percentage"]
        if any(term in query_lower for term in rate_terms):
            base_confidence = min(1.0, base_confidence + 0.1)

        analysis = {
            "keyword_matches": keyword_matches,
            "loan_type": loan_type,
            "is_loan_query": base_confidence > 0.3,
            "query_category": "loan_products",
        }

        return base_confidence, analysis

    def _detect_loan_type(self, query: str) -> Optional[str]:
        """Detect specific loan type from query"""
        query_lower = query.lower()

        for loan_type, keywords in self.loan_types.items():
            for keyword in keywords:
                if keyword in query_lower:
                    return loan_type

        return None

    def _process_results(
        self, results: List[Dict[str, Any]], loan_type: Optional[str]
    ) -> List[Dict[str, Any]]:
        """Process and enrich loan-related results"""
        processed = []

        for result in results:
            metadata = result.get("metadata", {})

            # Enrich with loan-specific information
            enriched_metadata = metadata.copy()
            enriched_metadata.update(
                {
                    "agent_processed": True,
                    "agent_specialization": self.config.specialization.value,
                    "suggested_loan_type": loan_type,
                    "processing_timestamp": datetime.now().isoformat(),
                }
            )

            # Calculate loan-specific relevance
            content_lower = result.get("content", "").lower()
            loan_relevance_score = 0

            # Boost relevance based on loan type match
            if loan_type and loan_type in content_lower:
                loan_relevance_score += 0.3

            # Boost for rate information
            if any(term in content_lower for term in ["rate", "apr", "interest"]):
                loan_relevance_score += 0.1

            # Boost for eligibility criteria
            if any(term in content_lower for term in ["eligibility", "qualify", "requirement"]):
                loan_relevance_score += 0.1

            processed_result = result.copy()
            processed_result["metadata"] = enriched_metadata
            processed_result["relevance_score"] = (
                result.get("combined_score", 0) + loan_relevance_score
            )

            processed.append(processed_result)

        return processed


class FraudSecurityAgent(RetrievalAgent):
    """Agent for fraud detection and security-related queries"""

    def __init__(self, config: AgentConfig, search_client: AzureAISearchClient):
        super().__init__(config, search_client)
        self.fraud_keywords = [
            "fraud",
            "security",
            "scam",
            "phishing",
            "identity theft",
            "unauthorized",
            "suspicious",
            "breach",
            "hack",
            "cyber",
            "authentication",
            "verification",
            "2fa",
            "mfa",
            "password",
            "lock",
            "freeze",
            "report",
            "dispute",
        ]
        self.urgency_indicators = [
            "emergency",
            "urgent",
            "immediately",
            "now",
            "asap",
            "hacked",
            "stolen",
            "compromised",
        ]

    async def retrieve(self, query: str, context: Dict[str, Any] = None) -> RetrievalResult:
        start_time = datetime.now()

        try:
            confidence, analysis = self.analyze_query(query)

            # For fraud/security queries, we might want to lower threshold
            # due to urgency, but also need to be careful about false positives
            effective_threshold = self.config.confidence_threshold

            if confidence < effective_threshold:
                return RetrievalResult(
                    agent_id=self.config.agent_id,
                    specialization=self.config.specialization,
                    query=query,
                    results=[],
                    confidence=confidence,
                    processing_time=(datetime.now() - start_time).total_seconds(),
                    metadata={"analysis": analysis},
                )

            # Build filters with security considerations
            filters = self.build_filters(context)

            # Add security-specific filters
            security_filters = ["confidentiality_level eq 'confidential'", "contains_pii eq false"]
            if filters:
                filters += " and (" + " or ".join(security_filters) + ")"
            else:
                filters = " or ".join(security_filters)

            # Check for urgency
            is_urgent = self._check_urgency(query)

            # Execute search with security context
            search_context = {
                "product_type": "security",
                "is_urgent": is_urgent,
                "authorized_for_pii": (
                    context.get("authorized_for_pii", False) if context else False
                ),
            }

            if context:
                search_context.update(context)

            # For urgent queries, prioritize speed over comprehensiveness
            top_k = 3 if is_urgent else self.config.max_results

            search_results = self.hybrid_search.search(
                query=query, context=search_context, filters=filters
            )

            # Process results with security considerations
            processed_results = self._process_results(
                search_results["results"],
                is_urgent,
                context.get("authorized_for_pii", False) if context else False,
            )

            result = RetrievalResult(
                agent_id=self.config.agent_id,
                specialization=self.config.specialization,
                query=query,
                results=processed_results[:top_k],
                confidence=confidence,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={
                    "analysis": analysis,
                    "is_urgent": is_urgent,
                    "security_clearance": (
                        context.get("authorized_for_pii", False) if context else False
                    ),
                    "search_times": search_results.get("search_times", {}),
                },
            )

            self.update_statistics(confidence, result.processing_time, True)
            return result

        except Exception as e:
            logger.error(f"Error in FraudSecurityAgent.retrieve: {e}")
            self.update_statistics(0.0, (datetime.now() - start_time).total_seconds(), False)

            return RetrievalResult(
                agent_id=self.config.agent_id,
                specialization=self.config.specialization,
                query=query,
                results=[],
                confidence=0.0,
                processing_time=(datetime.now() - start_time).total_seconds(),
                metadata={"error": str(e)},
                error=str(e),
            )

    def analyze_query(self, query: str) -> Tuple[float, Dict[str, Any]]:
        """Analyze query relevance to fraud and security"""
        query_lower = query.lower()

        # Check for fraud/security keywords
        keyword_matches = []
        for keyword in self.fraud_keywords:
            if keyword in query_lower:
                keyword_matches.append(keyword)

        # Calculate base confidence
        base_confidence = len(keyword_matches) / len(self.fraud_keywords)

        # Check for urgency indicators
        is_urgent = self._check_urgency(query)
        if is_urgent:
            base_confidence = min(1.0, base_confidence + 0.2)

        # Check for account compromise indicators
        compromise_terms = ["hacked", "stolen", "compromised", "unauthorized access"]
        if any(term in query_lower for term in compromise_terms):
            base_confidence = min(1.0, base_confidence + 0.3)

        analysis = {
            "keyword_matches": keyword_matches,
            "is_urgent": is_urgent,
            "is_security_query": base_confidence > 0.2,  # Lower threshold for security
            "query_category": "fraud_security",
        }

        return base_confidence, analysis

    def _check_urgency(self, query: str) -> bool:
        """Check if query indicates urgency"""
        query_lower = query.lower()
        return any(indicator in query_lower for indicator in self.urgency_indicators)

    def _process_results(
        self, results: List[Dict[str, Any]], is_urgent: bool, authorized_for_pii: bool
    ) -> List[Dict[str, Any]]:
        """Process and enrich security-related results with PII handling"""
        processed = []

        for result in results:
            metadata = result.get("metadata", {})

            # Check if result contains PII and user is not authorized
            contains_pii = metadata.get("contains_pii", False)
            if contains_pii and not authorized_for_pii:
                # Redact or skip PII-containing results
                continue

            # Enrich with security metadata
            enriched_metadata = metadata.copy()
            enriched_metadata.update(
                {
                    "agent_processed": True,
                    "agent_specialization": self.config.specialization.value,
                    "is_urgent": is_urgent,
                    "pii_handled": True if contains_pii else False,
                    "processing_timestamp": datetime.now().isoformat(),
                }
            )

            # Calculate security relevance
            content_lower = result.get("content", "").lower()
            security_relevance_score = 0

            # Boost for action-oriented content
            action_terms = ["immediately", "contact", "call", "report", "dispute", "freeze"]
            if any(term in content_lower for term in action_terms):
                security_relevance_score += 0.2

            # Boost for preventive measures
            preventive_terms = ["prevent", "protect", "secure", "enable", "setup"]
            if any(term in content_lower for term in preventive_terms):
                security_relevance_score += 0.1

            processed_result = result.copy()
            processed_result["metadata"] = enriched_metadata
            processed_result["relevance_score"] = (
                result.get("combined_score", 0) + security_relevance_score
            )

            # For urgent queries, add urgency flag
            if is_urgent:
                processed_result["urgency_flag"] = True

            processed.append(processed_result)

        return processed


class MultiAgentRetrievalCoordinator:
    """
    Coordinates multiple specialized retrieval agents.
    Routes queries to appropriate agents and combines their results.
    """

    def __init__(
        self,
        search_client: AzureAISearchClient,
        embedding_generator: EmbeddingGenerator = None,
        reranker: CrossEncoderReranker = None,
    ):
        self.search_client = search_client
        self.embedding_generator = embedding_generator or AzureOpenAIEmbedding()
        self.reranker = reranker or CrossEncoderReranker()

        # Agent registry
        self.agents: Dict[str, RetrievalAgent] = {}
        self.agent_configs: Dict[str, AgentConfig] = {}

        # Coordination state
        self.coordination_history = []
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=10)

        # Performance tracking
        self.total_queries = 0
        self.successful_coordinations = 0
        self.average_response_time = 0.0

        logger.info("MultiAgentRetrievalCoordinator initialized")

    def register_agent(self, agent: RetrievalAgent) -> None:
        """Register a retrieval agent"""
        self.agents[agent.config.agent_id] = agent
        self.agent_configs[agent.config.agent_id] = agent.config

        logger.info(
            f"Registered agent: {agent.config.agent_id} " f"({agent.config.specialization.value})"
        )

    def create_default_agents(self) -> None:
        """Create and register default banking agents"""
        default_agents = [
            AgentConfig(
                agent_id="account_services_001",
                specialization=AgentSpecialization.ACCOUNT_SERVICES,
                description="Handles checking, savings, and general account queries",
                search_filters={
                    "document_type": ["account_agreement", "fee_schedule", "disclosure"],
                    "product_type": ["checking", "savings"],
                },
                priority=1,
                max_results=7,
                confidence_threshold=0.6,
            ),
            AgentConfig(
                agent_id="loan_products_001",
                specialization=AgentSpecialization.LOAN_PRODUCTS,
                description="Handles personal, mortgage, and business loan queries",
                search_filters={
                    "document_type": ["loan_agreement", "disclosure", "terms_conditions"],
                    "product_type": ["loan"],
                },
                priority=2,
                max_results=5,
                confidence_threshold=0.65,
            ),
            AgentConfig(
                agent_id="fraud_security_001",
                specialization=AgentSpecialization.FRAUD_SECURITY,
                description="Handles fraud detection, security, and breach-related queries",
                search_filters={
                    "document_type": ["disclosure", "regulatory", "terms_conditions"],
                    "confidentiality_level": ["confidential", "internal"],
                },
                priority=1,  # High priority for security
                max_results=5,
                confidence_threshold=0.5,  # Lower threshold for security
                fallback_agents=["customer_support_001"],
            ),
            AgentConfig(
                agent_id="compliance_regulatory_001",
                specialization=AgentSpecialization.COMPLIANCE_REGULATORY,
                description="Handles compliance, regulatory, and policy queries",
                search_filters={
                    "document_type": ["regulatory", "disclosure", "terms_conditions"],
                    "region": ["US", "EU", "UK"],
                },
                priority=3,
                max_results=6,
                confidence_threshold=0.7,
            ),
            AgentConfig(
                agent_id="customer_support_001",
                specialization=AgentSpecialization.CUSTOMER_SUPPORT,
                description="General customer support and FAQ queries",
                search_filters={"document_type": ["faq", "terms_conditions", "disclosure"]},
                priority=5,  # Fallback agent
                max_results=8,
                confidence_threshold=0.4,  # Low threshold as fallback
            ),
        ]

        # Create and register agents
        for config in default_agents:
            agent = self._create_agent_by_specialization(config)
            if agent:
                self.register_agent(agent)

    def _create_agent_by_specialization(self, config: AgentConfig) -> Optional[RetrievalAgent]:
        """Create agent instance based on specialization"""
        if config.specialization == AgentSpecialization.ACCOUNT_SERVICES:
            return AccountServicesAgent(config, self.search_client)
        elif config.specialization == AgentSpecialization.LOAN_PRODUCTS:
            return LoanProductsAgent(config, self.search_client)
        elif config.specialization == AgentSpecialization.FRAUD_SECURITY:
            return FraudSecurityAgent(config, self.search_client)
        elif config.specialization == AgentSpecialization.CUSTOMER_SUPPORT:
            return RetrievalAgent(config, self.search_client)  # Use base agent for now
        else:
            logger.warning(f"No specific implementation for {config.specialization}")
            return RetrievalAgent(config, self.search_client)

    async def coordinate_retrieval(
        self, query: str, context: Dict[str, Any] = None, strategy: str = "parallel"
    ) -> Dict[str, Any]:
        """
        Coordinate retrieval across multiple agents

        Args:
            query: User query
            context: Additional context (customer segment, region, etc.)
            strategy: Coordination strategy ("parallel", "sequential", "adaptive")
        """
        start_time = datetime.now()
        self.total_queries += 1

        try:
            # Analyze query to determine relevant agents
            agent_scores = await self._analyze_query_relevance(query)

            # Select agents based on strategy
            selected_agents = self._select_agents(agent_scores, strategy, context)

            # Execute retrieval with selected agents
            agent_results = await self._execute_agent_retrieval(
                selected_agents, query, context, strategy
            )

            # Combine and rerank results
            combined_results = await self._combine_and_rerank_results(agent_results)

            # Generate coordination summary
            coordination_summary = self._generate_coordination_summary(
                agent_results, combined_results, query, start_time
            )

            # Update coordination history
            self.coordination_history.append(coordination_summary)

            # Update performance statistics
            processing_time = (datetime.now() - start_time).total_seconds()
            self.successful_coordinations += 1
            self.average_response_time = (
                self.average_response_time * (self.successful_coordinations - 1) + processing_time
            ) / self.successful_coordinations

            return {
                "query": query,
                "results": combined_results,
                "coordination_summary": coordination_summary,
                "agent_results": {
                    agent_id: {
                        "specialization": result.specialization.value,
                        "confidence": result.confidence,
                        "result_count": len(result.results),
                        "processing_time": result.processing_time,
                    }
                    for agent_id, result in agent_results.items()
                },
                "processing_time": processing_time,
                "strategy_used": strategy,
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"Error in coordinate_retrieval: {e}")

            # Fallback to single agent if coordination fails
            fallback_result = await self._fallback_retrieval(query, context)

            return {
                "query": query,
                "results": fallback_result.get("results", []),
                "coordination_summary": {"error": str(e), "fallback_used": True, "success": False},
                "agent_results": {},
                "processing_time": (datetime.now() - start_time).total_seconds(),
                "strategy_used": "fallback",
                "timestamp": datetime.now().isoformat(),
            }

    async def _analyze_query_relevance(self, query: str) -> Dict[str, float]:
        """Analyze query relevance to all registered agents"""
        agent_scores = {}

        # Use thread pool for parallel analysis
        loop = asyncio.get_event_loop()
        futures = []

        for agent_id, agent in self.agents.items():
            if agent.config.active:
                future = loop.run_in_executor(self.executor, agent.analyze_query, query)
                futures.append((agent_id, future))

        # Collect results
        for agent_id, future in futures:
            try:
                confidence, _ = await future
                agent_scores[agent_id] = confidence
            except Exception as e:
                logger.error(f"Error analyzing query for agent {agent_id}: {e}")
                agent_scores[agent_id] = 0.0

        return agent_scores

    def _select_agents(
        self, agent_scores: Dict[str, float], strategy: str, context: Dict[str, Any] = None
    ) -> List[str]:
        """Select agents based on strategy and scores"""
        selected_agents = []

        if strategy == "parallel":
            # Select all agents with confidence above threshold
            threshold = 0.3  # Base threshold
            if context and context.get("urgency_level") == "high":
                threshold = 0.2  # Lower threshold for urgent queries

            for agent_id, score in agent_scores.items():
                agent = self.agents[agent_id]
                agent_threshold = agent.config.confidence_threshold

                if score >= max(threshold, agent_threshold * 0.8):
                    selected_agents.append(agent_id)

        elif strategy == "sequential":
            # Select top N agents by confidence
            top_n = 3
            sorted_agents = sorted(agent_scores.items(), key=lambda x: x[1], reverse=True)
            selected_agents = [agent_id for agent_id, _ in sorted_agents[:top_n]]

        elif strategy == "adaptive":
            # Adaptive selection based on query complexity
            query_complexity = self._estimate_query_complexity(agent_scores)

            if query_complexity == "simple":
                # Use top agent only
                best_agent = max(agent_scores.items(), key=lambda x: x[1])
                if best_agent[1] > 0.5:
                    selected_agents = [best_agent[0]]
            elif query_complexity == "complex":
                # Use multiple agents
                selected_agents = [
                    agent_id for agent_id, score in agent_scores.items() if score > 0.4
                ]
            else:  # moderate
                # Use top 2-3 agents
                sorted_agents = sorted(agent_scores.items(), key=lambda x: x[1], reverse=True)
                selected_agents = [
                    agent_id for agent_id, _ in sorted_agents[:3] if agent_scores[agent_id] > 0.3
                ]

        # Ensure at least one agent is selected
        if not selected_agents:
            # Fallback to highest confidence agent
            if agent_scores:
                best_agent = max(agent_scores.items(), key=lambda x: x[1])
                selected_agents = [best_agent[0]]
            else:
                # Fallback to customer support agent
                for agent_id, agent in self.agents.items():
                    if agent.config.specialization == AgentSpecialization.CUSTOMER_SUPPORT:
                        selected_agents = [agent_id]
                        break

        logger.info(f"Selected agents ({strategy}): {selected_agents}")
        return selected_agents

    def _estimate_query_complexity(self, agent_scores: Dict[str, float]) -> str:
        """Estimate query complexity based on agent confidence scores"""
        # Count agents with high confidence
        high_confidence_count = sum(1 for score in agent_scores.values() if score > 0.7)
        moderate_confidence_count = sum(1 for score in agent_scores.values() if score > 0.4)

        if high_confidence_count >= 2:
            return "complex"
        elif moderate_confidence_count >= 3:
            return "moderate"
        else:
            return "simple"

    async def _execute_agent_retrieval(
        self, selected_agents: List[str], query: str, context: Dict[str, Any], strategy: str
    ) -> Dict[str, RetrievalResult]:
        """Execute retrieval with selected agents"""
        agent_results = {}

        if strategy == "parallel":
            # Execute all agents in parallel
            tasks = []
            for agent_id in selected_agents:
                agent = self.agents[agent_id]
                task = agent.retrieve(query, context)
                tasks.append((agent_id, asyncio.create_task(task)))

            # Wait for all tasks
            for agent_id, task in tasks:
                try:
                    result = await task
                    agent_results[agent_id] = result
                except Exception as e:
                    logger.error(f"Error in agent {agent_id}: {e}")
                    # Create error result
                    agent_results[agent_id] = RetrievalResult(
                        agent_id=agent_id,
                        specialization=self.agents[agent_id].config.specialization,
                        query=query,
                        results=[],
                        confidence=0.0,
                        processing_time=0.0,
                        error=str(e),
                    )

        elif strategy == "sequential":
            # Execute agents sequentially, stopping if good results found
            for agent_id in selected_agents:
                agent = self.agents[agent_id]
                try:
                    result = await agent.retrieve(query, context)
                    agent_results[agent_id] = result

                    # If agent returns high confidence results, we can stop early
                    if (
                        result.confidence > 0.8
                        and len(result.results) >= 3
                        and result.results[0].get("relevance_score", 0) > 0.7
                    ):
                        logger.info(f"Early stopping with agent {agent_id}")
                        break
                except Exception as e:
                    logger.error(f"Error in agent {agent_id}: {e}")
                    continue

        else:  # adaptive
            # Mix of parallel and sequential based on agent priority
            high_priority_agents = []
            low_priority_agents = []

            for agent_id in selected_agents:
                agent = self.agents[agent_id]
                if agent.config.priority <= 2:  # High priority
                    high_priority_agents.append(agent_id)
                else:
                    low_priority_agents.append(agent_id)

            # Execute high priority agents in parallel
            high_priority_tasks = []
            for agent_id in high_priority_agents:
                agent = self.agents[agent_id]
                task = agent.retrieve(query, context)
                high_priority_tasks.append((agent_id, asyncio.create_task(task)))

            for agent_id, task in high_priority_tasks:
                try:
                    result = await task
                    agent_results[agent_id] = result
                except Exception as e:
                    logger.error(f"Error in high priority agent {agent_id}: {e}")

            # Execute low priority agents if high priority didn't yield good results
            if not self._check_sufficient_results(agent_results):
                for agent_id in low_priority_agents:
                    agent = self.agents[agent_id]
                    try:
                        result = await agent.retrieve(query, context)
                        agent_results[agent_id] = result
                    except Exception as e:
                        logger.error(f"Error in low priority agent {agent_id}: {e}")

        return agent_results

    def _check_sufficient_results(self, agent_results: Dict[str, RetrievalResult]) -> bool:
        """Check if we have sufficient high-quality results"""
        total_results = 0
        high_confidence_results = 0

        for result in agent_results.values():
            total_results += len(result.results)
            for res in result.results:
                if res.get("relevance_score", 0) > 0.7:
                    high_confidence_results += 1

        return high_confidence_results >= 3 or total_results >= 5

    async def _combine_and_rerank_results(
        self, agent_results: Dict[str, RetrievalResult]
    ) -> List[Dict[str, Any]]:
        """Combine and rerank results from multiple agents"""
        all_results = []
        result_sources = {}

        # Collect all results with source information
        for agent_id, agent_result in agent_results.items():
            for i, result in enumerate(agent_result.results):
                # Add source information
                enriched_result = result.copy()
                enriched_result["source_agent"] = agent_id
                enriched_result["agent_specialization"] = agent_result.specialization.value
                enriched_result["agent_confidence"] = agent_result.confidence

                # Create unique ID for each result
                result_id = f"{agent_id}_{i}_{hash(str(result))}"
                enriched_result["result_id"] = result_id

                all_results.append(enriched_result)
                result_sources[result_id] = {
                    "agent_id": agent_id,
                    "specialization": agent_result.specialization.value,
                }

        # Remove exact duplicates based on content hash
        unique_results = self._deduplicate_results(all_results)

        # Apply cross-encoder reranking
        if self.reranker and len(unique_results) > 1:
            # Extract query from any agent result
            query = next(iter(agent_results.values())).query
            unique_results = await self.reranker.rerank(query, unique_results)

        # Apply diversity reranking to ensure variety
        diversity_reranker = DiversityReranker()
        unique_results = diversity_reranker.rerank(unique_results)

        return unique_results

    def _deduplicate_results(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Remove duplicate results based on content"""
        seen_content = set()
        unique_results = []

        for result in results:
            content = result.get("content", "")
            content_hash = hash(content[:500])  # Hash first 500 chars

            if content_hash not in seen_content:
                seen_content.add(content_hash)
                unique_results.append(result)

        return unique_results

    def _generate_coordination_summary(
        self,
        agent_results: Dict[str, RetrievalResult],
        combined_results: List[Dict[str, Any]],
        query: str,
        start_time: datetime,
    ) -> Dict[str, Any]:
        """Generate summary of coordination process"""
        total_agents = len(agent_results)
        successful_agents = sum(1 for r in agent_results.values() if not r.error)
        total_results = len(combined_results)

        # Calculate average confidence
        confidences = [r.confidence for r in agent_results.values()]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0

        # Calculate processing times
        processing_times = [r.processing_time for r in agent_results.values()]
        total_processing_time = sum(processing_times)

        # Identify primary contributing agents
        contributing_agents = {}
        for agent_id, result in agent_results.items():
            if result.results:
                contributing_agents[agent_id] = {
                    "result_count": len(result.results),
                    "confidence": result.confidence,
                    "specialization": result.specialization.value,
                }

        return {
            "query": query,
            "total_agents_engaged": total_agents,
            "successful_agents": successful_agents,
            "agent_success_rate": successful_agents / total_agents if total_agents > 0 else 0,
            "total_results_found": total_results,
            "average_agent_confidence": avg_confidence,
            "total_processing_time": total_processing_time,
            "coordinator_processing_time": (datetime.now() - start_time).total_seconds(),
            "contributing_agents": contributing_agents,
            "primary_specializations": [
                r.specialization.value for r in agent_results.values() if r.results
            ],
            "timestamp": datetime.now().isoformat(),
            "success": True,
        }

    async def _fallback_retrieval(
        self, query: str, context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Fallback retrieval when coordination fails"""
        # Use general customer support agent
        customer_support_agent = None

        for agent_id, agent in self.agents.items():
            if agent.config.specialization == AgentSpecialization.CUSTOMER_SUPPORT:
                customer_support_agent = agent
                break

        if not customer_support_agent and self.agents:
            # Use first available agent
            customer_support_agent = next(iter(self.agents.values()))

        if customer_support_agent:
            result = await customer_support_agent.retrieve(query, context)
            return {
                "results": result.results,
                "agent_used": customer_support_agent.config.agent_id,
                "confidence": result.confidence,
            }

        # Ultimate fallback: direct search
        hybrid_search = HybridSearchStrategy(self.search_client, self.embedding_generator)
        search_results = hybrid_search.search(query, context)

        return {
            "results": search_results.get("results", []),
            "agent_used": "direct_search",
            "confidence": 0.5,
        }

    def get_coordinator_statistics(self) -> Dict[str, Any]:
        """Get coordinator performance statistics"""
        # Calculate agent statistics
        agent_stats = {}
        for agent_id, agent in self.agents.items():
            agent_stats[agent_id] = agent.get_statistics()

        # Calculate coordination success rate
        coordination_success_rate = (
            self.successful_coordinations / self.total_queries if self.total_queries > 0 else 0
        )

        # Get recent coordination history
        recent_history = self.coordination_history[-10:] if self.coordination_history else []

        return {
            "total_queries": self.total_queries,
            "successful_coordinations": self.successful_coordinations,
            "coordination_success_rate": coordination_success_rate,
            "average_response_time": self.average_response_time,
            "registered_agents": len(self.agents),
            "active_agents": sum(1 for agent in self.agents.values() if agent.config.active),
            "agent_statistics": agent_stats,
            "recent_coordinations": len(recent_history),
            "timestamp": datetime.now().isoformat(),
        }

    def update_agent_config(self, agent_id: str, updates: Dict[str, Any]) -> bool:
        """Update agent configuration"""
        if agent_id not in self.agents:
            return False

        try:
            agent = self.agents[agent_id]

            # Update config fields
            for key, value in updates.items():
                if hasattr(agent.config, key):
                    setattr(agent.config, key, value)

            # Update agent configs registry
            self.agent_configs[agent_id] = agent.config

            logger.info(f"Updated config for agent {agent_id}")
            return True

        except Exception as e:
            logger.error(f"Error updating agent config {agent_id}: {e}")
            return False

    def get_agent_recommendations(self, query: str) -> List[Dict[str, Any]]:
        """Get recommendations for which agents to use for a query"""
        recommendations = []

        for agent_id, agent in self.agents.items():
            if not agent.config.active:
                continue

            confidence, analysis = agent.analyze_query(query)

            recommendation = {
                "agent_id": agent_id,
                "specialization": agent.config.specialization.value,
                "confidence": confidence,
                "priority": agent.config.priority,
                "description": agent.config.description,
                "recommended": confidence >= agent.config.confidence_threshold,
                "analysis": analysis,
                "max_results": agent.config.max_results,
            }

            recommendations.append(recommendation)

        # Sort by confidence and priority
        recommendations.sort(key=lambda x: (x["confidence"], -x["priority"]), reverse=True)

        return recommendations

    def shutdown(self):
        """Shutdown coordinator and clean up resources"""
        self.executor.shutdown(wait=True)
        logger.info("MultiAgentRetrievalCoordinator shutdown complete")
