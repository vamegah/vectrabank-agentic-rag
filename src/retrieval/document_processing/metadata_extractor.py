# Metadata extractor
"""
Metadata extraction for banking documents.
Extracts structured information, PII detection, and document classification.
"""

from importlib import metadata
import re
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
import hashlib
from enum import Enum
import logging
import pdfplumber
from langchain.document_loaders import PyPDFLoader, Docx2txtLoader

logger = logging.getLogger(__name__)


class DocumentType(Enum):
    """Banking document types"""

    TERMS_CONDITIONS = "terms_conditions"
    PRIVACY_POLICY = "privacy_policy"
    ACCOUNT_AGREEMENT = "account_agreement"
    LOAN_AGREEMENT = "loan_agreement"
    FEE_SCHEDULE = "fee_schedule"
    DISCLOSURE = "disclosure"
    STATEMENT = "statement"
    REGULATORY = "regulatory"
    PRODUCT_CATALOG = "product_catalog"
    FAQ = "faq"
    UNKNOWN = "unknown"


@dataclass
class BankingDocumentMetadata:
    """Comprehensive metadata for banking documents"""

    # Basic metadata
    document_id: str
    document_type: DocumentType
    source_path: str
    file_name: str
    file_size: int
    file_extension: str
    created_date: datetime
    modified_date: datetime

    # Content metadata
    title: Optional[str] = None
    author: Optional[str] = None
    page_count: int = 0
    word_count: int = 0
    language: str = "en"

    # Banking-specific metadata
    product_type: Optional[str] = None  # checking, savings, loan, credit_card
    region: Optional[str] = None  # US, EU, APAC
    jurisdiction: Optional[str] = None  # Regulatory jurisdiction
    effective_date: Optional[datetime] = None
    expiration_date: Optional[datetime] = None
    version: Optional[str] = None

    # Security metadata
    contains_pii: bool = False
    pii_types: List[str] = field(default_factory=list)
    confidentiality_level: str = "public"  # public, internal, confidential

    # Processing metadata
    processing_date: datetime = field(default_factory=datetime.now)
    chunk_count: int = 0
    embedding_model: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, datetime):
                result[key] = value.isoformat()
            elif isinstance(value, Enum):
                result[key] = value.value
            elif isinstance(value, list):
                result[key] = value
            else:
                result[key] = value
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BankingDocumentMetadata":
        """Create from dictionary"""
        # Convert string dates back to datetime
        date_fields = [
            "created_date",
            "modified_date",
            "effective_date",
            "expiration_date",
            "processing_date",
        ]

        for field in date_fields:
            if field in data and data[field]:
                data[field] = datetime.fromisoformat(data[field])

        # Convert document_type string to Enum
        if "document_type" in data:
            data["document_type"] = DocumentType(data["document_type"])

        return cls(**data)


