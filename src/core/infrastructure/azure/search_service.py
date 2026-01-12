# Azure AI Search Integration
"""Azure AI Search client for vector storage and retrieval"""
import os
from typing import List, Dict, Any, Optional
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchField,
    VectorSearch,
    VectorSearchProfile,
    HnswAlgorithmConfiguration,
    SearchFieldDataType
)
from azure.core.credentials import AzureKeyCredential
import logging

logger = logging.getLogger(__name__)


class AzureSearchService:
    """Service for Azure AI Search operations"""
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        endpoint = config.get("endpoint") if config else os.getenv("AZURE_SEARCH_SERVICE_ENDPOINT")
        api_key = config.get("api_key") if config else os.getenv("AZURE_SEARCH_API_KEY")
        index_name = config.get("index_name") if config else os.getenv("AZURE_SEARCH_INDEX_NAME", "vectrabank-documents")
        
        self.credential = AzureKeyCredential(api_key)
        self.endpoint = endpoint
        self.index_name = index_name
        
        self.search_client = SearchClient(
            endpoint=endpoint,
            index_name=index_name,
            credential=self.credential
        )
        
        self.index_client = SearchIndexClient(
            endpoint=endpoint,
            credential=self.credential
        )
        
        logger.info(f"Azure Search Service initialized: {index_name}")
    
    def create_index(self):
        """Create search index with vector support"""
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SearchableField(name="content", type=SearchFieldDataType.String),
            SearchableField(name="title", type=SearchFieldDataType.String),
            SimpleField(name="document_type", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="category", type=SearchFieldDataType.String, filterable=True),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=1536,
                vector_search_profile_name="vector-profile"
            ),
            SimpleField(name="metadata", type=SearchFieldDataType.String)
        ]
        
        vector_search = VectorSearch(
            profiles=[VectorSearchProfile(name="vector-profile", algorithm_configuration_name="hnsw-config")],
            algorithms=[HnswAlgorithmConfiguration(name="hnsw-config")]
        )
        
        index = SearchIndex(name=self.index_name, fields=fields, vector_search=vector_search)
        self.index_client.create_or_update_index(index)
        logger.info(f"Index created: {self.index_name}")
    
    async def search(
        self,
        query: str,
        vector: Optional[List[float]] = None,
        top: int = 5,
        filters: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Search documents"""
        try:
            if vector:
                results = self.search_client.search(
                    search_text=query,
                    vector_queries=[{"vector": vector, "k": top, "fields": "content_vector"}],
                    filter=filters,
                    top=top
                )
            else:
                results = self.search_client.search(
                    search_text=query,
                    filter=filters,
                    top=top
                )
            
            return [
                {
                    "id": doc.get("id"),
                    "content": doc.get("content"),
                    "title": doc.get("title"),
                    "score": doc.get("@search.score"),
                    "document_type": doc.get("document_type"),
                    "category": doc.get("category")
                }
                for doc in results
            ]
        except Exception as e:
            logger.error(f"Search error: {e}")
            return []
    
    async def upload_documents(self, documents: List[Dict[str, Any]]) -> bool:
        """Upload documents to index"""
        try:
            self.search_client.upload_documents(documents)
            logger.info(f"Uploaded {len(documents)} documents")
            return True
        except Exception as e:
            logger.error(f"Upload error: {e}")
            return False
