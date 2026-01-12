# Chunking strategies
"""
Advanced chunking strategies optimized for banking documents.
Supports semantic chunking, fixed size, and recursive chunking patterns.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
import re
from dataclasses import dataclass
from enum import Enum
import tiktoken
from langchain.text_splitter import (
    RecursiveCharacterTextSplitter,
    SentenceTransformersTokenTextSplitter,
)


class ChunkingMethod(Enum):
    """Available chunking strategies"""

    SEMANTIC = "semantic"
    FIXED_SIZE = "fixed_size"
    RECURSIVE = "recursive"
    OVERLAP_SLIDING = "overlap_sliding"
    SECTION_AWARE = "section_aware"


@dataclass
class Chunk:
    """Represents a document chunk with metadata"""

    content: str
    metadata: Dict[str, Any]
    chunk_id: str
    start_index: int
    end_index: int
    embedding: Optional[List[float]] = None


class ChunkingStrategy(ABC):
    """Abstract base class for chunking strategies"""

    @abstractmethod
    def create_chunks(self, text: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Create chunks from text with metadata"""
        pass

    def calculate_optimal_chunk_size(self, text: str) -> int:
        """Calculate optimal chunk size based on text characteristics"""
        words = len(text.split())
        sentences = len(re.split(r"[.!?]+", text))

        if sentences < 10:
            return 512  # Small documents
        elif words < 1000:
            return 1024  # Medium documents
        else:
            return 2048  # Large documents


class SemanticChunker(ChunkingStrategy):
    """Semantic chunking that preserves meaning and context"""

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        separators: List[str] = None,
        model_name: str = "gpt-4",
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", ". ", " ", ""]
        self.encoder = tiktoken.encoding_for_model(model_name)

    def create_chunks(self, text: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Create semantically meaningful chunks"""
        # Tokenize to count tokens
        tokens = self.encoder.encode(text)

        if len(tokens) <= self.chunk_size:
            return [
                Chunk(
                    content=text,
                    metadata=metadata,
                    chunk_id=f"{metadata.get('doc_id', 'doc')}_0",
                    start_index=0,
                    end_index=len(text),
                )
            ]

        # Use recursive splitting for semantic boundaries
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            length_function=len,
            separators=self.separators,
        )

        chunks = []
        splits = splitter.split_text(text)

        for i, split in enumerate(splits):
            # Find position in original text
            start_idx = text.find(split)
            end_idx = start_idx + len(split)

            chunk_metadata = metadata.copy()
            chunk_metadata.update(
                {"chunk_index": i, "total_chunks": len(splits), "chunk_method": "semantic"}
            )

            chunks.append(
                Chunk(
                    content=split,
                    metadata=chunk_metadata,
                    chunk_id=f"{metadata.get('doc_id', 'doc')}_{i}",
                    start_index=start_idx,
                    end_index=end_idx,
                )
            )

        return chunks

    def split_by_semantic_boundaries(self, text: str) -> List[str]:
        """Split text at semantic boundaries (headings, sections)"""
        patterns = [
            r"\n#{1,6}\s+",  # Markdown headings
            r"\n\d+\.\s+",  # Numbered sections
            r"\n[A-Z][A-Z\s]+\n",  # ALL CAPS headings
            r"\n\*\*\*\n",  # Section separators
        ]

        splits = [text]
        for pattern in patterns:
            new_splits = []
            for split in splits:
                if re.search(pattern, split):
                    new_splits.extend(re.split(pattern, split))
                else:
                    new_splits.append(split)
            splits = new_splits

        return [s.strip() for s in splits if s.strip()]


class FixedSizeChunker(ChunkingStrategy):
    """Fixed size chunking for consistent embedding sizes"""

    def __init__(self, chunk_size: int = 512, overlap: int = 50):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def create_chunks(self, text: str, metadata: Dict[str, Any]) -> List[Chunk]:
        """Create fixed-size chunks with overlap"""
        words = text.split()
        chunks = []

        for i in range(0, len(words), self.chunk_size - self.overlap):
            chunk_words = words[i : i + self.chunk_size]
            chunk_text = " ".join(chunk_words)

            # Estimate position in original text
            start_idx = text.find(chunk_words[0]) if chunk_words else 0
            end_idx = start_idx + len(chunk_text)

            chunk_metadata = metadata.copy()
            chunk_metadata.update(
                {"chunk_index": i // (self.chunk_size - self.overlap), "chunk_method": "fixed_size"}
            )

            chunks.append(
                Chunk(
                    content=chunk_text,
                    metadata=chunk_metadata,
                    chunk_id=f"{metadata.get('doc_id', 'doc')}_{len(chunks)}",
                    start_index=start_idx,
                    end_index=end_idx,
                )
            )

        return chunks


class BankingDocumentChunker:
    """Specialized chunker for banking documents with domain knowledge"""

    def __init__(self):
        self.semantic_chunker = SemanticChunker()
        self.section_patterns = {
            "terms_and_conditions": r"(?i)(terms\s+and\s+conditions|t&c)",
            "privacy_policy": r"(?i)(privacy\s+policy)",
            "fee_schedule": r"(?i)(fee\s+schedule|charges)",
            "interest_rates": r"(?i)(interest\s+rates|apr)",
            "disclosures": r"(?i)(disclosure|important\s+information)",
        }

    def chunk_banking_document(self, text: str, doc_type: str) -> List[Chunk]:
        """Chunk banking documents with section awareness"""
        sections = self.extract_sections(text)
        chunks = []

        for section_name, section_text in sections.items():
            base_metadata = {"doc_type": doc_type, "section": section_name, "banking_domain": True}

            # Use appropriate chunking strategy per section
            if section_name in ["terms_and_conditions", "privacy_policy"]:
                # Legal text needs semantic chunking
                section_chunks = self.semantic_chunker.create_chunks(section_text, base_metadata)
            else:
                # Other sections can use fixed size
                chunker = FixedSizeChunker(chunk_size=768)
                section_chunks = chunker.create_chunks(section_text, base_metadata)

            chunks.extend(section_chunks)

        return chunks

    def extract_sections(self, text: str) -> Dict[str, str]:
        """Extract sections from banking documents"""
        sections = {}

        # Find all section headers
        lines = text.split("\n")
        current_section = "header"
        current_content = []

        for line in lines:
            line_stripped = line.strip()

            # Check if line matches any section pattern
            section_found = False
            for section_name, pattern in self.section_patterns.items():
                if re.search(pattern, line_stripped, re.IGNORECASE):
                    # Save previous section
                    if current_content:
                        sections[current_section] = "\n".join(current_content)

                    # Start new section
                    current_section = section_name
                    current_content = [line_stripped]
                    section_found = True
                    break

            if not section_found:
                current_content.append(line_stripped)

        # Add the last section
        if current_content:
            sections[current_section] = "\n".join(current_content)

        return sections
