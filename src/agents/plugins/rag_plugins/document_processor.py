# Document processor plugin
"""
Document processing plugin for ingestion, chunking, and embedding generation.
"""
from typing import Dict, List, Optional, Any, Tuple, BinaryIO
import logging
import io
import hashlib
from datetime import datetime
from enum import Enum
import re
from pathlib import Path
import tempfile
from dataclasses import dataclass

from pydantic import Field
from agents.plugins import BasePlugin, BasePluginConfig, PluginResult
from semantic_kernel.functions.kernel_function_decorator import kernel_function

logger = logging.getLogger(__name__)


class DocumentType(Enum):
    """Supported document types."""

    PDF = "pdf"
    DOCX = "docx"
    PPTX = "pptx"
    XLSX = "xlsx"
    TXT = "txt"
    HTML = "html"
    MD = "markdown"
    JSON = "json"
    CSV = "csv"


class ChunkingStrategy(Enum):
    """Chunking strategies."""

    FIXED_SIZE = "fixed_size"
    SEMANTIC = "semantic"
    RECURSIVE = "recursive"
    OVERLAPPING = "overlapping"
    SECTION_BASED = "section_based"


@dataclass
class DocumentMetadata:
    """Document metadata."""

    document_id: str
    filename: str
    document_type: str
    size_bytes: int
    created_at: datetime
    modified_at: datetime
    page_count: Optional[int] = None
    language: str = "en"
    source: str = "upload"
    tags: List[str] = None
    custom_metadata: Dict[str, Any] = None


@dataclass
class DocumentChunk:
    """Represents a document chunk."""

    chunk_id: str
    document_id: str
    content: str
    metadata: Dict[str, Any]
    embedding: Optional[List[float]] = None
    chunk_index: int = 0
    page_number: Optional[int] = None
    section: Optional[str] = None


class DocumentProcessingConfig(BasePluginConfig):
    """Configuration for document processing plugin."""

    supported_formats: List[str] = Field(
        default=["pdf", "docx", "pptx", "xlsx", "txt", "html", "md", "json", "csv"],
        description="Supported document formats",
    )
    max_file_size_mb: int = Field(default=50, description="Maximum file size in MB")
    default_chunk_size: int = Field(default=1000, description="Default chunk size in characters")
    default_chunk_overlap: int = Field(
        default=200, description="Default chunk overlap in characters"
    )
    min_chunk_size: int = Field(default=100, description="Minimum chunk size")
    max_chunk_size: int = Field(default=2000, description="Maximum chunk size")
    language_detection: bool = Field(default=True, description="Enable language detection")
    extract_tables: bool = Field(default=True, description="Extract tables from documents")
    extract_images: bool = Field(default=False, description="Extract and OCR images")
    enable_ocr: bool = Field(default=True, description="Enable OCR for scanned documents")
    parallel_processing: bool = Field(default=True, description="Enable parallel processing")
    temp_storage_path: str = Field(
        default="/tmp/vectrabank_docs", description="Temporary storage path"
    )