class MetadataExtractor:
    """Extracts metadata from banking documents"""

    def __init__(self):
        self.document_type_patterns = {
            DocumentType.TERMS_CONDITIONS: [
                r"(?i)terms\s+and\s+conditions",
                r"(?i)T&C",
                r"(?i)terms\s+of\s+use",
                r"(?i)user\s+agreement",
            ],
            DocumentType.PRIVACY_POLICY: [
                r"(?i)privacy\s+policy",
                r"(?i)data\s+protection",
                r"(?i)personal\s+information",
            ],
            DocumentType.ACCOUNT_AGREEMENT: [
                r"(?i)account\s+agreement",
                r"(?i)deposit\s+agreement",
                r"(?i)banking\s+services\s+agreement",
            ],
            DocumentType.LOAN_AGREEMENT: [
                r"(?i)loan\s+agreement",
                r"(?i)credit\s+agreement",
                r"(?i)mortgage\s+agreement",
            ],
            DocumentType.FEE_SCHEDULE: [
                r"(?i)fee\s+schedule",
                r"(?i)charges\s+and\s+fees",
                r"(?i)pricing\s+guide",
            ],
            DocumentType.DISCLOSURE: [
                r"(?i)disclosure",
                r"(?i)important\s+information",
                r"(?i)regulatory\s+notice",
            ],
            DocumentType.STATEMENT: [
                r"(?i)account\s+statement",
                r"(?i)monthly\s+statement",
                r"(?i)transaction\s+history",
            ],
        }

        self.pii_patterns = {
            "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
            "phone": r"\b(\+\d{1,2}\s?)?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}\b",
            "ssn": r"\b\d{3}[-]?\d{2}[-]?\d{4}\b",
            "account_number": r"\b\d{10,20}\b",
            "credit_card": r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b",
            "routing_number": r"\b\d{9}\b",
        }

        self.region_keywords = {
            "US": ["united states", "usa", "federal reserve", "fdic"],
            "EU": ["european union", "eu", "ecb", "gdpr"],
            "UK": ["united kingdom", "uk", "fca", "bank of england"],
            "APAC": ["asia pacific", "apac", "singapore", "hong kong"],
        }

    def extract_from_file(self, file_path: str) -> BankingDocumentMetadata:
        """Extract metadata from a file"""
        import os

        file_stats = os.stat(file_path)
        file_name = os.path.basename(file_path)
        file_extension = os.path.splitext(file_name)[1].lower()

        # Generate document ID
        doc_id = hashlib.sha256(f"{file_path}{file_stats.st_mtime}".encode()).hexdigest()[:16]

        # Basic metadata
        metadata = BankingDocumentMetadata(
            document_id=doc_id,
            document_type=DocumentType.UNKNOWN,
            source_path=file_path,
            file_name=file_name,
            file_size=file_stats.st_size,
            file_extension=file_extension,
            created_date=datetime.fromtimestamp(file_stats.st_ctime),
            modified_date=datetime.fromtimestamp(file_stats.st_mtime),
        )

        # Extract content-based metadata
        try:
            content = self._extract_text(file_path, file_extension)

            # Update metadata with content analysis
            metadata.word_count = len(content.split())
            metadata.title = self._extract_title(content, file_name)
            metadata.document_type = self._classify_document(content)
            metadata.contains_pii = self._detect_pii(content)
            metadata.pii_types = self._identify_pii_types(content)
            metadata.region = self._identify_region(content)
            metadata.product_type = self._identify_product_type(content)
            metadata.effective_date = self._extract_effective_date(content)

        except Exception as e:
            logger.warning(f"Error extracting metadata from {file_path}: {e}")

        return metadata

    def _extract_text(self, file_path: str, file_extension: str) -> str:
        """Extract text from different file types"""
        if file_extension == ".pdf":
            return self._extract_text_from_pdf(file_path)
        elif file_extension == ".docx":
            return self._extract_text_from_docx(file_path)
        elif file_extension in [".txt", ".md", ".csv"]:
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        else:
            raise ValueError(f"Unsupported file type: {file_extension}")

    def _extract_text_from_pdf(self, file_path: str) -> str:
        """Extract text from PDF with metadata"""
        text_parts = []

        with pdfplumber.open(file_path) as pdf:
            metadata.pages = len(pdf.pages)

            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

                # Extract tables if present
                tables = page.extract_tables()
                for table in tables:
                    table_text = self._table_to_text(table)
                    if table_text:
                        text_parts.append(table_text)

        return "\n".join(text_parts)

    def _extract_text_from_docx(self, file_path: str) -> str:
        """Extract text from DOCX"""
        loader = Docx2txtLoader(file_path)
        documents = loader.load()
        return "\n".join([doc.page_content for doc in documents])

    def _extract_title(self, content: str, file_name: str) -> str:
        """Extract document title"""
        # Look for title in first few lines
        lines = content.split("\n")[:10]

        for line in lines:
            line = line.strip()
            if len(line) > 10 and len(line) < 200:
                # Check if line looks like a title
                if line.isupper() or line.endswith(".") or ":" in line:
                    return line

        # Fall back to file name without extension
        return file_name.rsplit(".", 1)[0]

    def _classify_document(self, content: str) -> DocumentType:
        """Classify document type based on content"""
        content_lower = content.lower()

        for doc_type, patterns in self.document_type_patterns.items():
            for pattern in patterns:
                if re.search(pattern, content_lower, re.IGNORECASE):
                    return doc_type

        return DocumentType.UNKNOWN

    def _detect_pii(self, content: str) -> bool:
        """Detect if document contains PII"""
        for pii_type, pattern in self.pii_patterns.items():
            if re.search(pattern, content):
                return True
        return False

    def _identify_pii_types(self, content: str) -> List[str]:
        """Identify specific types of PII present"""
        pii_types = []

        for pii_type, pattern in self.pii_patterns.items():
            if re.search(pattern, content):
                pii_types.append(pii_type)

        return pii_types

    def _identify_region(self, content: str) -> Optional[str]:
        """Identify document region/jurisdiction"""
        content_lower = content.lower()

        for region, keywords in self.region_keywords.items():
            for keyword in keywords:
                if keyword in content_lower:
                    return region

        return None

    def _identify_product_type(self, content: str) -> Optional[str]:
        """Identify banking product type"""
        content_lower = content.lower()

        product_keywords = {
            "checking": ["checking account", "current account"],
            "savings": ["savings account", "deposit account"],
            "loan": ["personal loan", "business loan", "mortgage"],
            "credit_card": ["credit card", "charge card"],
            "investment": ["investment account", "brokerage account"],
        }

        for product_type, keywords in product_keywords.items():
            for keyword in keywords:
                if keyword in content_lower:
                    return product_type

        return None

    def _extract_effective_date(self, content: str) -> Optional[datetime]:
        """Extract effective date from document"""
        date_patterns = [
            r"effective\s+date[:\s]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            r"effective\s+as\s+of[:\s]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            r"dated[:\s]*(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})",
            r"(\d{1,2}\s+(?:January|February|March|April|May|June|July|"
            r"August|September|October|November|December)\s+\d{4})",
        ]

        for pattern in date_patterns:
            match = re.search(pattern, content, re.IGNORECASE)
            if match:
                date_str = match.group(1)
                try:
                    # Try different date formats
                    for fmt in ["%m/%d/%Y", "%d/%m/%Y", "%Y-%m-%d", "%d %B %Y", "%B %d, %Y"]:
                        try:
                            return datetime.strptime(date_str, fmt)
                        except ValueError:
                            continue
                except:
                    continue

        return None

    def _table_to_text(self, table: List[List[str]]) -> str:
        """Convert table to readable text"""
        if not table:
            return ""

        text_parts = []
        headers = table[0] if table else []

        for i, row in enumerate(table):
            if i == 0:  # Header row
                text_parts.append(" | ".join(str(cell) for cell in row))
                text_parts.append("-" * 50)
            else:
                row_text = []
                for j, cell in enumerate(row):
                    if j < len(headers):
                        row_text.append(f"{headers[j]}: {cell}")
                    else:
                        row_text.append(str(cell))
                text_parts.append("; ".join(row_text))

        return "\n".join(text_parts)


