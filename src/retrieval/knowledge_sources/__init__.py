"""
Knowledge sources for banking RAG system.
Contains banking documents, regulatory docs, and product catalogs.
"""

import os
from pathlib import Path

# Base knowledge source directory
KNOWLEDGE_BASE_DIR = Path(__file__).parent

# Subdirectories
BANKING_DOCUMENTS_DIR = KNOWLEDGE_BASE_DIR / "banking_documents"
REGULATORY_DOCS_DIR = KNOWLEDGE_BASE_DIR / "regulatory_docs"
PRODUCT_CATALOG_DIR = KNOWLEDGE_BASE_DIR / "product_catalog"

# Create directories if they don't exist
for directory in [BANKING_DOCUMENTS_DIR, REGULATORY_DOCS_DIR, PRODUCT_CATALOG_DIR]:
    directory.mkdir(parents=True, exist_ok=True)

__all__ = ["BANKING_DOCUMENTS_DIR", "REGULATORY_DOCS_DIR", "PRODUCT_CATALOG_DIR"]