class DocumentProcessingPlugin(BasePlugin):
    """Plugin for document processing and chunking."""

    def __init__(self, config: Optional[DocumentProcessingConfig] = None):
        if config is None:
            config = DocumentProcessingConfig(
                name="document_processor", description="Processes documents for RAG system"
            )
        super().__init__(config)

        # Initialize processing components
        self._text_extractors = self._initialize_extractors()
        self._chunking_strategies = self._initialize_chunking_strategies()
        self._temp_dir = Path(self.config.temp_storage_path)
        self._temp_dir.mkdir(parents=True, exist_ok=True)

        # Statistics
        self._processing_stats = {
            "documents_processed": 0,
            "total_chunks": 0,
            "total_size_mb": 0.0,
            "processing_errors": 0,
        }

    def _initialize_extractors(self) -> Dict[str, Any]:
        """Initialize text extractors for different formats."""
        # Mock extractors - in production, use actual libraries
        extractors = {}

        for doc_type in self.config.supported_formats:
            if doc_type == "pdf":
                extractors[doc_type] = MockPDFExtractor()
            elif doc_type == "docx":
                extractors[doc_type] = MockDocxExtractor()
            elif doc_type in ["pptx", "xlsx"]:
                extractors[doc_type] = MockOfficeExtractor()
            else:
                extractors[doc_type] = MockTextExtractor()

        return extractors

    def _initialize_chunking_strategies(self) -> Dict[str, Any]:
        """Initialize chunking strategies."""
        strategies = {
            "fixed_size": FixedSizeChunking(),
            "semantic": SemanticChunking(),
            "recursive": RecursiveChunking(),
            "overlapping": OverlappingChunking(),
            "section_based": SectionBasedChunking(),
        }
        return strategies

    def _register_functions(self) -> Dict[str, Any]:
        """Register document processing functions."""
        return {
            "process_document": self.process_document,
            "process_document_batch": self.process_document_batch,
            "extract_text": self.extract_text,
            "chunk_document": self.chunk_document,
            "generate_chunk_embeddings": self.generate_chunk_embeddings,
            "validate_document": self.validate_document,
            "extract_metadata": self.extract_metadata,
            "clean_text": self.clean_text,
            "detect_language": self.detect_language,
            "extract_tables": self.extract_tables,
            "get_processing_statistics": self.get_processing_statistics,
            "optimize_chunking": self.optimize_chunking,
        }

    @kernel_function(name="process_document", description="Process a document from file or text")
    async def process_document(
        self,
        document_content: Optional[bytes] = None,
        document_text: Optional[str] = None,
        filename: Optional[str] = None,
        document_type: Optional[str] = None,
        chunking_strategy: str = "fixed_size",
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        generate_embeddings: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Process a single document."""
        try:
            # Validate input
            if not document_content and not document_text:
                return PluginResult(
                    success=False, error="Either document_content or document_text must be provided"
                )

            # Generate document ID
            document_id = self._generate_document_id(document_content, document_text, filename)

            # Determine document type
            doc_type = self._determine_document_type(filename, document_type, document_content)

            # Validate document type
            if doc_type not in self.config.supported_formats:
                return PluginResult(success=False, error=f"Unsupported document type: {doc_type}")

            # Extract text if needed
            if document_text:
                extracted_text = document_text
            else:
                extraction_result = await self.extract_text(
                    document_content=document_content, document_type=doc_type
                )

                if not extraction_result.success:
                    return extraction_result

                extracted_text = extraction_result.data["extracted_text"]

            # Extract metadata
            metadata_result = await self.extract_metadata(
                document_text=extracted_text,
                filename=filename,
                document_type=doc_type,
                document_size=(
                    len(document_content) if document_content else len(document_text.encode())
                ),
            )

            if not metadata_result.success:
                return metadata_result

            doc_metadata = metadata_result.data["metadata"]

            # Clean text
            cleaned_text = await self.clean_text(extracted_text)

            # Chunk document
            chunking_result = await self.chunk_document(
                document_text=cleaned_text,
                chunking_strategy=chunking_strategy,
                chunk_size=chunk_size or self.config.default_chunk_size,
                chunk_overlap=chunk_overlap or self.config.default_chunk_overlap,
                metadata=doc_metadata,
            )

            if not chunking_result.success:
                return chunking_result

            chunks = chunking_result.data["chunks"]

            # Update chunk metadata with document info
            for chunk in chunks:
                chunk["document_id"] = document_id
                chunk["filename"] = filename
                chunk["document_type"] = doc_type

            # Generate embeddings if requested
            if generate_embeddings:
                embedding_result = await self.generate_chunk_embeddings(chunks)
                if embedding_result.success:
                    chunks = embedding_result.data["chunks_with_embeddings"]

            # Update statistics
            self._update_processing_stats(len(chunks), doc_metadata["size_bytes"])

            return PluginResult(
                success=True,
                data={
                    "document_id": document_id,
                    "processing_status": "completed",
                    "document_metadata": doc_metadata,
                    "chunks_generated": len(chunks),
                    "chunks": chunks,
                    "processing_summary": {
                        "text_length": len(cleaned_text),
                        "chunking_strategy": chunking_strategy,
                        "average_chunk_size": (
                            sum(len(c["content"]) for c in chunks) / len(chunks) if chunks else 0
                        ),
                        "embeddings_generated": generate_embeddings,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error processing document: {str(e)}")
            self._processing_stats["processing_errors"] += 1
            return PluginResult(success=False, error=f"Document processing failed: {str(e)}")

    @kernel_function(
        name="process_document_batch", description="Process multiple documents in batch"
    )
    async def process_document_batch(
        self,
        documents: List[Dict[str, Any]],
        chunking_strategy: str = "fixed_size",
        parallel: bool = True,
        batch_size: int = 10,
    ) -> PluginResult:
        """Process multiple documents in batch."""
        try:
            if not documents:
                return PluginResult(success=False, error="No documents provided")

            results = []
            errors = []

            # Process in batches
            for i in range(0, len(documents), batch_size):
                batch = documents[i : i + batch_size]
                batch_results = []

                for doc in batch:
                    try:
                        result = await self.process_document(
                            document_content=doc.get("content"),
                            document_text=doc.get("text"),
                            filename=doc.get("filename"),
                            document_type=doc.get("document_type"),
                            chunking_strategy=chunking_strategy,
                            generate_embeddings=doc.get("generate_embeddings", True),
                            metadata=doc.get("metadata"),
                        )

                        if result.success:
                            batch_results.append(result.data)
                        else:
                            errors.append(
                                {
                                    "document": doc.get("filename", f"document_{len(results)}"),
                                    "error": result.error,
                                }
                            )

                    except Exception as e:
                        errors.append(
                            {
                                "document": doc.get("filename", f"document_{len(results)}"),
                                "error": str(e),
                            }
                        )
                        logger.error(f"Error processing document in batch: {str(e)}")

                results.extend(batch_results)

            return PluginResult(
                success=True,
                data={
                    "batch_processing_completed": True,
                    "total_documents": len(documents),
                    "successfully_processed": len(results),
                    "failed_documents": len(errors),
                    "results": results,
                    "errors": errors if errors else None,
                    "batch_summary": {
                        "total_chunks": sum(len(r["chunks"]) for r in results),
                        "average_chunks_per_doc": (
                            sum(len(r["chunks"]) for r in results) / len(results) if results else 0
                        ),
                        # Mock
                        "processing_time_estimate": f"{len(documents) * 0.5:.1f} seconds",
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error in batch processing: {str(e)}")
            return PluginResult(success=False, error=f"Batch processing failed: {str(e)}")

    @kernel_function(name="extract_text", description="Extract text from document content")
    async def extract_text(self, document_content: bytes, document_type: str) -> PluginResult:
        """Extract text from document bytes."""
        try:
            # Validate document type
            if document_type not in self.config.supported_formats:
                return PluginResult(
                    success=False, error=f"Unsupported document type: {document_type}"
                )

            # Check file size
            size_mb = len(document_content) / (1024 * 1024)
            if size_mb > self.config.max_file_size_mb:
                return PluginResult(
                    success=False,
                    error=f"File size {size_mb:.1f}MB exceeds maximum {self.config.max_file_size_mb}MB",
                )

            # Get appropriate extractor
            extractor = self._text_extractors.get(document_type)
            if not extractor:
                return PluginResult(
                    success=False, error=f"No extractor available for type: {document_type}"
                )

            # Extract text
            extraction_result = extractor.extract_text(document_content)

            if not extraction_result["success"]:
                return PluginResult(
                    success=False, error=f"Text extraction failed: {extraction_result.get('error')}"
                )

            extracted_text = extraction_result["text"]

            # Apply OCR if needed and enabled
            if self.config.enable_ocr and extraction_result.get("needs_ocr", False):
                ocr_text = await self._apply_ocr(document_content)
                if ocr_text:
                    extracted_text += "\n" + ocr_text

            return PluginResult(
                success=True,
                data={
                    "extraction_successful": True,
                    "extracted_text": extracted_text,
                    "text_length": len(extracted_text),
                    "pages_extracted": extraction_result.get("page_count", 1),
                    "needed_ocr": extraction_result.get("needs_ocr", False),
                    "extraction_metadata": extraction_result.get("metadata", {}),
                },
            )

        except Exception as e:
            logger.error(f"Error extracting text: {str(e)}")
            return PluginResult(success=False, error=f"Text extraction failed: {str(e)}")

    @kernel_function(
        name="chunk_document", description="Chunk document text using specified strategy"
    )
    async def chunk_document(
        self,
        document_text: str,
        chunking_strategy: str = "fixed_size",
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> PluginResult:
        """Chunk document text."""
        try:
            # Validate chunking strategy
            if chunking_strategy not in self._chunking_strategies:
                return PluginResult(
                    success=False, error=f"Unsupported chunking strategy: {chunking_strategy}"
                )

            # Validate chunk size
            if chunk_size < self.config.min_chunk_size:
                return PluginResult(
                    success=False,
                    error=f"Chunk size {chunk_size} below minimum {self.config.min_chunk_size}",
                )

            if chunk_size > self.config.max_chunk_size:
                return PluginResult(
                    success=False,
                    error=f"Chunk size {chunk_size} exceeds maximum {self.config.max_chunk_size}",
                )

            # Get chunking strategy
            strategy = self._chunking_strategies[chunking_strategy]

            # Apply chunking
            chunks = strategy.chunk_text(
                document_text, chunk_size=chunk_size, chunk_overlap=chunk_overlap, metadata=metadata
            )

            # Format chunks
            formatted_chunks = []
            for i, chunk in enumerate(chunks):
                chunk_metadata = chunk.get("metadata", {})
                chunk_metadata.update(
                    {
                        "chunk_index": i,
                        "chunking_strategy": chunking_strategy,
                        "chunk_size": chunk_size,
                        "chunk_overlap": chunk_overlap,
                    }
                )

                formatted_chunks.append(
                    {
                        "chunk_id": self._generate_chunk_id(chunk["text"], i),
                        "content": chunk["text"],
                        "metadata": chunk_metadata,
                        "chunk_index": i,
                        "start_position": chunk.get("start_position", 0),
                        "end_position": chunk.get("end_position", len(chunk["text"])),
                    }
                )

            return PluginResult(
                success=True,
                data={
                    "chunking_strategy": chunking_strategy,
                    "chunks_generated": len(formatted_chunks),
                    "chunks": formatted_chunks,
                    "chunking_statistics": {
                        "average_chunk_size": (
                            sum(len(c["content"]) for c in formatted_chunks) / len(formatted_chunks)
                            if formatted_chunks
                            else 0
                        ),
                        "total_text_length": len(document_text),
                        "coverage_percentage": (
                            (
                                sum(len(c["content"]) for c in formatted_chunks)
                                / len(document_text)
                                * 100
                            )
                            if document_text
                            else 0
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error chunking document: {str(e)}")
            return PluginResult(success=False, error=f"Document chunking failed: {str(e)}")

    @kernel_function(
        name="generate_chunk_embeddings", description="Generate embeddings for document chunks"
    )
    async def generate_chunk_embeddings(
        self, chunks: List[Dict[str, Any]], embedding_model: Optional[str] = None
    ) -> PluginResult:
        """Generate embeddings for chunks."""
        try:
            if not chunks:
                return PluginResult(success=False, error="No chunks provided")

            # Generate embeddings for each chunk
            chunks_with_embeddings = []

            for chunk in chunks:
                chunk_content = chunk["content"]
                chunk_id = chunk.get("chunk_id", f"chunk_{len(chunks_with_embeddings)}")

                # Generate embedding
                embedding = await self._generate_embedding(chunk_content, embedding_model)

                # Update chunk with embedding
                chunk_with_embedding = chunk.copy()
                chunk_with_embedding["embedding"] = embedding
                chunk_with_embedding["embedding_dimensions"] = len(embedding)
                chunk_with_embedding["embedding_model"] = (
                    embedding_model or "text-embedding-ada-002"
                )

                chunks_with_embeddings.append(chunk_with_embedding)

            return PluginResult(
                success=True,
                data={
                    "embeddings_generated": True,
                    "chunks_count": len(chunks_with_embeddings),
                    "embedding_dimensions": (
                        len(chunks_with_embeddings[0]["embedding"]) if chunks_with_embeddings else 0
                    ),
                    "embedding_model": embedding_model or "text-embedding-ada-002",
                    "chunks_with_embeddings": chunks_with_embeddings,
                    "embedding_statistics": self._calculate_embedding_statistics(
                        chunks_with_embeddings
                    ),
                },
            )

        except Exception as e:
            logger.error(f"Error generating embeddings: {str(e)}")
            return PluginResult(success=False, error=f"Embedding generation failed: {str(e)}")

    @kernel_function(name="validate_document", description="Validate document format and content")
    async def validate_document(
        self,
        document_content: Optional[bytes] = None,
        document_text: Optional[str] = None,
        filename: Optional[str] = None,
        document_type: Optional[str] = None,
    ) -> PluginResult:
        """Validate document."""
        try:
            validation_results = []

            # Check if content or text is provided
            if not document_content and not document_text:
                validation_results.append(
                    {
                        "check": "content_presence",
                        "passed": False,
                        "message": "No document content or text provided",
                    }
                )
            else:
                validation_results.append(
                    {
                        "check": "content_presence",
                        "passed": True,
                        "message": "Document content/text present",
                    }
                )

            # Determine document type
            determined_type = self._determine_document_type(
                filename, document_type, document_content
            )

            # Check if type is supported
            if determined_type in self.config.supported_formats:
                validation_results.append(
                    {
                        "check": "format_support",
                        "passed": True,
                        "message": f"Document type '{determined_type}' is supported",
                    }
                )
            else:
                validation_results.append(
                    {
                        "check": "format_support",
                        "passed": False,
                        "message": f"Document type '{determined_type}' is not supported",
                    }
                )

            # Check file size if content provided
            if document_content:
                size_mb = len(document_content) / (1024 * 1024)
                if size_mb <= self.config.max_file_size_mb:
                    validation_results.append(
                        {
                            "check": "file_size",
                            "passed": True,
                            "message": f"File size {size_mb:.1f}MB is within limit",
                        }
                    )
                else:
                    validation_results.append(
                        {
                            "check": "file_size",
                            "passed": False,
                            "message": f"File size {size_mb:.1f}MB exceeds maximum {self.config.max_file_size_mb}MB",
                        }
                    )

            # Check text length if text provided
            if document_text:
                text_length = len(document_text)
                if text_length > 0:
                    validation_results.append(
                        {
                            "check": "text_content",
                            "passed": True,
                            "message": f"Document text length: {text_length} characters",
                        }
                    )
                else:
                    validation_results.append(
                        {
                            "check": "text_content",
                            "passed": False,
                            "message": "Document text is empty",
                        }
                    )

            # Overall validation
            passed_checks = sum(1 for r in validation_results if r["passed"])
            total_checks = len(validation_results)

            overall_valid = all(r["passed"] for r in validation_results)

            return PluginResult(
                success=True,
                data={
                    "validation_passed": overall_valid,
                    "validation_score": passed_checks / total_checks if total_checks > 0 else 0,
                    "validation_results": validation_results,
                    "determined_document_type": determined_type,
                    "recommendations": self._generate_validation_recommendations(
                        validation_results
                    ),
                },
            )

        except Exception as e:
            logger.error(f"Error validating document: {str(e)}")
            return PluginResult(success=False, error=f"Document validation failed: {str(e)}")

    @kernel_function(name="extract_metadata", description="Extract metadata from document")
    async def extract_metadata(
        self,
        document_text: str,
        filename: Optional[str] = None,
        document_type: Optional[str] = None,
        document_size: Optional[int] = None,
    ) -> PluginResult:
        """Extract metadata from document."""
        try:
            metadata = {
                "filename": filename or "unknown",
                "document_type": document_type or "txt",
                "size_bytes": document_size or len(document_text.encode()),
                "text_length": len(document_text),
                "created_at": datetime.now().isoformat(),
                "modified_at": datetime.now().isoformat(),
                "language": "en",  # Default, will be updated if detection enabled
                "source": "upload",
                "tags": [],
            }

            # Detect language if enabled
            if self.config.language_detection:
                language_result = await self.detect_language(document_text)
                if language_result.success:
                    metadata["language"] = language_result.data["detected_language"]
                    metadata["language_confidence"] = language_result.data["confidence"]

            # Extract title from first few lines
            lines = document_text.split("\n")
            if lines:
                first_lines = [line.strip() for line in lines[:5] if line.strip()]
                if first_lines:
                    # Use first non-empty line as potential title
                    metadata["potential_title"] = first_lines[0][:100]

            # Count paragraphs and sentences
            paragraphs = [p for p in document_text.split("\n\n") if p.strip()]
            sentences = re.split(r"[.!?]+", document_text)
            sentences = [s.strip() for s in sentences if s.strip()]

            metadata.update(
                {
                    "paragraph_count": len(paragraphs),
                    "sentence_count": len(sentences),
                    "word_count": len(document_text.split()),
                    "average_sentence_length": (
                        sum(len(s.split()) for s in sentences) / len(sentences) if sentences else 0
                    ),
                    "average_paragraph_length": (
                        sum(len(p.split()) for p in paragraphs) / len(paragraphs)
                        if paragraphs
                        else 0
                    ),
                }
            )

            # Extract dates if present
            date_patterns = [
                r"\d{4}-\d{2}-\d{2}",  # YYYY-MM-DD
                r"\d{2}/\d{2}/\d{4}",  # MM/DD/YYYY
                r"\d{2}-\d{2}-\d{4}",  # DD-MM-YYYY
            ]

            found_dates = []
            for pattern in date_patterns:
                found_dates.extend(re.findall(pattern, document_text))

            if found_dates:
                metadata["dates_found"] = list(set(found_dates))[:5]  # Limit to 5 unique dates

            # Extract potential keywords (simple extraction)
            words = re.findall(r"\b\w{5,}\b", document_text.lower())
            word_freq = {}
            for word in words:
                if word not in common_words():  # Filter common words
                    word_freq[word] = word_freq.get(word, 0) + 1

            # Get top keywords
            top_keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]
            if top_keywords:
                metadata["top_keywords"] = [kw[0] for kw in top_keywords]

            return PluginResult(
                success=True,
                data={
                    "metadata": metadata,
                    "extraction_summary": {
                        "fields_extracted": len(metadata),
                        "language_detected": self.config.language_detection,
                        "dates_found": len(found_dates) if found_dates else 0,
                        "keywords_extracted": len(top_keywords) if top_keywords else 0,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error extracting metadata: {str(e)}")
            return PluginResult(success=False, error=f"Metadata extraction failed: {str(e)}")

    @kernel_function(name="clean_text", description="Clean and normalize document text")
    async def clean_text(
        self,
        text: str,
        remove_extra_spaces: bool = True,
        normalize_unicode: bool = True,
        remove_control_chars: bool = True,
        fix_encoding: bool = True,
    ) -> PluginResult:
        """Clean and normalize text."""
        try:
            cleaned_text = text

            # Remove control characters
            if remove_control_chars:
                import re

                cleaned_text = re.sub(r"[\x00-\x1F\x7F-\x9F]", " ", cleaned_text)

            # Normalize unicode
            if normalize_unicode:
                import unicodedata

                cleaned_text = unicodedata.normalize("NFKC", cleaned_text)

            # Fix encoding issues
            if fix_encoding:
                cleaned_text = cleaned_text.encode("utf-8", "ignore").decode("utf-8")

            # Remove extra spaces
            if remove_extra_spaces:
                import re

                cleaned_text = re.sub(r"\s+", " ", cleaned_text).strip()

            # Remove excessive line breaks
            cleaned_text = re.sub(r"\n\s*\n+", "\n\n", cleaned_text)

            return PluginResult(
                success=True,
                data={
                    "cleaned_text": cleaned_text,
                    "original_length": len(text),
                    "cleaned_length": len(cleaned_text),
                    "characters_removed": len(text) - len(cleaned_text),
                    "cleaning_applied": {
                        "control_chars_removed": remove_control_chars,
                        "unicode_normalized": normalize_unicode,
                        "encoding_fixed": fix_encoding,
                        "spaces_normalized": remove_extra_spaces,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error cleaning text: {str(e)}")
            return PluginResult(success=False, error=f"Text cleaning failed: {str(e)}")

    @kernel_function(name="detect_language", description="Detect language of text")
    async def detect_language(self, text: str, sample_size: int = 1000) -> PluginResult:
        """Detect language of text."""
        try:
            if not text or len(text.strip()) == 0:
                return PluginResult(success=False, error="Text is empty")

            # Sample text for detection
            sample = text[:sample_size] if len(text) > sample_size else text

            # Mock language detection - in production, use langdetect or similar
            languages = {
                "en": "English",
                "es": "Spanish",
                "fr": "French",
                "de": "German",
                "it": "Italian",
                "pt": "Portuguese",
                "ru": "Russian",
                "zh": "Chinese",
                "ja": "Japanese",
                "ko": "Korean",
            }

            # Simple detection based on common words
            detected_language = "en"  # Default to English
            confidence = 0.8

            # Check for common language indicators
            if " el " in sample.lower() or " la " in sample.lower() or " de " in sample.lower():
                detected_language = "es"
                confidence = 0.7
            elif " le " in sample.lower() or " la " in sample.lower() or " et " in sample.lower():
                detected_language = "fr"
                confidence = 0.7
            elif (
                " der " in sample.lower() or " die " in sample.lower() or " das " in sample.lower()
            ):
                detected_language = "de"
                confidence = 0.7

            return PluginResult(
                success=True,
                data={
                    "detected_language": detected_language,
                    "language_name": languages.get(detected_language, "Unknown"),
                    "confidence": confidence,
                    "text_sample_used": sample[:100],
                    "sample_size": len(sample),
                    "detection_method": "pattern_matching",  # In production: "machine_learning"
                },
            )

        except Exception as e:
            logger.error(f"Error detecting language: {str(e)}")
            return PluginResult(success=False, error=f"Language detection failed: {str(e)}")

    @kernel_function(name="extract_tables", description="Extract tables from document")
    async def extract_tables(self, document_content: bytes, document_type: str) -> PluginResult:
        """Extract tables from document."""
        try:
            if not self.config.extract_tables:
                return PluginResult(
                    success=True,
                    data={
                        "tables_extracted": 0,
                        "message": "Table extraction is disabled in configuration",
                    },
                )

            if document_type not in ["pdf", "docx", "xlsx"]:
                return PluginResult(
                    success=True,
                    data={
                        "tables_extracted": 0,
                        "message": f"Table extraction not supported for {document_type}",
                    },
                )

            # Mock table extraction
            tables = []

            if document_type == "xlsx":
                # Simulate Excel table extraction
                tables.append(
                    {
                        "table_id": "table_1",
                        "rows": 10,
                        "columns": 5,
                        "data_sample": [["Header1", "Header2", "Header3", "Header4", "Header5"]]
                        + [[f"Data_{i}_{j}" for j in range(5)] for i in range(9)],
                        "extraction_method": "excel_parser",
                    }
                )
            elif document_type == "pdf":
                # Simulate PDF table extraction
                tables.append(
                    {
                        "table_id": "table_1",
                        "rows": 8,
                        "columns": 4,
                        "data_sample": [["Column A", "Column B", "Column C", "Column D"]]
                        + [[f"Value_{i}_{j}" for j in range(4)] for i in range(7)],
                        "extraction_method": "pdf_table_extractor",
                    }
                )

            return PluginResult(
                success=True,
                data={
                    "tables_extracted": len(tables),
                    "tables": tables,
                    "extraction_summary": {
                        "successful": True,
                        "total_cells": sum(t["rows"] * t["columns"] for t in tables),
                        "average_table_size": (
                            f"{sum(t['rows'] for t in tables) / len(tables):.1f} rows"
                            if tables
                            else "N/A"
                        ),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error extracting tables: {str(e)}")
            return PluginResult(success=False, error=f"Table extraction failed: {str(e)}")

    @kernel_function(
        name="get_processing_statistics", description="Get document processing statistics"
    )
    async def get_processing_statistics(self) -> PluginResult:
        """Get processing statistics."""
        try:
            return PluginResult(
                success=True,
                data={
                    "processing_statistics": self._processing_stats,
                    "configuration": {
                        "supported_formats": self.config.supported_formats,
                        "max_file_size_mb": self.config.max_file_size_mb,
                        "default_chunk_size": self.config.default_chunk_size,
                        "chunking_strategies": list(self._chunking_strategies.keys()),
                    },
                    "performance_metrics": {
                        "average_processing_time_per_doc": 2.5,  # Mock
                        "average_chunks_per_doc": self._processing_stats["total_chunks"]
                        / max(self._processing_stats["documents_processed"], 1),
                        "throughput_docs_per_hour": 720,  # Mock
                        "error_rate": self._processing_stats["processing_errors"]
                        / max(self._processing_stats["documents_processed"], 1),
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error getting processing statistics: {str(e)}")
            return PluginResult(
                success=False, error=f"Failed to get processing statistics: {str(e)}"
            )

    @kernel_function(
        name="optimize_chunking", description="Optimize chunking parameters for document"
    )
    async def optimize_chunking(
        self,
        document_text: str,
        target_chunk_count: Optional[int] = None,
        preserve_structure: bool = True,
    ) -> PluginResult:
        """Optimize chunking parameters for a document."""
        try:
            analysis = self._analyze_document_structure(document_text)

            # Calculate optimal chunk size based on document characteristics
            avg_sentence_length = analysis.get("average_sentence_length", 20)
            avg_paragraph_length = analysis.get("average_paragraph_length", 100)

            # Determine optimal chunk size
            if preserve_structure:
                # Try to preserve paragraph boundaries
                optimal_chunk_size = min(
                    max(avg_paragraph_length * 3, 500), self.config.max_chunk_size  # ~3 paragraphs
                )
            else:
                # More flexible chunking
                optimal_chunk_size = min(
                    max(avg_sentence_length * 15, 800), self.config.max_chunk_size  # ~15 sentences
                )

            # Calculate optimal overlap (20% of chunk size)
            optimal_overlap = max(int(optimal_chunk_size * 0.2), self.config.default_chunk_overlap)

            # Determine best strategy
            if analysis.get("has_clear_sections", False):
                best_strategy = "section_based"
            elif analysis.get("paragraph_count", 0) > 10:
                best_strategy = "recursive"
            elif analysis.get("text_length", 0) > 5000:
                best_strategy = "semantic"
            else:
                best_strategy = "fixed_size"

            # If target chunk count is specified, adjust chunk size
            if target_chunk_count:
                estimated_chunks = len(document_text) / optimal_chunk_size
                if estimated_chunks > 0:
                    adjusted_size = len(document_text) / target_chunk_count
                    optimal_chunk_size = min(
                        max(int(adjusted_size), self.config.min_chunk_size),
                        self.config.max_chunk_size,
                    )

            return PluginResult(
                success=True,
                data={
                    "optimization_results": {
                        "recommended_strategy": best_strategy,
                        "optimal_chunk_size": optimal_chunk_size,
                        "optimal_chunk_overlap": optimal_overlap,
                        "estimated_chunks": len(document_text) // optimal_chunk_size,
                        "document_analysis": analysis,
                        "reasoning": self._generate_optimization_reasoning(analysis, best_strategy),
                    },
                    "configuration_suggestions": {
                        "chunking_strategy": best_strategy,
                        "chunk_size": optimal_chunk_size,
                        "chunk_overlap": optimal_overlap,
                        "preserve_sections": preserve_structure,
                    },
                },
            )

        except Exception as e:
            logger.error(f"Error optimizing chunking: {str(e)}")
            return PluginResult(success=False, error=f"Chunking optimization failed: {str(e)}")

    # Helper methods
    def _generate_document_id(
        self, content: Optional[bytes], text: Optional[str], filename: Optional[str]
    ) -> str:
        """Generate unique document ID."""
        import uuid
        import hashlib

        if content:
            content_hash = hashlib.sha256(content).hexdigest()[:16]
            return f"doc_{content_hash}"
        elif text:
            text_hash = hashlib.sha256(text.encode()).hexdigest()[:16]
            return f"doc_{text_hash}"
        else:
            return f"doc_{uuid.uuid4().hex[:8]}"

    def _determine_document_type(
        self, filename: Optional[str], document_type: Optional[str], content: Optional[bytes]
    ) -> str:
        """Determine document type from filename, type hint, or content."""
        if document_type:
            return document_type.lower()

        if filename:
            ext = Path(filename).suffix.lower().lstrip(".")
            if ext in self.config.supported_formats:
                return ext

        # Default to txt
        return "txt"

    async def _apply_ocr(self, document_content: bytes) -> Optional[str]:
        """Apply OCR to document content."""
        # Mock OCR implementation
        return None

    async def _generate_embedding(self, text: str, model: Optional[str] = None) -> List[float]:
        """Generate embedding for text."""
        # Mock embedding generation
        import numpy as np
        import hashlib

        # Deterministic mock embedding based on text hash
        hash_val = int(hashlib.sha256(text.encode()).hexdigest(), 16)
        np.random.seed(hash_val % (2**32))

        # Generate 1536-dimensional vector (Ada-002 dimensions)
        return list(np.random.randn(1536))

    def _update_processing_stats(self, chunks_count: int, size_bytes: int):
        """Update processing statistics."""
        self._processing_stats["documents_processed"] += 1
        self._processing_stats["total_chunks"] += chunks_count
        self._processing_stats["total_size_mb"] += size_bytes / (1024 * 1024)

    def _generate_chunk_id(self, chunk_text: str, index: int) -> str:
        """Generate chunk ID."""
        import hashlib

        text_hash = hashlib.sha256(chunk_text.encode()).hexdigest()[:12]
        return f"chunk_{text_hash}_{index}"

    def _calculate_embedding_statistics(
        self, chunks_with_embeddings: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Calculate embedding statistics."""
        if not chunks_with_embeddings:
            return {}

        embeddings = [chunk["embedding"] for chunk in chunks_with_embeddings]

        # Calculate mean and variance
        import numpy as np

        embeddings_array = np.array(embeddings)

        return {
            "embedding_dimensions": embeddings_array.shape[1],
            "mean_vector": embeddings_array.mean(axis=0).tolist(),
            "variance": embeddings_array.var(axis=0).tolist(),
            "magnitude_mean": np.linalg.norm(embeddings_array, axis=1).mean(),
            "magnitude_std": np.linalg.norm(embeddings_array, axis=1).std(),
        }

    def _generate_validation_recommendations(
        self, validation_results: List[Dict[str, Any]]
    ) -> List[str]:
        """Generate validation recommendations."""
        recommendations = []

        for result in validation_results:
            if not result["passed"]:
                recommendations.append(f"Fix: {result['message']}")

        if not recommendations:
            recommendations.append("Document validation passed - ready for processing")

        return recommendations

    def _analyze_document_structure(self, text: str) -> Dict[str, Any]:
        """Analyze document structure."""
        paragraphs = [p for p in text.split("\n\n") if p.strip()]
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]

        # Detect sections (based on headings)
        heading_pattern = r"^(#+|\d+\.\s+|[A-Z][A-Z\s]+:)"
        sections = re.findall(heading_pattern, text, re.MULTILINE)

        # Detect lists
        list_pattern = r"^(\s*[\-\*•]\s+|\s*\d+\.\s+)"
        list_items = re.findall(list_pattern, text, re.MULTILINE)

        return {
            "text_length": len(text),
            "paragraph_count": len(paragraphs),
            "sentence_count": len(sentences),
            "section_count": len(sections),
            "list_item_count": len(list_items),
            "average_sentence_length": (
                sum(len(s.split()) for s in sentences) / len(sentences) if sentences else 0
            ),
            "average_paragraph_length": (
                sum(len(p.split()) for p in paragraphs) / len(paragraphs) if paragraphs else 0
            ),
            "has_clear_sections": len(sections) >= 3,
            "has_lists": len(list_items) > 0,
            "structure_score": min((len(sections) * 0.3 + len(paragraphs) * 0.1), 1.0),
        }

    def _generate_optimization_reasoning(self, analysis: Dict[str, Any], strategy: str) -> str:
        """Generate reasoning for optimization recommendations."""
        reasoning = []

        if strategy == "section_based":
            reasoning.append("Document has clear section structure (headings detected)")
            reasoning.append("Preserving section boundaries will improve context")

        elif strategy == "recursive":
            reasoning.append("Document has multiple paragraphs with varying lengths")
            reasoning.append("Recursive chunking will adapt to natural text boundaries")

        elif strategy == "semantic":
            reasoning.append("Document is lengthy with complex content")
            reasoning.append("Semantic chunking will group related content together")

        else:  # fixed_size
            reasoning.append("Document has uniform structure")
            reasoning.append("Fixed-size chunking provides consistent chunk sizes")

        return "; ".join(reasoning)