class MetadataEnricher:
    """Enriches metadata with external data sources"""

    def __init__(self):
        self.regulatory_databases = {
            "US": ["FDIC", "OCC", "Federal Reserve"],
            "EU": ["ECB", "EBA", "National Competent Authorities"],
            "UK": ["FCA", "PRA", "Bank of England"],
        }

    def enrich_with_regulatory_info(
        self, metadata: BankingDocumentMetadata
    ) -> BankingDocumentMetadata:
        """Enrich metadata with regulatory information"""
        if metadata.region in self.regulatory_databases:
            metadata.jurisdiction = metadata.region
            # Add regulatory body based on document type
            if metadata.document_type in [
                DocumentType.TERMS_CONDITIONS,
                DocumentType.ACCOUNT_AGREEMENT,
            ]:
                metadata.confidentiality_level = "confidential"

        return metadata

    def enrich_with_product_info(
        self, metadata: BankingDocumentMetadata
    ) -> BankingDocumentMetadata:
        """Enrich metadata with product information"""
        if metadata.product_type:
            # Add product category
            if metadata.product_type in ["checking", "savings"]:
                metadata.confidentiality_level = "internal"
            elif metadata.product_type in ["loan", "credit_card"]:
                # Loan documents often contain sensitive information
                metadata.confidentiality_level = "confidential"

        return metadata
