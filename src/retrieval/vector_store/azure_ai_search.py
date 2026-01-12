# Azure AI Search vector store
"""
Azure AI Search implementation for banking vector storage.
Provides hybrid search, filtering, and semantic search capabilities.
"""

from typing import List, Dict, Any, Optional, Union
import json
import logging
from datetime import datetime
from dataclasses import dataclass, asdict
from enum import Enum
import uuid

from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SearchField,
    SearchFieldDataType,
    SimpleField,
    SearchableField,
    VectorSearch,
    VectorSearchAlgorithmConfiguration,
    HnswAlgorithmConfiguration,
    ExhaustiveKnnAlgorithmConfiguration,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    ScoringProfile,
    TextWeights,
    FreshnessScoringFunction,
    MagnitudeScoringFunction,
    DistanceScoringFunction,
    TagScoringFunction,
    ScoringFunctionAggregation
)

logger = logging.getLogger(__name__)


class SearchFieldType(Enum):
    """Field types for search index"""
    STRING = "Edm.String"
    INT32 = "Edm.Int32"
    INT64 = "Edm.Int64"
    DOUBLE = "Edm.Double"
    BOOLEAN = "Edm.Boolean"
    DATETIME_OFFSET = "Edm.DateTimeOffset"
    GEOGRAPHY_POINT = "Edm.GeographyPoint"
    COMPLEX = "Edm.ComplexType"
    SINGLETON = "Collection(Edm.ComplexType)"


@dataclass
class BankingIndexSchema:
    """Schema definition for banking search index"""
    
    @staticmethod
    def get_fields() -> List[SearchField]:
        """Get search fields for banking documents"""
        return [
            # Key fields
            SimpleField(
                name="id",
                type=SearchFieldDataType.String,
                key=True,
                filterable=True,
                sortable=True,
                facetable=True
            ),
            SimpleField(
                name="document_id",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
                facetable=True
            ),
            
            # Content fields
            SearchableField(
                name="content",
                type=SearchFieldDataType.String,
                searchable=True,
                analyzer_name="en.microsoft"
            ),
            SimpleField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=1536,
                vector_search_configuration="vector-config"
            ),
            
            # Metadata fields
            SimpleField(
                name="title",
                type=SearchFieldDataType.String,
                searchable=True,
                filterable=True,
                sortable=True
            ),
            SimpleField(
                name="document_type",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
                facetable=True
            ),
            SimpleField(
                name="product_type",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
                facetable=True
            ),
            SimpleField(
                name="region",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
                facetable=True
            ),
            SimpleField(
                name="jurisdiction",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True
            ),
            
            # Security fields
            SimpleField(
                name="confidentiality_level",
                type=SearchFieldDataType.String,
                filterable=True,
                sortable=True,
                facetable=True
            ),
            SimpleField(
                name="contains_pii",
                type=SearchFieldDataType.Boolean,
                filterable=True,
                facetable=True
            ),
            
            # Date fields
            SimpleField(
                name="created_date",
                type=SearchFieldDataType.DateTimeOffset,
                filterable=True,
                sortable=True
            ),
            SimpleField(
                name="effective_date",
                type=SearchFieldDataType.DateTimeOffset,
                filterable=True,
                sortable=True
            ),
            SimpleField(
                name="expiration_date",
                type=SearchFieldDataType.DateTimeOffset,
                filterable=True,
                sortable=True
            ),
            
            # Chunk metadata
            SimpleField(
                name="chunk_index",
                type=SearchFieldDataType.Int32,
                filterable=True,
                sortable=True
            ),
            SimpleField(
                name="total_chunks",
                type=SearchFieldDataType.Int32,
                filterable=True
            ),
            SimpleField(
                name="source_path",
                type=SearchFieldDataType.String,
                filterable=True
            ),
            
            # Statistics
            SimpleField(
                name="word_count",
                type=SearchFieldDataType.Int32,
                filterable=True
            ),
            SimpleField(
                name="embedding_model",
                type=SearchFieldDataType.String
            ),
            
            # Custom metadata (stored as JSON string)
            SimpleField(
                name="custom_metadata",
                type=SearchFieldDataType.String,
                searchable=False
            )
        ]
    
    @staticmethod
    def get_vector_config() -> VectorSearch:
        """Get vector search configuration"""
        return VectorSearch(
            algorithm_configurations=[
                VectorSearchAlgorithmConfiguration(
                    name="vector-config",
                    kind="hnsw",
                    hnsw_parameters=HnswAlgorithmConfiguration(
                        m=4,
                        ef_construction=400,
                        ef_search=500,
                        metric="cosine"
                    )
                ),
                VectorSearchAlgorithmConfiguration(
                    name="exhaustive-config",
                    kind="exhaustiveKnn",
                    exhaustive_knn_parameters=ExhaustiveKnnAlgorithmConfiguration(
                        metric="cosine"
                    )
                )
            ]
        )
    
    @staticmethod
    def get_semantic_config() -> SemanticSearch:
        """Get semantic search configuration"""
        return SemanticSearch(
            configurations=[
                SemanticConfiguration(
                    name="banking-semantic-config",
                    prioritized_fields=SemanticPrioritizedFields(
                        title_field=SemanticField(field_name="title"),
                        content_fields=[
                            SemanticField(field_name="content")
                        ]
                    )
                )
            ]
        )
    
    @staticmethod
    def get_scoring_profiles() -> List[ScoringProfile]:
        """Get scoring profiles for banking documents"""
        return [
            ScoringProfile(
                name="recency-boost",
                functions=[
                    FreshnessScoringFunction(
                        field_name="effective_date",
                        boost=100,
                        interpolation="linear",
                        freshness= {
                            "boostingDuration": "P365D"  # 1 year
                        }
                    )
                ],
                function_aggregation=ScoringFunctionAggregation.sum
            ),
            ScoringProfile(
                name="product-relevance",
                functions=[
                    TagScoringFunction(
                        field_name="product_type",
                        tags="checking,savings,loan",
                        boost=50,
                        interpolation="constant"
                    )
                ]
            ),
            ScoringProfile(
                name="confidentiality-penalty",
                functions=[
                    MagnitudeScoringFunction(
                        field_name="confidentiality_level",
                        boost=-20,
                        parameters={
                            "boostingRangeStart": 0,
                            "boostingRangeEnd": 2,
                            "constantBoostBeyondRange": False
                        },
                        interpolation="constant"
                    )
                ]
            )
        ]