# Mock extractors and chunking strategies
class MockPDFExtractor:
    def extract_text(self, content: bytes) -> Dict[str, Any]:
        return {
            "success": True,
            "text": "Mock extracted PDF text. This is sample content from a PDF document.",
            "page_count": 5,
            "needs_ocr": False,
            "metadata": {"author": "Mock Author", "title": "Sample PDF"},
        }


class MockDocxExtractor:
    def extract_text(self, content: bytes) -> Dict[str, Any]:
        return {
            "success": True,
            "text": "Mock extracted DOCX text. This is sample content from a Word document.",
            "page_count": 3,
            "needs_ocr": False,
            "metadata": {"author": "Mock Author", "title": "Sample DOCX"},
        }


class MockOfficeExtractor:
    def extract_text(self, content: bytes) -> Dict[str, Any]:
        return {
            "success": True,
            "text": "Mock extracted Office document text.",
            "page_count": 1,
            "needs_ocr": False,
            "metadata": {"type": "office_document"},
        }


class MockTextExtractor:
    def extract_text(self, content: bytes) -> Dict[str, Any]:
        return {
            "success": True,
            "text": content.decode("utf-8", errors="ignore"),
            "page_count": 1,
            "needs_ocr": False,
            "metadata": {"encoding": "utf-8"},
        }


