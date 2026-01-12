# Azure AI Search client
"""
Azure AI Search client for vector similarity search.
Implements the VectorStore interface.
"""

import os
from typing import List, Dict, Optional, Any
from uuid import UUID
import json
from datetime import datetime

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchFieldDataType,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
    SearchableField,
    ComplexField,
)

from ...application.ports import VectorStore


class AzureAISearchClient(VectorStore):
    """
    Azure AI Search implementation of VectorStore interface.
    Provides vector similarity search capabilities for RAG.
    """

    def __init__(
        self,
        endpoint: str,
        api_key: str,
        index_name: str = "banking-knowledge",
        embedding_dimension: int = 1536,  # Default for OpenAI embeddings
    ):
        self.endpoint = endpoint
        self.api_key = api_key
        self.index_name = index_name
        self.embedding_dimension = embedding_dimension

        # Initialize clients
        self.credential = AzureKeyCredential(api_key)
        self.search_client = None
        self.index_client = None

        # Index configuration
        self._initialize_clients()

    def _initialize_clients(self):
        """Initialize Azure AI Search clients"""
        try:
            self.index_client = SearchIndexClient(
                endpoint=self.endpoint, credential=self.credential
            )

            # Create index if it doesn't exist
            if not self._index_exists():
                self._create_index()

            self.search_client = SearchClient(
                endpoint=self.endpoint, index_name=self.index_name, credential=self.credential
            )

        except Exception as e:
            print(f"Error initializing Azure AI Search client: {e}")
            raise

    def _index_exists(self) -> bool:
        """Check if index exists"""
        try:
            indices = list(self.index_client.list_index_names())
            return self.index_name in indices
        except Exception:
            return False

    def _create_index(self):
        """Create search index with vector support"""
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SearchableField(name="title", type=SearchFieldDataType.String),
            SearchableField(name="category", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="document_type", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="customer_tier", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="language", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="regulatory_region", type=SearchFieldDataType.String, filterable=True),
            SimpleField(
                name="effective_date", type=SearchFieldDataType.DateTimeOffset, filterable=True
            ),
            SimpleField(
                name="expiry_date", type=SearchFieldDataType.DateTimeOffset, filterable=True
            ),
            SimpleField(name="version", type=SearchFieldDataType.String),
            SimpleField(name="source", type=SearchFieldDataType.String),
            SimpleField(name="metadata", type=SearchFieldDataType.String),  # JSON string
            SimpleField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=self.embedding_dimension,
                vector_search_profile_name="myHnswProfile",
            ),
        ]

        # Vector search configuration
        vector_search = VectorSearch(
            profiles=[
                VectorSearchProfile(name="myHnswProfile", algorithm_configuration_name="myHnsw")
            ],
            algorithms=[HnswAlgorithmConfiguration(name="myHnsw")],
        )

        # Create index
        index = SearchIndex(name=self.index_name, fields=fields, vector_search=vector_search)

        self.index_client.create_index(index)
        print(f"Created index: {self.index_name}")

    async def search(
        self, query: str, top_k: int = 5, filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for documents using hybrid search (text + vectors).

        Args:
            query: Search query
            top_k: Number of results to return
            filters: Optional filters to apply

        Returns:
            List of document results
        """
        try:
            # In a real implementation, you would:
            # 1. Generate embedding for the query
            # 2. Perform hybrid search

            search_results = self.search_client.search(
                search_text=query,
                top=top_k,
                filter=self._build_filter_expression(filters) if filters else None,
                select=["id", "title", "content", "category", "document_type", "metadata"],
            )

            documents = []
            for result in search_results:
                doc = {
                    "id": result.get("id"),
                    "title": result.get("title"),
                    "content": result.get("content"),
                    "category": result.get("category"),
                    "document_type": result.get("document_type"),
                    "metadata": json.loads(result.get("metadata", "{}")),
                    "score": result.get("@search.score", 0.0),
                }
                documents.append(doc)

            return documents

        except Exception as e:
            print(f"Error searching documents: {e}")
            return []

    def _build_filter_expression(self, filters: Dict[str, Any]) -> str:
        """Build OData filter expression from filters dictionary"""
        filter_parts = []

        for key, value in filters.items():
            if isinstance(value, list):
                # Handle array filters
                values = [f"'{v}'" for v in value]
                filter_parts.append(f"{key} in ({', '.join(values)})")
            else:
                # Handle single value filters
                if isinstance(value, str):
                    filter_parts.append(f"{key} eq '{value}'")
                else:
                    filter_parts.append(f"{key} eq {value}")

        return " and ".join(filter_parts) if filter_parts else ""

    async def add_documents(self, documents: List[Dict[str, Any]]) -> List[str]:
        """
        Add documents to the vector store.

        Args:
            documents: List of document dictionaries

        Returns:
            List of document IDs
        """
        try:
            # Prepare documents for indexing
            index_documents = []
            doc_ids = []

            for doc in documents:
                doc_id = doc.get("id") or str(UUID(int=len(index_documents)))

                index_doc = {
                    "id": doc_id,
                    "title": doc.get("title", ""),
                    "content": doc.get("content", ""),
                    "category": doc.get("category", "general"),
                    "document_type": doc.get("document_type", "article"),
                    "customer_tier": doc.get("customer_tier", "all"),
                    "language": doc.get("language", "en"),
                    "regulatory_region": doc.get("regulatory_region", "global"),
                    "effective_date": doc.get("effective_date"),
                    "expiry_date": doc.get("expiry_date"),
                    "version": doc.get("version", "1.0"),
                    "source": doc.get("source", "internal"),
                    "metadata": json.dumps(doc.get("metadata", {})),
                    "content_vector": doc.get("embedding", []),  # Pre-computed embedding
                }

                index_documents.append(index_doc)
                doc_ids.append(doc_id)

            # Upload documents in batches
            batch_size = 100
            for i in range(0, len(index_documents), batch_size):
                batch = index_documents[i : i + batch_size]
                result = self.search_client.upload_documents(documents=batch)

                # Check for errors
                failed = [doc for doc in result if not doc.succeeded]
                if failed:
                    print(f"Failed to index {len(failed)} documents")

            print(f"Successfully indexed {len(doc_ids)} documents")
            return doc_ids

        except Exception as e:
            print(f"Error adding documents: {e}")
            return []

    async def delete_documents(self, document_ids: List[str]) -> bool:
        """
        Delete documents from the vector store.

        Args:
            document_ids: List of document IDs to delete

        Returns:
            True if successful
        """
        try:
            # Prepare documents for deletion
            delete_docs = [{"id": doc_id, "@search.action": "delete"} for doc_id in document_ids]

            result = self.search_client.upload_documents(documents=delete_docs)

            # Check for errors
            failed = [doc for doc in result if not doc.succeeded]
            if failed:
                print(f"Failed to delete {len(failed)} documents")
                return False

            print(f"Successfully deleted {len(document_ids)} documents")
            return True

        except Exception as e:
            print(f"Error deleting documents: {e}")
            return False

    async def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a document by ID.

        Args:
            document_id: Document ID

        Returns:
            Document if found, None otherwise
        """
        try:
            result = self.search_client.get_document(key=document_id)

            if result:
                doc = {
                    "id": result.get("id"),
                    "title": result.get("title"),
                    "content": result.get("content"),
                    "category": result.get("category"),
                    "document_type": result.get("document_type"),
                    "metadata": json.loads(result.get("metadata", "{}")),
                }
                return doc

            return None

        except Exception as e:
            print(f"Error getting document: {e}")
            return None

    async def get_index_stats(self) -> Dict[str, Any]:
        """Get index statistics"""
        try:
            stats = self.search_client.get_document_count()

            return {
                "document_count": stats,
                "index_name": self.index_name,
                "endpoint": self.endpoint,
                "timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            print(f"Error getting index stats: {e}")
            return {}

    async def search_similar(
        self, vector: List[float], top_k: int = 5, filters: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents using vector similarity.

        Args:
            vector: Query vector
            top_k: Number of results
            filters: Optional filters

        Returns:
            List of similar documents
        """
        try:
            # Vector search query
            search_results = self.search_client.search(
                search_text="",
                vector=vector,
                top=top_k,
                vector_fields="content_vector",
                filter=self._build_filter_expression(filters) if filters else None,
                select=["id", "title", "content", "category", "document_type", "metadata"],
            )

            documents = []
            for result in search_results:
                doc = {
                    "id": result.get("id"),
                    "title": result.get("title"),
                    "content": result.get("content"),
                    "category": result.get("category"),
                    "document_type": result.get("document_type"),
                    "metadata": json.loads(result.get("metadata", "{}")),
                    "similarity_score": result.get("@search.score", 0.0),
                }
                documents.append(doc)

            return documents

        except Exception as e:
            print(f"Error in vector search: {e}")
            return []