class AzureAISearchClient:
    """Client for Azure AI Search operations"""
    
    def __init__(
        self,
        service_endpoint: str,
        api_key: str,
        index_name: str = "banking-documents"
    ):
        self.service_endpoint = service_endpoint
        self.api_key = api_key
        self.index_name = index_name
        
        # Create clients
        credential = AzureKeyCredential(api_key)
        self.index_client = SearchIndexClient(
            endpoint=service_endpoint,
            credential=credential
        )
        self.search_client = SearchClient(
            endpoint=service_endpoint,
            index_name=index_name,
            credential=credential
        )
        
        logger.info(f"Azure AI Search client initialized for index: {index_name}")
    
    def create_index(self, force_recreate: bool = False) -> bool:
        """Create or update the search index"""
        try:
            # Check if index exists
            existing_indexes = [idx.name for idx in self.index_client.list_indexes()]
            
            if self.index_name in existing_indexes:
                if force_recreate:
                    logger.info(f"Deleting existing index: {self.index_name}")
                    self.index_client.delete_index(self.index_name)
                else:
                    logger.info(f"Index {self.index_name} already exists")
                    return True
            
            # Create new index
            index = SearchIndex(
                name=self.index_name,
                fields=BankingIndexSchema.get_fields(),
                vector_search=BankingIndexSchema.get_vector_config(),
                semantic_search=BankingIndexSchema.get_semantic_config(),
                scoring_profiles=BankingIndexSchema.get_scoring_profiles(),
                default_scoring_profile="recency-boost",
                cors_options=None
            )
            
            self.index_client.create_index(index)
            logger.info(f"Successfully created index: {self.index_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating index: {e}")
            raise
    
    def upload_documents(
        self,
        documents: List[Dict[str, Any]],
        batch_size: int = 100
    ) -> Dict[str, Any]:
        """Upload documents to search index"""
        try:
            total_documents = len(documents)
            successful_uploads = 0
            failed_uploads = 0
            errors = []
            
            for i in range(0, total_documents, batch_size):
                batch = documents[i:i + batch_size]
                
                try:
                    # Ensure each document has an ID
                    for doc in batch:
                        if 'id' not in doc:
                            doc['id'] = str(uuid.uuid4())
                    
                    # Upload batch
                    result = self.search_client.upload_documents(documents=batch)
                    
                    # Check results
                    for r in result:
                        if r.succeeded:
                            successful_uploads += 1
                        else:
                            failed_uploads += 1
                            errors.append({
                                'key': r.key,
                                'error': r.error_message,
                                'status_code': r.status_code
                            })
                    
                    logger.info(f"Uploaded batch {i//batch_size + 1}: "
                              f"{len(batch)} documents")
                    
                except Exception as e:
                    logger.error(f"Error uploading batch {i//batch_size + 1}: {e}")
                    failed_uploads += len(batch)
                    errors.append({
                        'batch': i//batch_size + 1,
                        'error': str(e)
                    })
            
            return {
                'total_documents': total_documents,
                'successful_uploads': successful_uploads,
                'failed_uploads': failed_uploads,
                'errors': errors
            }
            
        except Exception as e:
            logger.error(f"Error in upload_documents: {e}")
            raise
    
    def search(
        self,
        query: str,
        vector_query: Optional[List[float]] = None,
        filter_expression: Optional[str] = None,
        top: int = 10,
        include_total_count: bool = True,
        use_semantic_search: bool = True,
        scoring_profile: Optional[str] = None
    ) -> Dict[str, Any]:
        """Search documents with hybrid search"""
        try:
            search_results = []
            search_time = None
            
            # Prepare search parameters
            search_params = {
                'top': top,
                'include_total_count': include_total_count,
                'filter': filter_expression,
                'scoring_profile': scoring_profile
            }
            
            if use_semantic_search and not vector_query:
                # Use semantic search for text queries
                search_params['semantic_configuration_name'] = "banking-semantic-config"
                search_params['query_type'] = 'semantic'
                search_params['query_language'] = 'en-US'
                search_params['semantic_fields'] = 'content,title'
            
            # Execute search
            if vector_query:
                # Vector search
                results = self.search_client.search(
                    search_text=query,
                    vector_queries=[{
                        "kind": "vector",
                        "vector": vector_query,
                        "fields": "content_vector",
                        "k": top
                    }],
                    **search_params
                )
            else:
                # Text search
                results = self.search_client.search(
                    search_text=query,
                    **search_params
                )
            
            # Process results
            for result in results:
                search_results.append({
                    'score': result['@search.score'],
                    'reranker_score': result.get('@search.reranker_score'),
                    'content': result.get('content'),
                    'title': result.get('title'),
                    'document_type': result.get('document_type'),
                    'product_type': result.get('product_type'),
                    'confidentiality_level': result.get('confidentiality_level'),
                    'source_path': result.get('source_path'),
                    'chunk_index': result.get('chunk_index'),
                    'metadata': json.loads(result.get('custom_metadata', '{}'))
                })
            
            return {
                'results': search_results,
                'total_count': results.get_count() if include_total_count else None,
                'query_time': search_time
            }
            
        except Exception as e:
            logger.error(f"Error in search: {e}")
            raise
    
    def hybrid_search(
        self,
        query: str,
        query_vector: List[float],
        filter_expression: Optional[str] = None,
        top: int = 10,
        vector_weight: float = 0.7,
        text_weight: float = 0.3
    ) -> Dict[str, Any]:
        """Perform hybrid search combining vector and text search"""
        try:
            # Get vector search results
            vector_results = self.search(
                query="",
                vector_query=query_vector,
                filter_expression=filter_expression,
                top=top * 2,  # Get more for reranking
                include_total_count=False,
                use_semantic_search=False
            )
            
            # Get text search results
            text_results = self.search(
                query=query,
                vector_query=None,
                filter_expression=filter_expression,
                top=top * 2,
                include_total_count=False,
                use_semantic_search=True
            )
            
            # Combine and rerank results
            combined_results = self._combine_results(
                vector_results['results'],
                text_results['results'],
                vector_weight,
                text_weight
            )
            
            # Sort by combined score
            combined_results.sort(key=lambda x: x['combined_score'], reverse=True)
            
            # Return top results
            return {
                'results': combined_results[:top],
                'total_count': len(combined_results),
                'vector_count': len(vector_results['results']),
                'text_count': len(text_results['results'])
            }
            
        except Exception as e:
            logger.error(f"Error in hybrid_search: {e}")
            raise
    
    def _combine_results(
        self,
        vector_results: List[Dict[str, Any]],
        text_results: List[Dict[str, Any]],
        vector_weight: float,
        text_weight: float
    ) -> List[Dict[str, Any]]:
        """Combine and rerank results from vector and text search"""
        # Create a map of document IDs to results
        results_map = {}
        
        # Process vector results
        for i, result in enumerate(vector_results):
            doc_id = result.get('metadata', {}).get('document_id') or result.get('source_path', '')
            if doc_id not in results_map:
                results_map[doc_id] = {
                    'content': result.get('content'),
                    'title': result.get('title'),
                    'metadata': result.get('metadata', {}),
                    'vector_score': result.get('score', 0),
                    'text_score': 0,
                    'source_path': result.get('source_path')
                }
            else:
                # Keep highest vector score
                results_map[doc_id]['vector_score'] = max(
                    results_map[doc_id]['vector_score'],
                    result.get('score', 0)
                )
        
        # Process text results
        for i, result in enumerate(text_results):
            doc_id = result.get('metadata', {}).get('document_id') or result.get('source_path', '')
            if doc_id in results_map:
                results_map[doc_id]['text_score'] = result.get('score', 0)
            else:
                results_map[doc_id] = {
                    'content': result.get('content'),
                    'title': result.get('title'),
                    'metadata': result.get('metadata', {}),
                    'vector_score': 0,
                    'text_score': result.get('score', 0),
                    'source_path': result.get('source_path')
                }
        
        # Calculate combined scores
        combined_results = []
        for doc_id, result in results_map.items():
            combined_score = (
                result['vector_score'] * vector_weight +
                result['text_score'] * text_weight
            )
            
            combined_results.append({
                'document_id': doc_id,
                'content': result['content'],
                'title': result['title'],
                'metadata': result['metadata'],
                'vector_score': result['vector_score'],
                'text_score': result['text_score'],
                'combined_score': combined_score,
                'source_path': result['source_path']
            })
        
        return combined_results
    
    def delete_document(self, document_id: str) -> bool:
        """Delete a document from the index"""
        try:
            result = self.search_client.delete_documents(
                documents=[{"id": document_id}]
            )
            return result[0].succeeded
        except Exception as e:
            logger.error(f"Error deleting document {document_id}: {e}")
            return False
    
    def get_index_stats(self) -> Dict[str, Any]:
        """Get index statistics"""
        try:
            stats = self.search_client.get_document_count()
            
            return {
                'document_count': stats,
                'index_name': self.index_name,
                'service_endpoint': self.service_endpoint
            }
        except Exception as e:
            logger.error(f"Error getting index stats: {e}")
            raise
    
    def create_filter_expression(
        self,
        document_type: Optional[str] = None,
        product_type: Optional[str] = None,
        region: Optional[str] = None,
        confidentiality_level: Optional[str] = None,
        min_effective_date: Optional[datetime] = None,
        max_effective_date: Optional[datetime] = None
    ) -> str:
        """Create OData filter expression"""
        filters = []
        
        if document_type:
            filters.append(f"document_type eq '{document_type}'")
        
        if product_type:
            filters.append(f"product_type eq '{product_type}'")
        
        if region:
            filters.append(f"region eq '{region}'")
        
        if confidentiality_level:
            filters.append(f"confidentiality_level eq '{confidentiality_level}'")
        
        if min_effective_date:
            filters.append(f"effective_date ge {min_effective_date.isoformat()}")
        
        if max_effective_date:
            filters.append(f"effective_date le {max_effective_date.isoformat()}")
        
        return " and ".join(filters) if filters else ""