# Chunking strategies
class BaseChunkingStrategy:
    def chunk_text(
        self,
        text: str,
        chunk_size: int,
        chunk_overlap: int,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        raise NotImplementedError


class FixedSizeChunking(BaseChunkingStrategy):
    def chunk_text(self, text: str, chunk_size: int, chunk_overlap: int, metadata=None):
        chunks = []
        start = 0

        while start < len(text):
            end = start + chunk_size
            chunk_text = text[start:end]

            chunks.append(
                {
                    "text": chunk_text,
                    "start_position": start,
                    "end_position": end,
                    "metadata": metadata or {},
                }
            )

            start += chunk_size - chunk_overlap

        return chunks


class SemanticChunking(BaseChunkingStrategy):
    def chunk_text(self, text: str, chunk_size: int, chunk_overlap: int, metadata=None):
        # Mock semantic chunking - split by sentences and group
        import re

        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]

        chunks = []
        current_chunk = []
        current_length = 0

        for sentence in sentences:
            sentence_length = len(sentence)

            if current_length + sentence_length > chunk_size and current_chunk:
                # Save current chunk
                chunk_text = " ".join(current_chunk)
                chunks.append(
                    {
                        "text": chunk_text,
                        "metadata": metadata or {},
                        "sentence_count": len(current_chunk),
                    }
                )

                # Start new chunk with overlap
                overlap_sentences = max(0, len(current_chunk) - 2)
                current_chunk = current_chunk[-overlap_sentences:] if overlap_sentences > 0 else []
                current_length = sum(len(s) for s in current_chunk)

            current_chunk.append(sentence)
            current_length += sentence_length

        # Add last chunk
        if current_chunk:
            chunk_text = " ".join(current_chunk)
            chunks.append(
                {
                    "text": chunk_text,
                    "metadata": metadata or {},
                    "sentence_count": len(current_chunk),
                }
            )

        return chunks


