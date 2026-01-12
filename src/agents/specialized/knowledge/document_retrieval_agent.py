# Document retrieval agent
"""
Document Retrieval Agent - Specialized in retrieving banking documents and content.
"""
from collections import defaultdict
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta, timezone
from enum import Enum
import hashlib
import json
import re
from pathlib import Path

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


class DocumentType(Enum):
    """Document types for banking."""

    POLICY = "policy"
    PROCEDURE = "procedure"
    FORM = "form"
    AGREEMENT = "agreement"
    DISCLOSURE = "disclosure"
    REGULATION = "regulation"
    GUIDE = "guide"
    TEMPLATE = "template"
    REPORT = "report"
    MANUAL = "manual"


class DocumentCategory(Enum):
    """Document categories."""

    ACCOUNT_MANAGEMENT = "account_management"
    LOANS_CREDIT = "loans_credit"
    INVESTMENTS = "investments"
    TRANSACTIONS = "transactions"
    COMPLIANCE = "compliance"
    SECURITY = "security"
    CUSTOMER_SERVICE = "customer_service"
    PRODUCT_INFO = "product_info"
    FRAUD_PREVENTION = "fraud_prevention"
    OPERATIONS = "operations"


class DocumentMetadata(BaseModel):
    """Document metadata model."""

    document_id: str
    title: str
    document_type: DocumentType
    category: DocumentCategory
    version: str = "1.0"
    effective_date: datetime
    expiration_date: Optional[datetime] = None
    department: str = "general"
    author: str = "system"
    tags: List[str] = []
    language: str = "en"
    pages: int = 1
    file_format: str = "pdf"
    file_size: int = 0
    access_level: str = "public"  # public, internal, confidential, restricted
    last_accessed: Optional[datetime] = None
    last_modified: datetime = datetime.now(timezone.utc)
    checksum: Optional[str] = None


class DocumentChunk(BaseModel):
    """Document chunk for vector storage."""

    chunk_id: str
    document_id: str
    content: str
    chunk_index: int
    chunk_count: int
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    metadata: Dict[str, Any] = {}
    embedding: Optional[List[float]] = None
    created_at: datetime = datetime.now(timezone.utc)


class DocumentAccessLog(BaseModel):
    """Document access log entry."""

    log_id: str
    document_id: str
    user_id: str
    access_type: str  # view, download, search, update
    timestamp: datetime = datetime.now(timezone.utc)
    query: Optional[str] = None
    access_duration: Optional[float] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None