class RecursiveChunking(BaseChunkingStrategy):
    def chunk_text(self, text: str, chunk_size: int, chunk_overlap: int, metadata=None):
        # Split by paragraphs, then sentences, then fixed size
        paragraphs = [p for p in text.split("\n\n") if p.strip()]

        chunks = []
        for para in paragraphs:
            if len(para) <= chunk_size:
                chunks.append({"text": para, "metadata": metadata or {}, "chunk_type": "paragraph"})
            else:
                # Split paragraph by sentences
                import re

                sentences = re.split(r"[.!?]+", para)
                sentences = [s.strip() for s in sentences if s.strip()]

                current_chunk = []
                current_length = 0

                for sentence in sentences:
                    if current_length + len(sentence) > chunk_size and current_chunk:
                        chunks.append(
                            {
                                "text": " ".join(current_chunk),
                                "metadata": metadata or {},
                                "chunk_type": "sentence_group",
                            }
                        )
                        current_chunk = []
                        current_length = 0

                    current_chunk.append(sentence)
                    current_length += len(sentence)

                if current_chunk:
                    chunks.append(
                        {
                            "text": " ".join(current_chunk),
                            "metadata": metadata or {},
                            "chunk_type": "sentence_group",
                        }
                    )

        return chunks


class OverlappingChunking(BaseChunkingStrategy):
    def chunk_text(self, text: str, chunk_size: int, chunk_overlap: int, metadata=None):
        chunks = []

        for i in range(0, len(text), chunk_size - chunk_overlap):
            chunk_text = text[i : i + chunk_size]
            if chunk_text.strip():
                chunks.append(
                    {
                        "text": chunk_text,
                        "start_position": i,
                        "end_position": i + len(chunk_text),
                        "metadata": metadata or {},
                        "overlap_percentage": chunk_overlap / chunk_size * 100,
                    }
                )

        return chunks


class SectionBasedChunking(BaseChunkingStrategy):
    def chunk_text(self, text: str, chunk_size: int, chunk_overlap: int, metadata=None):
        # Split by sections (headings)
        import re

        # Pattern for headings: lines starting with #, numbers, or capital words
        heading_pattern = r"^(#{1,6}\s+.+|\d+\.\s+.+|[A-Z][A-Z\s]+:)$"

        lines = text.split("\n")
        chunks = []
        current_section = []
        current_heading = None

        for line in lines:
            if re.match(heading_pattern, line.strip()):
                # Save previous section
                if current_section:
                    chunk_text = "\n".join(current_section)
                    if len(chunk_text) > chunk_size:
                        # Split large sections
                        sub_chunks = FixedSizeChunking().chunk_text(
                            chunk_text, chunk_size, chunk_overlap, metadata
                        )
                        chunks.extend(sub_chunks)
                    else:
                        chunks.append(
                            {
                                "text": chunk_text,
                                "metadata": metadata or {},
                                "heading": current_heading,
                                "chunk_type": "section",
                            }
                        )

                # Start new section
                current_heading = line.strip()
                current_section = [line]
            else:
                current_section.append(line)

        # Add last section
        if current_section:
            chunk_text = "\n".join(current_section)
            chunks.append(
                {
                    "text": chunk_text,
                    "metadata": metadata or {},
                    "heading": current_heading,
                    "chunk_type": "section",
                }
            )

        return chunks


def common_words():
    """Return common English words."""
    return {
        "the",
        "be",
        "to",
        "of",
        "and",
        "a",
        "in",
        "that",
        "have",
        "i",
        "it",
        "for",
        "not",
        "on",
        "with",
        "he",
        "as",
        "you",
        "do",
        "at",
        "this",
        "but",
        "his",
        "by",
        "from",
        "they",
        "we",
        "say",
        "her",
        "she",
        "or",
        "an",
        "will",
        "my",
        "one",
        "all",
        "would",
        "there",
        "their",
        "what",
        "so",
        "up",
        "out",
        "if",
        "about",
        "who",
        "get",
        "which",
        "go",
        "me",
    }