class DocumentRetrievalAgent(RAGAgent):
    """
    Document Retrieval Agent for banking document management and retrieval.

    Responsibilities:
    - Document ingestion and processing
    - Vector embedding generation
    - Semantic search and retrieval
    - Document version management
    - Access control and auditing
    - Document lifecycle management
    """

    def __init__(
        self,
        agent_id: str = "document_retrieval_001",
        name: str = "Document Retrieval System",
        description: str = "Manages and retrieves banking documents using semantic search",
        **kwargs,
    ):
        """
        Initialize Document Retrieval Agent.

        Args:
            agent_id: Agent identifier
            name: Agent name
            description: Agent description
        """
        # Configure RAG for document retrieval
        rag_config = RAGConfig(
            retrieval_top_k=8,
            similarity_threshold=0.7,
            max_context_length=5000,
            include_sources=True,
            rerank_results=True,
            hybrid_search=True,
            use_citations=True,
        )

        super().__init__(
            agent_id=agent_id,
            agent_type=AgentType.DOCUMENT_RETRIEVAL,
            name=name,
            description=description,
            capabilities=[AgentCapability.DATA_RETRIEVAL, AgentCapability.VALIDATION],
            rag_config=rag_config,
            knowledge_base_name="banking_documents",
            **kwargs,
        )

        # Document storage
        self.documents: Dict[str, DocumentMetadata] = {}
        self.document_chunks: Dict[str, List[DocumentChunk]] = defaultdict(list)
        self.document_content: Dict[str, str] = {}

        # Access logging
        self.access_logs: List[DocumentAccessLog] = []

        # Index management
        self.document_index: Dict[str, List[str]] = defaultdict(list)  # tag -> document_ids

        # Chunking configuration
        self.chunking_config = {
            "max_chunk_size": 1000,
            "min_chunk_size": 200,
            "overlap_size": 100,
            "separators": ["\n\n", "\n", ". ", "? ", "! ", "; ", ": ", ", "],
        }

        # Initialize with sample documents
        self._initialize_sample_documents()

    def _initialize_sample_documents(self):
        """Initialize with sample banking documents."""
        sample_documents = [
            {
                "document_id": "DOC001",
                "title": "Account Opening Policy",
                "document_type": DocumentType.POLICY,
                "category": DocumentCategory.ACCOUNT_MANAGEMENT,
                "effective_date": datetime(2024, 1, 1),
                "content": """
                Account Opening Policy
                Version 3.2
                Effective Date: January 1, 2024
                
                1. Purpose
                This policy establishes the requirements and procedures for opening new customer accounts at VectraBank.
                
                2. Customer Identification Requirements
                2.1 All new customers must provide valid government-issued photo identification.
                2.2 Acceptable forms of ID include:
                    - Passport
                    - Driver's License
                    - National ID Card
                2.3 Non-resident customers must provide additional documentation as per regulatory requirements.
                
                3. Minimum Age Requirement
                3.1 Primary account holders must be at least 18 years old.
                3.2 Minors may open accounts with a parent or legal guardian as joint account holder.
                
                4. Initial Deposit Requirements
                4.1 Checking accounts require minimum initial deposit of $25.
                4.2 Savings accounts require minimum initial deposit of $100.
                4.3 Business accounts require minimum initial deposit of $500.
                
                5. Risk Assessment
                5.1 All new accounts undergo risk assessment based on customer profile.
                5.2 Enhanced Due Diligence required for high-risk customers.
                
                6. Documentation Requirements
                6.1 Completed account application form.
                6.2 Proof of address (utility bill, lease agreement).
                6.3 Tax Identification Number or Social Security Number.
                
                7. Approval Process
                7.1 Standard accounts: Automated approval within 24 hours.
                7.2 High-risk accounts: Manual review by compliance officer.
                
                8. Record Keeping
                8.1 All account opening documents retained for 7 years.
                8.2 Digital copies stored in secure document management system.
                """,
            },
            {
                "document_id": "DOC002",
                "title": "Fund Transfer Procedures",
                "document_type": DocumentType.PROCEDURE,
                "category": DocumentCategory.TRANSACTIONS,
                "effective_date": datetime(2024, 2, 1),
                "content": """
                Fund Transfer Procedures
                Version 2.1
                Effective Date: February 1, 2024
                
                1. Overview
                This document outlines procedures for processing fund transfers between accounts.
                
                2. Types of Transfers
                2.1 Internal Transfers (between VectraBank accounts)
                    - Instant processing
                    - No fees
                    - Available 24/7
                
                2.2 Domestic Wire Transfers
                    - Processing time: Same day if before 2 PM EST
                    - Fee: $25 per transfer
                    - Cut-off time: 2 PM EST
                
                2.3 International Wire Transfers
                    - Processing time: 1-2 business days
                    - Fee: $45 per transfer
                    - Additional intermediary bank fees may apply
                
                2.4 ACH Transfers
                    - Processing time: 1-2 business days
                    - Fee: Free for standard transfers
                    - Same-day ACH: $25 fee
                
                3. Transfer Limits
                3.1 Daily Limits:
                    - Online transfers: $10,000
                    - Mobile app: $5,000
                    - In-branch: No limit (with proper verification)
                
                3.2 Monthly Limits:
                    - Total transfers: $50,000
                    - International transfers: $25,000
                
                4. Security Measures
                4.1 Two-factor authentication required for all online transfers over $1,000.
                4.2 Suspicious pattern detection automatically flags transfers for review.
                4.3 Confirmation calls required for transfers over $10,000.
                
                5. Error Resolution
                5.1 Transfer errors must be reported within 60 days.
                5.2 Investigation completed within 10 business days.
                5.3 Provisional credit provided within 1 business day for unauthorized transfers.
                
                6. Compliance Requirements
                6.1 All transfers over $10,000 reported to FinCEN.
                6.2 OFAC screening for all international transfers.
                6.3 Record retention: 5 years for all transfer documentation.
                """,
            },
            {
                "document_id": "DOC003",
                "title": "Privacy Policy Disclosure",
                "document_type": DocumentType.DISCLOSURE,
                "category": DocumentCategory.COMPLIANCE,
                "effective_date": datetime(2024, 1, 15),
                "content": """
                Privacy Policy Disclosure
                Version 4.0
                Effective Date: January 15, 2024
                
                1. Information We Collect
                1.1 Personal Information
                    - Name, address, phone number, email
                    - Social Security Number, date of birth
                    - Government-issued identification
                
                1.2 Financial Information
                    - Account balances and transaction history
                    - Credit history and credit scores
                    - Investment portfolio information
                
                1.3 Technical Information
                    - IP address, device information
                    - Browser type and version
                    - Cookies and tracking technologies
                
                2. How We Use Information
                2.1 To provide banking services and process transactions.
                2.2 To verify identity and prevent fraud.
                2.3 To comply with legal and regulatory requirements.
                2.4 To improve our services and customer experience.
                
                3. Information Sharing
                3.1 We do not sell customer information to third parties.
                3.2 We share information with:
                    - Service providers under strict confidentiality agreements
                    - Regulatory authorities as required by law
                    - Credit bureaus for credit reporting
                
                4. Data Security
                4.1 Encryption of data in transit and at rest.
                4.2 Multi-factor authentication for account access.
                4.3 Regular security audits and penetration testing.
                4.4 Employee training on data protection.
                
                5. Customer Rights
                5.1 Right to access personal information.
                5.2 Right to correct inaccurate information.
                5.3 Right to request deletion of information (subject to legal requirements).
                5.4 Right to opt-out of marketing communications.
                
                6. Retention Period
                6.1 Account information: 7 years after account closure.
                6.2 Transaction records: 7 years.
                6.3 Marketing preferences: Until opted out.
                
                7. Contact Information
                7.1 Privacy Officer: privacy@vectrabank.com
                7.2 Phone: 1-800-VECTRA-PRIVACY
                7.3 Address: VectraBank Privacy Office, 123 Security Lane, New York, NY 10001
                """,
            },
        ]

        for doc_data in sample_documents:
            self._ingest_document(doc_data)

    def _ingest_document(self, document_data: Dict[str, Any]):
        """Ingest a document into the system."""
        doc_id = document_data["document_id"]

        # Create metadata
        metadata = DocumentMetadata(
            document_id=doc_id,
            title=document_data["title"],
            document_type=document_data["document_type"],
            category=document_data["category"],
            effective_date=document_data["effective_date"],
            author="system",
            pages=self._estimate_page_count(document_data["content"]),
            file_size=len(document_data["content"].encode("utf-8")),
            checksum=self._calculate_checksum(document_data["content"]),
        )

        # Store document
        self.documents[doc_id] = metadata
        self.document_content[doc_id] = document_data["content"]

        # Index document
        self._index_document(doc_id, metadata)

        # Create chunks
        chunks = self._create_document_chunks(doc_id, document_data["content"])
        self.document_chunks[doc_id] = chunks

        logger.info(f"Ingested document: {doc_id} - {document_data['title']}")

    def _estimate_page_count(self, content: str) -> int:
        """Estimate page count based on content length."""
        # Rough estimate: 500 words per page
        word_count = len(content.split())
        return max(1, word_count // 500)

    def _calculate_checksum(self, content: str) -> str:
        """Calculate checksum for document content."""
        return hashlib.md5(content.encode("utf-8")).hexdigest()

    def _index_document(self, doc_id: str, metadata: DocumentMetadata):
        """Index document for search."""
        # Index by document type
        self.document_index[f"type:{metadata.document_type.value}"].append(doc_id)

        # Index by category
        self.document_index[f"category:{metadata.category.value}"].append(doc_id)

        # Index by tags
        for tag in metadata.tags:
            self.document_index[f"tag:{tag}"].append(doc_id)

        # Index by department
        self.document_index[f"dept:{metadata.department}"].append(doc_id)

    def _create_document_chunks(self, doc_id: str, content: str) -> List[DocumentChunk]:
        """Create document chunks for vector storage."""
        chunks = []
        current_chunk = ""
        chunk_index = 0

        # Simple paragraph-based chunking
        paragraphs = content.split("\n\n")

        for i, paragraph in enumerate(paragraphs):
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            # If paragraph is very long, split by sentences
            if len(paragraph) > self.chunking_config["max_chunk_size"]:
                sentences = re.split(r"(?<=[.!?])\s+", paragraph)
                for sentence in sentences:
                    if len(current_chunk) + len(sentence) > self.chunking_config["max_chunk_size"]:
                        if current_chunk:
                            chunk = self._create_chunk_object(
                                doc_id, current_chunk, chunk_index, len(paragraphs)
                            )
                            chunks.append(chunk)
                            chunk_index += 1
                            current_chunk = sentence
                        else:
                            current_chunk = sentence
                    else:
                        current_chunk += " " + sentence if current_chunk else sentence
            else:
                # Check if adding this paragraph would exceed max chunk size
                if (
                    len(current_chunk) + len(paragraph) > self.chunking_config["max_chunk_size"]
                    and current_chunk
                ):
                    chunk = self._create_chunk_object(
                        doc_id, current_chunk, chunk_index, len(paragraphs)
                    )
                    chunks.append(chunk)
                    chunk_index += 1
                    current_chunk = paragraph
                else:
                    current_chunk += "\n\n" + paragraph if current_chunk else paragraph

        # Add the last chunk if there's any content
        if current_chunk:
            chunk = self._create_chunk_object(doc_id, current_chunk, chunk_index, len(paragraphs))
            chunks.append(chunk)

        return chunks

    def _create_chunk_object(
        self, doc_id: str, content: str, chunk_index: int, total_paragraphs: int
    ) -> DocumentChunk:
        """Create a DocumentChunk object."""
        chunk_id = f"{doc_id}_chunk_{chunk_index:03d}"

        # Extract section title if present
        section_title = None
        lines = content.strip().split("\n")
        if lines and len(lines[0]) < 100:  # Likely a title if short
            section_title = lines[0]

        return DocumentChunk(
            chunk_id=chunk_id,
            document_id=doc_id,
            content=content,
            chunk_index=chunk_index,
            chunk_count=total_paragraphs,
            section_title=section_title,
            metadata={
                "word_count": len(content.split()),
                "char_count": len(content),
                "created_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    async def log_access(
        self,
        document_id: str,
        user_id: str,
        access_type: str,
        query: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
    ):
        """Log document access."""
        log_entry = DocumentAccessLog(
            log_id=f"LOG{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}_{hashlib.md5(f'{document_id}{user_id}'.encode()).hexdigest()[:8]}",
            document_id=document_id,
            user_id=user_id,
            access_type=access_type,
            query=query,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        self.access_logs.append(log_entry)

        # Update last accessed timestamp in document metadata
        if document_id in self.documents:
            self.documents[document_id].last_accessed = datetime.now(timezone.utc)

        # Keep only last 1000 logs to manage memory
        if len(self.access_logs) > 1000:
            self.access_logs = self.access_logs[-1000:]

    async def search_documents(
        self,
        query: str,
        document_type: Optional[DocumentType] = None,
        category: Optional[DocumentCategory] = None,
        department: Optional[str] = None,
        tags: Optional[List[str]] = None,
        access_level: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Search documents using multiple criteria.

        Args:
            query: Search query
            document_type: Filter by document type
            category: Filter by category
            department: Filter by department
            tags: Filter by tags
            access_level: Filter by access level
            limit: Maximum results

        Returns:
            List of matching documents
        """
        # Start with all document IDs
        candidate_ids = set(self.documents.keys())

        # Apply filters
        if document_type:
            type_key = f"type:{document_type.value}"
            filtered_ids = set(self.document_index.get(type_key, []))
            candidate_ids = candidate_ids.intersection(filtered_ids)

        if category:
            category_key = f"category:{category.value}"
            filtered_ids = set(self.document_index.get(category_key, []))
            candidate_ids = candidate_ids.intersection(filtered_ids)

        if department:
            dept_key = f"dept:{department}"
            filtered_ids = set(self.document_index.get(dept_key, []))
            candidate_ids = candidate_ids.intersection(filtered_ids)

        if tags:
            for tag in tags:
                tag_key = f"tag:{tag}"
                filtered_ids = set(self.document_index.get(tag_key, []))
                candidate_ids = candidate_ids.intersection(filtered_ids)

        if access_level:
            # Filter by access level in metadata
            filtered_ids = {
                doc_id
                for doc_id in candidate_ids
                if self.documents[doc_id].access_level == access_level
            }
            candidate_ids = candidate_ids.intersection(filtered_ids)

        # Score documents based on query match
        scored_documents = []
        for doc_id in candidate_ids:
            document = self.documents[doc_id]
            content = self.document_content.get(doc_id, "")

            # Calculate relevance score
            score = self._calculate_relevance_score(query, document, content)

            if score > 0.1:  # Minimum relevance threshold
                scored_documents.append(
                    {
                        "document": document,
                        "score": score,
                        "snippet": self._extract_snippet(query, content),
                    }
                )

        # Sort by score
        scored_documents.sort(key=lambda x: x["score"], reverse=True)

        # Format results
        results = []
        for item in scored_documents[:limit]:
            doc = item["document"]
            results.append(
                {
                    "document_id": doc.document_id,
                    "title": doc.title,
                    "document_type": doc.document_type.value,
                    "category": doc.category.value,
                    "version": doc.version,
                    "effective_date": doc.effective_date.isoformat(),
                    "relevance_score": item["score"],
                    "snippet": item["snippet"],
                    "access_level": doc.access_level,
                    "last_modified": doc.last_modified.isoformat(),
                    "pages": doc.pages,
                }
            )

        return results

    def _calculate_relevance_score(
        self, query: str, document: DocumentMetadata, content: str
    ) -> float:
        """Calculate relevance score for document."""
        query_lower = query.lower()
        content_lower = content.lower()

        # Initialize score
        score = 0.0

        # Title match (highest weight)
        if query_lower in document.title.lower():
            score += 0.5

        # Category match
        if query_lower in document.category.value.lower():
            score += 0.3

        # Content match
        query_words = set(query_lower.split())
        content_words = set(content_lower.split())

        if query_words and content_words:
            # Jaccard similarity
            intersection = len(query_words.intersection(content_words))
            union = len(query_words.union(content_words))
            if union > 0:
                score += intersection / union

        # Tag match
        for tag in document.tags:
            if query_lower in tag.lower():
                score += 0.2

        # Recency bonus (newer documents slightly favored)
        days_since_update = (datetime.now(timezone.utc) - document.last_modified).days
        if days_since_update < 30:
            score += 0.1
        elif days_since_update < 90:
            score += 0.05

        return min(score, 1.0)

    def _extract_snippet(self, query: str, content: str, snippet_length: int = 200) -> str:
        """Extract a relevant snippet from content."""
        query_lower = query.lower()
        content_lower = content.lower()

        # Find the first occurrence of any query word
        for word in query_lower.split():
            if word in content_lower:
                idx = content_lower.find(word)
                start = max(0, idx - snippet_length // 2)
                end = min(len(content), start + snippet_length)

                snippet = content[start:end]
                if start > 0:
                    snippet = "..." + snippet
                if end < len(content):
                    snippet = snippet + "..."

                return snippet

        # If no query word found, return beginning of content
        return content[:snippet_length] + "..." if len(content) > snippet_length else content

    async def get_document_chunks(
        self, document_id: str, query: Optional[str] = None, limit: int = 5
    ) -> List[DocumentChunk]:
        """
        Get document chunks, optionally filtered by query relevance.

        Args:
            document_id: Document identifier
            query: Optional query for filtering chunks
            limit: Maximum number of chunks

        Returns:
            List of document chunks
        """
        if document_id not in self.document_chunks:
            return []

        chunks = self.document_chunks[document_id]

        if query:
            # Score chunks based on query relevance
            scored_chunks = []
            for chunk in chunks:
                score = self._calculate_chunk_relevance(query, chunk.content)
                if score > 0.1:
                    scored_chunks.append((chunk, score))

            # Sort by score
            scored_chunks.sort(key=lambda x: x[1], reverse=True)

            # Return top chunks
            return [chunk for chunk, _ in scored_chunks[:limit]]
        else:
            # Return first N chunks
            return chunks[:limit]

    def _calculate_chunk_relevance(self, query: str, chunk_content: str) -> float:
        """Calculate relevance score for a chunk."""
        query_lower = query.lower()
        content_lower = chunk_content.lower()

        query_words = set(query_lower.split())
        content_words = set(content_lower.split())

        if not query_words or not content_words:
            return 0.0

        # Jaccard similarity
        intersection = len(query_words.intersection(content_words))
        union = len(query_words.union(content_words))

        return intersection / union if union > 0 else 0.0

    async def _perform_retrieval(
        self, query: str, context: Optional[AgentContext]
    ) -> List[RetrievalResult]:
        """
        Perform document retrieval for RAG.

        Args:
            query: Search query
            context: Agent context

        Returns:
            List of retrieval results
        """
        # Search for relevant documents
        search_results = await self.search_documents(query, limit=self.rag_config.retrieval_top_k)

        # Convert to RetrievalResult format
        results = []
        for doc_result in search_results:
            # Get relevant chunks for this document
            chunks = await self.get_document_chunks(doc_result["document_id"], query, limit=2)

            for chunk in chunks:
                result = RetrievalResult(
                    document_id=doc_result["document_id"],
                    content=chunk.content,
                    relevance_score=doc_result["relevance_score"] * 0.8,  # Adjust weight
                    metadata={
                        "title": doc_result["title"],
                        "document_type": doc_result["document_type"],
                        "category": doc_result["category"],
                        "version": doc_result["version"],
                        "effective_date": doc_result["effective_date"],
                        "access_level": doc_result["access_level"],
                    },
                    source=f"Document: {doc_result['title']}",
                    chunk_index=chunk.chunk_index,
                )
                results.append(result)

        return results

    async def add_document(
        self,
        title: str,
        content: str,
        document_type: DocumentType,
        category: DocumentCategory,
        version: str = "1.0",
        effective_date: Optional[datetime] = None,
        expiration_date: Optional[datetime] = None,
        department: str = "general",
        author: str = "system",
        tags: Optional[List[str]] = None,
        access_level: str = "public",
    ) -> Dict[str, Any]:
        """
        Add a new document to the system.

        Args:
            title: Document title
            content: Document content
            document_type: Type of document
            category: Document category
            version: Document version
            effective_date: Effective date
            expiration_date: Expiration date
            department: Department responsible
            author: Document author
            tags: Document tags
            access_level: Access level

        Returns:
            Document creation result
        """
        # Generate document ID
        doc_id = f"DOC{datetime.now(timezone.utc).strftime('%Y%m%d')}_{len(self.documents) + 1:04d}"

        # Prepare document data
        document_data = {
            "document_id": doc_id,
            "title": title,
            "content": content,
            "document_type": document_type,
            "category": category,
            "effective_date": effective_date or datetime.now(timezone.utc),
            "expiration_date": expiration_date,
            "department": department,
            "author": author,
            "tags": tags or [],
            "access_level": access_level,
        }

        # Ingest document
        self._ingest_document(document_data)

        logger.info(f"Added new document: {doc_id} - {title}")

        return {
            "success": True,
            "document_id": doc_id,
            "title": title,
            "chunks_created": len(self.document_chunks[doc_id]),
            "ingestion_time": datetime.now(timezone.utc).isoformat(),
        }

    async def update_document(
        self,
        document_id: str,
        content: Optional[str] = None,
        version: Optional[str] = None,
        effective_date: Optional[datetime] = None,
        expiration_date: Optional[datetime] = None,
        tags: Optional[List[str]] = None,
        access_level: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Update an existing document.

        Args:
            document_id: Document identifier
            content: New content (if updating)
            version: New version
            effective_date: New effective date
            expiration_date: New expiration date
            tags: New tags
            access_level: New access level

        Returns:
            Update result
        """
        if document_id not in self.documents:
            return {"success": False, "error": "Document not found"}

        document = self.documents[document_id]

        # Update metadata
        if version:
            document.version = version

        if effective_date:
            document.effective_date = effective_date

        if expiration_date:
            document.expiration_date = expiration_date

        if tags is not None:
            document.tags = tags

        if access_level:
            document.access_level = access_level

        document.last_modified = datetime.now(timezone.utc)

        # Update content if provided
        if content:
            self.document_content[document_id] = content
            document.checksum = self._calculate_checksum(content)
            document.pages = self._estimate_page_count(content)
            document.file_size = len(content.encode("utf-8"))

            # Update chunks
            chunks = self._create_document_chunks(document_id, content)
            self.document_chunks[document_id] = chunks

        # Reindex document
        self._reindex_document(document_id, document)

        logger.info(f"Updated document: {document_id}")

        return {
            "success": True,
            "document_id": document_id,
            "version": document.version,
            "last_modified": document.last_modified.isoformat(),
            "chunks_updated": len(self.document_chunks[document_id]) if content else 0,
        }

    def _reindex_document(self, doc_id: str, metadata: DocumentMetadata):
        """Reindex document after update."""
        # Remove old indexes
        for key in list(self.document_index.keys()):
            if doc_id in self.document_index[key]:
                self.document_index[key].remove(doc_id)
                if not self.document_index[key]:  # Remove empty lists
                    del self.document_index[key]

        # Add new indexes
        self._index_document(doc_id, metadata)

    async def get_document_stats(self) -> Dict[str, Any]:
        """Get document statistics."""
        total_documents = len(self.documents)
        total_chunks = sum(len(chunks) for chunks in self.document_chunks.values())

        # Count by document type
        type_counts = defaultdict(int)
        for doc in self.documents.values():
            type_counts[doc.document_type.value] += 1

        # Count by category
        category_counts = defaultdict(int)
        for doc in self.documents.values():
            category_counts[doc.category.value] += 1

        # Count by access level
        access_counts = defaultdict(int)
        for doc in self.documents.values():
            access_counts[doc.access_level] += 1

        # Calculate average chunks per document
        avg_chunks = total_chunks / total_documents if total_documents > 0 else 0

        # Recent accesses (last 30 days)
        thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
        recent_accesses = sum(1 for log in self.access_logs if log.timestamp > thirty_days_ago)

        return {
            "total_documents": total_documents,
            "total_chunks": total_chunks,
            "average_chunks_per_document": round(avg_chunks, 2),
            "document_type_distribution": dict(type_counts),
            "category_distribution": dict(category_counts),
            "access_level_distribution": dict(access_counts),
            "recent_accesses_30d": recent_accesses,
            "index_size": len(self.document_index),
            "storage_estimate_mb": round(total_chunks * 0.001, 2),  # Rough estimate
        }

    async def process(self, message: AgentMessage) -> AgentResponse:
        """
        Process document retrieval requests.

        Args:
            message: AgentMessage with document request

        Returns:
            AgentResponse with document results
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

            if action == "search_documents":
                query = content.get("query")

                if not query:
                    return AgentResponse(
                        success=False,
                        error="query is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse optional filters
                document_type = None
                if "document_type" in content:
                    try:
                        document_type = DocumentType(content["document_type"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid document type: {content['document_type']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                category = None
                if "category" in content:
                    try:
                        category = DocumentCategory(content["category"])
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error=f"Invalid category: {content['category']}",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                department = content.get("department")
                tags = content.get("tags", [])
                access_level = content.get("access_level")
                limit = content.get("limit", 10)

                # Log access
                user_id = message.context.user_id if message.context else "unknown"
                await self.log_access(
                    document_id="search", user_id=user_id, access_type="search", query=query
                )

                # Perform search
                results = await self.search_documents(
                    query, document_type, category, department, tags, access_level, limit
                )

                result = {
                    "success": True,
                    "results": results,
                    "count": len(results),
                    "query": query,
                }

            elif action == "get_document":
                document_id = content.get("document_id")

                if not document_id:
                    return AgentResponse(
                        success=False,
                        error="document_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                if document_id not in self.documents:
                    result = {"success": False, "error": "Document not found"}
                else:
                    document = self.documents[document_id]
                    content_text = self.document_content.get(document_id, "")

                    # Log access
                    user_id = message.context.user_id if message.context else "unknown"
                    await self.log_access(
                        document_id=document_id, user_id=user_id, access_type="view"
                    )

                    result = {
                        "success": True,
                        "document_id": document_id,
                        "title": document.title,
                        "content": content_text,
                        "metadata": {
                            "document_type": document.document_type.value,
                            "category": document.category.value,
                            "version": document.version,
                            "effective_date": document.effective_date.isoformat(),
                            "expiration_date": (
                                document.expiration_date.isoformat()
                                if document.expiration_date
                                else None
                            ),
                            "department": document.department,
                            "author": document.author,
                            "tags": document.tags,
                            "language": document.language,
                            "pages": document.pages,
                            "access_level": document.access_level,
                            "last_accessed": (
                                document.last_accessed.isoformat()
                                if document.last_accessed
                                else None
                            ),
                            "last_modified": document.last_modified.isoformat(),
                            "checksum": document.checksum,
                        },
                    }

            elif action == "add_document":
                required_fields = ["title", "content", "document_type", "category"]
                missing_fields = [f for f in required_fields if f not in content]

                if missing_fields:
                    return AgentResponse(
                        success=False,
                        error=f"Missing required fields: {', '.join(missing_fields)}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse document type
                try:
                    document_type = DocumentType(content["document_type"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid document type: {content['document_type']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse category
                try:
                    category = DocumentCategory(content["category"])
                except ValueError:
                    return AgentResponse(
                        success=False,
                        error=f"Invalid category: {content['category']}",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse dates
                effective_date = None
                if "effective_date" in content:
                    try:
                        effective_date = datetime.fromisoformat(
                            content["effective_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid effective_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                expiration_date = None
                if "expiration_date" in content and content["expiration_date"]:
                    try:
                        expiration_date = datetime.fromisoformat(
                            content["expiration_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid expiration_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.add_document(
                    title=content["title"],
                    content=content["content"],
                    document_type=document_type,
                    category=category,
                    version=content.get("version", "1.0"),
                    effective_date=effective_date,
                    expiration_date=expiration_date,
                    department=content.get("department", "general"),
                    author=content.get("author", "system"),
                    tags=content.get("tags"),
                    access_level=content.get("access_level", "public"),
                )

            elif action == "update_document":
                document_id = content.get("document_id")

                if not document_id:
                    return AgentResponse(
                        success=False,
                        error="document_id is required",
                        agent_id=self.agent_id,
                        execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                    )

                # Parse expiration date if provided
                expiration_date = None
                if "expiration_date" in content and content["expiration_date"]:
                    try:
                        expiration_date = datetime.fromisoformat(
                            content["expiration_date"].replace("Z", "+00:00")
                        )
                    except ValueError:
                        return AgentResponse(
                            success=False,
                            error="Invalid expiration_date format",
                            agent_id=self.agent_id,
                            execution_time=(datetime.now(timezone.utc) - start_time).total_seconds(),
                        )

                result = await self.update_document(
                    document_id=document_id,
                    content=content.get("content"),
                    version=content.get("version"),
                    effective_date=content.get("effective_date"),
                    expiration_date=expiration_date,
                    tags=content.get("tags"),
                    access_level=content.get("access_level"),
                )

            elif action == "get_stats":
                result = await self.get_document_stats()

            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}. Supported actions: search_documents, get_document, add_document, update_document, get_stats",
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
                    next_actions=["retry", "contact_document_admin"],
                )

        except Exception as e:
            return await self.handle_error(e, message)
