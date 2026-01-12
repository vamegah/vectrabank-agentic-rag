"""
Cosmos DB vector store implementation for banking RAG system.
Provides vector storage, similarity search, and metadata management using Azure Cosmos DB.
"""

from typing import List, Dict, Any, Optional, Union, Tuple
import json
import logging
import uuid
from datetime import datetime
from dataclasses import dataclass, asdict, field
from enum import Enum
import numpy as np
from numpy.linalg import norm
import asyncio

from azure.cosmos import CosmosClient, PartitionKey, exceptions
from azure.cosmos.aio import CosmosClient as AsyncCosmosClient
from azure.core.exceptions import AzureError

logger = logging.getLogger(__name__)


class VectorIndexType(Enum):
    """Types of vector indexes supported"""

    FLAT = "flat"
    IVF_FLAT = "ivf_flat"
    IVF_PQ = "ivf_pq"
    HNSW = "hnsw"


@dataclass
class CosmosDBConfig:
    """Configuration for Cosmos DB"""

    endpoint: str
    key: str
    database_name: str = "vectrabank"
    container_name: str = "banking_vectors"
    partition_key: str = "/document_type"
    vector_dimension: int = 1536
    indexing_policy: Dict[str, Any] = None
    vector_index_config: Dict[str, Any] = None

    def __post_init__(self):
        if self.indexing_policy is None:
            self.indexing_policy = {
                "indexingMode": "consistent",
                "automatic": True,
                "includedPaths": [{"path": "/*"}],
                "excludedPaths": [{"path": "/content_vector/*"}, {"path": "/_etag/?"}],
            }

        if self.vector_index_config is None:
            self.vector_index_config = {
                "indexType": VectorIndexType.HNSW.value,
                "dataType": "float32",
                "dimensions": self.vector_dimension,
                "distanceFunction": "cosine",
                "hnswConfig": {"m": 16, "efConstruction": 100, "efSearch": 100, "metric": "cosine"},
            }


@dataclass
class VectorDocument:
    """Document structure for vector storage"""

    id: str
    content: str
    content_vector: List[float]
    document_type: str
    document_id: str
    title: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    embedding_model: Optional[str] = None
    chunk_index: Optional[int] = None
    total_chunks: Optional[int] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    similarity_score: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        result = asdict(self)
        # Ensure content_vector is properly formatted
        result["content_vector"] = [float(v) for v in result["content_vector"]]
        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VectorDocument":
        """Create from dictionary"""
        # Ensure content_vector is list of floats
        if "content_vector" in data and isinstance(data["content_vector"], str):
            data["content_vector"] = json.loads(data["content_vector"])
        return cls(**data)


class CosmosDBVectorStore:
    """Cosmos DB vector store implementation"""

    def __init__(self, config: CosmosDBConfig):
        self.config = config

        # Initialize Cosmos DB client
        self.client = CosmosClient(url=config.endpoint, credential=config.key)

        # Async client for async operations
        self.async_client = None

        # Database and container references
        self.database = None
        self.container = None

        # Initialize connection
        self._initialize()

        logger.info(
            f"Cosmos DB vector store initialized: {config.database_name}/{config.container_name}"
        )

    def _initialize(self) -> None:
        """Initialize database and container"""
        try:
            # Create or get database
            self.database = self._get_or_create_database()

            # Create or get container with vector indexing
            self.container = self._get_or_create_container()

            logger.info("Cosmos DB initialization successful")

        except Exception as e:
            logger.error(f"Error initializing Cosmos DB: {e}")
            raise

    def _get_or_create_database(self):
        """Get or create database"""
        try:
            database = self.client.get_database_client(self.config.database_name)
            database.read()
            logger.info(f"Database found: {self.config.database_name}")
            return database
        except exceptions.CosmosResourceNotFoundError:
            logger.info(f"Creating database: {self.config.database_name}")
            return self.client.create_database(
                id=self.config.database_name, offer_throughput=400  # Default RU/s
            )

    def _get_or_create_container(self):
        """Get or create container with vector indexing"""
        try:
            container = self.database.get_container_client(self.config.container_name)
            container.read()
            logger.info(f"Container found: {self.config.container_name}")

            # Update indexing policy if needed
            self._update_indexing_policy(container)

            return container

        except exceptions.CosmosResourceNotFoundError:
            logger.info(f"Creating container: {self.config.container_name}")

            # Create container with vector indexing
            container_properties = {
                "id": self.config.container_name,
                "partitionKey": PartitionKey(path=self.config.partition_key),
                "indexingPolicy": self.config.indexing_policy,
                "vectorEmbeddingPolicy": {
                    "vectorEmbeddings": [
                        {
                            "path": "/content_vector",
                            "dataType": self.config.vector_index_config["dataType"],
                            "dimensions": self.config.vector_index_config["dimensions"],
                            "distanceFunction": self.config.vector_index_config["distanceFunction"],
                        }
                    ]
                },
            }

            return self.database.create_container(**container_properties)

    def _update_indexing_policy(self, container) -> None:
        """Update container indexing policy if needed"""
        try:
            current_policy = container.read()

            # Check if vector embedding policy exists
            if "vectorEmbeddingPolicy" not in current_policy:
                logger.info("Updating container with vector embedding policy")

                # Replace container with updated policy
                container.delete_container()

                # Recreate with vector policy
                container_properties = {
                    "id": self.config.container_name,
                    "partitionKey": PartitionKey(path=self.config.partition_key),
                    "indexingPolicy": self.config.indexing_policy,
                    "vectorEmbeddingPolicy": {
                        "vectorEmbeddings": [
                            {
                                "path": "/content_vector",
                                "dataType": self.config.vector_index_config["dataType"],
                                "dimensions": self.config.vector_index_config["dimensions"],
                                "distanceFunction": self.config.vector_index_config[
                                    "distanceFunction"
                                ],
                            }
                        ]
                    },
                }

                self.container = self.database.create_container(**container_properties)

        except Exception as e:
            logger.warning(f"Could not update indexing policy: {e}")

    async def _get_async_client(self) -> AsyncCosmosClient:
        """Get async Cosmos DB client"""
        if self.async_client is None:
            self.async_client = AsyncCosmosClient(
                url=self.config.endpoint, credential=self.config.key
            )
        return self.async_client

    def store_document(self, document: VectorDocument) -> str:
        """Store a single document"""
        try:
            # Prepare document data
            doc_data = document.to_dict()

            # Add timestamps if not present
            current_time = datetime.utcnow().isoformat()
            if not doc_data.get("created_at"):
                doc_data["created_at"] = current_time
            doc_data["updated_at"] = current_time

            # Store in Cosmos DB
            response = self.container.create_item(doc_data)

            logger.debug(f"Document stored: {document.id}")
            return document.id

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error storing document {document.id}: {e}")
            raise

    def store_documents_batch(self, documents: List[VectorDocument]) -> Dict[str, Any]:
        """Store multiple documents in batch"""
        results = {"total": len(documents), "successful": 0, "failed": 0, "errors": []}

        for document in documents:
            try:
                self.store_document(document)
                results["successful"] += 1
            except Exception as e:
                results["failed"] += 1
                results["errors"].append({"document_id": document.id, "error": str(e)})

        logger.info(f"Batch store complete: {results['successful']}/{results['total']} successful")
        return results

    async def store_documents_batch_async(self, documents: List[VectorDocument]) -> Dict[str, Any]:
        """Store multiple documents asynchronously"""
        results = {"total": len(documents), "successful": 0, "failed": 0, "errors": []}

        async_client = await self._get_async_client()
        database = async_client.get_database_client(self.config.database_name)
        container = database.get_container_client(self.config.container_name)

        tasks = []
        for document in documents:
            doc_data = document.to_dict()
            current_time = datetime.utcnow().isoformat()

            if not doc_data.get("created_at"):
                doc_data["created_at"] = current_time
            doc_data["updated_at"] = current_time

            tasks.append(container.create_item(doc_data))

        # Execute all tasks
        for i, task in enumerate(asyncio.as_completed(tasks)):
            try:
                await task
                results["successful"] += 1
            except Exception as e:
                results["failed"] += 1
                results["errors"].append({"document_id": documents[i].id, "error": str(e)})

        return results

    def similarity_search(
        self,
        query_vector: List[float],
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        document_type: Optional[str] = None,
        min_score: float = 0.0,
    ) -> List[VectorDocument]:
        """Perform similarity search with optional filters"""
        try:
            # Build query
            query = self._build_similarity_query(query_vector, top_k, filters, document_type)

            # Execute query
            items = list(
                self.container.query_items(
                    query=query, enable_cross_partition_query=document_type is None
                )
            )

            # Convert to VectorDocument objects and filter by score
            documents = []
            for item in items:
                doc = VectorDocument.from_dict(item)

                # Calculate similarity score if not provided
                if doc.similarity_score is None:
                    doc.similarity_score = self._calculate_cosine_similarity(
                        query_vector, doc.content_vector
                    )

                # Apply minimum score filter
                if doc.similarity_score >= min_score:
                    documents.append(doc)

            # Sort by similarity score
            documents.sort(key=lambda x: x.similarity_score, reverse=True)

            return documents[:top_k]

        except Exception as e:
            logger.error(f"Error in similarity search: {e}")
            return []

    def _build_similarity_query(
        self,
        query_vector: List[float],
        top_k: int,
        filters: Optional[Dict[str, Any]],
        document_type: Optional[str],
    ) -> str:
        """Build Cosmos DB SQL query for similarity search"""
        # Start with SELECT
        query_parts = [
            "SELECT TOP @top_k c.id, c.content, c.content_vector, c.document_type,",
            "c.document_id, c.title, c.metadata, c.embedding_model,",
            "c.chunk_index, c.total_chunks, c.created_at, c.updated_at",
        ]

        # Add vector distance
        vector_str = ", ".join(str(v) for v in query_vector)
        query_parts.append(
            f", VectorDistance(c.content_vector, [{vector_str}]) AS similarity_score"
        )

        query_parts.append("FROM c")

        # Add WHERE clause
        where_conditions = []

        # Document type filter
        if document_type:
            where_conditions.append(f"c.document_type = '{document_type}'")

        # Additional filters
        if filters:
            for key, value in filters.items():
                if isinstance(value, list):
                    # IN clause for lists
                    values_str = ", ".join(f"'{v}'" for v in value)
                    where_conditions.append(f"c.{key} IN ({values_str})")
                else:
                    where_conditions.append(f"c.{key} = '{value}'")

        # Add WHERE clause if conditions exist
        if where_conditions:
            query_parts.append("WHERE " + " AND ".join(where_conditions))

        # Order by similarity
        query_parts.append(
            "ORDER BY VectorDistance(c.content_vector, [{vector}])".format(vector=vector_str)
        )

        query = " ".join(query_parts)

        # Replace vector placeholder
        query = query.replace("[{vector}]", vector_str)

        logger.debug(f"Generated query: {query[:200]}...")
        return query

    def _calculate_cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        try:
            arr1 = np.array(vec1)
            arr2 = np.array(vec2)

            # Ensure vectors are normalized
            norm1 = norm(arr1)
            norm2 = norm(arr2)

            if norm1 == 0 or norm2 == 0:
                return 0.0

            similarity = np.dot(arr1, arr2) / (norm1 * norm2)
            return float(similarity)

        except Exception as e:
            logger.error(f"Error calculating cosine similarity: {e}")
            return 0.0

    def hybrid_search(
        self,
        query: str,
        query_vector: List[float],
        top_k: int = 10,
        text_weight: float = 0.3,
        vector_weight: float = 0.7,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[VectorDocument]:
        """Perform hybrid search combining text and vector search"""
        try:
            # Get vector search results
            vector_results = self.similarity_search(
                query_vector=query_vector,
                top_k=top_k * 2,  # Get more for reranking
                filters=filters,
            )

            # Get text search results
            text_results = self.text_search(query=query, top_k=top_k * 2, filters=filters)

            # Combine and rerank results
            combined_results = self._combine_hybrid_results(
                vector_results, text_results, vector_weight, text_weight
            )

            return combined_results[:top_k]

        except Exception as e:
            logger.error(f"Error in hybrid search: {e}")
            return []

    def text_search(
        self,
        query: str,
        top_k: int = 10,
        filters: Optional[Dict[str, Any]] = None,
        search_fields: List[str] = None,
    ) -> List[VectorDocument]:
        """Perform text-based search"""
        try:
            if search_fields is None:
                search_fields = ["content", "title"]

            # Build WHERE conditions
            where_conditions = []

            # Text search conditions
            search_conditions = []
            for field in search_fields:
                search_conditions.append(f"CONTAINS(c.{field}, @query, true)")

            if search_conditions:
                where_conditions.append("(" + " OR ".join(search_conditions) + ")")

            # Additional filters
            if filters:
                for key, value in filters.items():
                    if isinstance(value, list):
                        values_str = ", ".join(f"'{v}'" for v in value)
                        where_conditions.append(f"c.{key} IN ({values_str})")
                    else:
                        where_conditions.append(f"c.{key} = '{value}'")

            # Build query
            query_parts = [
                "SELECT TOP @top_k c.id, c.content, c.content_vector, c.document_type,",
                "c.document_id, c.title, c.metadata, c.embedding_model,",
                "c.chunk_index, c.total_chunks, c.created_at, c.updated_at",
            ]
            query_parts.append("FROM c")

            if where_conditions:
                query_parts.append("WHERE " + " AND ".join(where_conditions))

            query_str = " ".join(query_parts)

            # Execute query
            parameters = [{"name": "@top_k", "value": top_k}, {"name": "@query", "value": query}]

            items = list(
                self.container.query_items(
                    query=query_str, parameters=parameters, enable_cross_partition_query=True
                )
            )

            # Convert to VectorDocument objects
            documents = [VectorDocument.from_dict(item) for item in items]

            return documents

        except Exception as e:
            logger.error(f"Error in text search: {e}")
            return []

    def _combine_hybrid_results(
        self,
        vector_results: List[VectorDocument],
        text_results: List[VectorDocument],
        vector_weight: float,
        text_weight: float,
    ) -> List[VectorDocument]:
        """Combine and rerank hybrid search results"""
        # Create map of document IDs to results
        result_map = {}

        # Process vector results
        for doc in vector_results:
            result_map[doc.id] = {
                "document": doc,
                "vector_score": doc.similarity_score or 0,
                "text_score": 0,
                "combined_score": 0,
            }

        # Process text results
        for i, doc in enumerate(text_results):
            if doc.id in result_map:
                # Document found in both searches
                result_map[doc.id]["text_score"] = 1.0 / (i + 1)  # Position-based score
            else:
                # Document only in text search
                result_map[doc.id] = {
                    "document": doc,
                    "vector_score": 0,
                    "text_score": 1.0 / (i + 1),
                    "combined_score": 0,
                }

        # Calculate combined scores
        for doc_id, scores in result_map.items():
            combined_score = (
                scores["vector_score"] * vector_weight + scores["text_score"] * text_weight
            )
            scores["combined_score"] = combined_score
            scores["document"].similarity_score = combined_score

        # Convert to list and sort
        combined_results = [scores["document"] for scores in result_map.values()]
        combined_results.sort(key=lambda x: x.similarity_score, reverse=True)

        return combined_results

    def get_document(
        self, document_id: str, partition_key: Optional[str] = None
    ) -> Optional[VectorDocument]:
        """Get a single document by ID"""
        try:
            if partition_key:
                item = self.container.read_item(item=document_id, partition_key=partition_key)
            else:
                # Try to read without partition key (slower)
                item = self.container.read_item(
                    item=document_id, partition_key=document_id  # Use ID as partition key
                )

            return VectorDocument.from_dict(item)

        except exceptions.CosmosResourceNotFoundError:
            logger.warning(f"Document not found: {document_id}")
            return None
        except Exception as e:
            logger.error(f"Error getting document {document_id}: {e}")
            return None

    def update_document(self, document: VectorDocument) -> bool:
        """Update an existing document"""
        try:
            # Prepare document data
            doc_data = document.to_dict()
            doc_data["updated_at"] = datetime.utcnow().isoformat()

            # Update in Cosmos DB
            self.container.upsert_item(doc_data)

            logger.debug(f"Document updated: {document.id}")
            return True

        except Exception as e:
            logger.error(f"Error updating document {document.id}: {e}")
            return False

    def delete_document(self, document_id: str, partition_key: Optional[str] = None) -> bool:
        """Delete a document"""
        try:
            if partition_key:
                self.container.delete_item(item=document_id, partition_key=partition_key)
            else:
                # Try to delete without partition key
                self.container.delete_item(item=document_id, partition_key=document_id)

            logger.debug(f"Document deleted: {document_id}")
            return True

        except exceptions.CosmosResourceNotFoundError:
            logger.warning(f"Document not found for deletion: {document_id}")
            return False
        except Exception as e:
            logger.error(f"Error deleting document {document_id}: {e}")
            return False

    def delete_documents_by_filter(
        self, filters: Dict[str, Any], batch_size: int = 100
    ) -> Dict[str, Any]:
        """Delete documents matching filter criteria"""
        results = {"total_deleted": 0, "errors": []}

        try:
            # Build query to find documents to delete
            where_conditions = []
            for key, value in filters.items():
                if isinstance(value, list):
                    values_str = ", ".join(f"'{v}'" for v in value)
                    where_conditions.append(f"c.{key} IN ({values_str})")
                else:
                    where_conditions.append(f"c.{key} = '{value}'")

            query = "SELECT c.id, c.document_type FROM c"
            if where_conditions:
                query += " WHERE " + " AND ".join(where_conditions)

            # Get documents to delete
            items_to_delete = list(
                self.container.query_items(query=query, enable_cross_partition_query=True)
            )

            # Delete in batches
            for i in range(0, len(items_to_delete), batch_size):
                batch = items_to_delete[i : i + batch_size]

                for item in batch:
                    try:
                        self.container.delete_item(
                            item=item["id"], partition_key=item["document_type"]
                        )
                        results["total_deleted"] += 1
                    except Exception as e:
                        results["errors"].append({"document_id": item["id"], "error": str(e)})

                logger.info(f"Deleted batch {i//batch_size + 1}: {len(batch)} documents")

            logger.info(f"Total documents deleted: {results['total_deleted']}")
            return results

        except Exception as e:
            logger.error(f"Error deleting documents by filter: {e}")
            results["errors"].append({"error": str(e)})
            return results

    def get_statistics(self) -> Dict[str, Any]:
        """Get container statistics"""
        try:
            # Get container properties
            container_props = self.container.read()

            # Get document count
            query = "SELECT VALUE COUNT(1) FROM c"
            count_result = list(
                self.container.query_items(query=query, enable_cross_partition_query=True)
            )
            document_count = count_result[0] if count_result else 0

            # Get document type distribution
            type_query = """
            SELECT c.document_type, COUNT(1) as count 
            FROM c 
            GROUP BY c.document_type
            """
            type_results = list(
                self.container.query_items(query=type_query, enable_cross_partition_query=True)
            )

            return {
                "container_name": self.config.container_name,
                "database_name": self.config.database_name,
                "partition_key": self.config.partition_key,
                "total_documents": document_count,
                "document_type_distribution": type_results,
                "indexing_policy": container_props.get("indexingPolicy", {}),
                "vector_embedding_policy": container_props.get("vectorEmbeddingPolicy", {}),
                "last_modified": container_props.get("_ts", None),
                "resource_id": container_props.get("_rid", None),
            }

        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
            return {"error": str(e)}

    def create_vector_index(self, index_config: Dict[str, Any] = None) -> bool:
        """Create or update vector index configuration"""
        try:
            if index_config is None:
                index_config = self.config.vector_index_config

            # Read current container properties
            container_props = self.container.read()

            # Update vector embedding policy
            container_props["vectorEmbeddingPolicy"] = {
                "vectorEmbeddings": [
                    {
                        "path": "/content_vector",
                        "dataType": index_config["dataType"],
                        "dimensions": index_config["dimensions"],
                        "distanceFunction": index_config["distanceFunction"],
                    }
                ]
            }

            # Replace container with updated policy
            self.container.replace_container(container_props)

            logger.info("Vector index configuration updated")
            return True

        except Exception as e:
            logger.error(f"Error creating vector index: {e}")
            return False

    def optimize_for_query(
        self, query_patterns: List[Dict[str, Any]], sample_queries: int = 100
    ) -> Dict[str, Any]:
        """
        Optimize vector store based on query patterns

        Args:
            query_patterns: List of query patterns with weights
            sample_queries: Number of sample queries to analyze
        """
        optimization_report = {
            "analysis_date": datetime.utcnow().isoformat(),
            "recommendations": [],
            "current_config": self.config.vector_index_config,
            "optimized_config": None,
        }

        try:
            # Analyze query patterns
            avg_vector_dimension = 0
            query_types = set()

            for pattern in query_patterns:
                query_types.add(pattern.get("type", "unknown"))
                avg_vector_dimension += pattern.get("vector_dimension", 0)

            if query_patterns:
                avg_vector_dimension /= len(query_patterns)

            # Generate recommendations
            recommendations = []

            # Recommendation 1: Adjust HNSW parameters based on query volume
            total_queries = sum(p.get("frequency", 1) for p in query_patterns)
            if total_queries > 1000:
                recommendations.append(
                    {
                        "type": "hnsw_parameters",
                        "current": self.config.vector_index_config.get("hnswConfig", {}),
                        "recommended": {
                            "m": 24,  # Increase connections for better recall
                            "efConstruction": 200,  # Higher construction accuracy
                            "efSearch": 150,  # Higher search accuracy
                            "metric": "cosine",
                        },
                        "reason": "High query volume detected, increasing accuracy parameters",
                    }
                )

            # Recommendation 2: Adjust distance function based on query types
            if "semantic" in query_types:
                recommendations.append(
                    {
                        "type": "distance_function",
                        "current": self.config.vector_index_config.get("distanceFunction"),
                        "recommended": "dotproduct",
                        "reason": "Semantic queries perform better with dot product similarity",
                    }
                )

            # Recommendation 3: Consider different index type
            if len(query_patterns) > 100 and avg_vector_dimension < 768:
                recommendations.append(
                    {
                        "type": "index_type",
                        "current": self.config.vector_index_config.get("indexType"),
                        "recommended": "ivf_pq",
                        "reason": "High volume of lower-dimensional queries, IVF_PQ may be more efficient",
                    }
                )

            optimization_report["recommendations"] = recommendations

            # Apply recommendations if any
            if recommendations:
                optimized_config = self.config.vector_index_config.copy()

                for rec in recommendations:
                    if rec["type"] == "hnsw_parameters" and "recommended" in rec:
                        if "hnswConfig" not in optimized_config:
                            optimized_config["hnswConfig"] = {}
                        optimized_config["hnswConfig"].update(rec["recommended"])

                    elif rec["type"] == "distance_function" and "recommended" in rec:
                        optimized_config["distanceFunction"] = rec["recommended"]

                    elif rec["type"] == "index_type" and "recommended" in rec:
                        optimized_config["indexType"] = rec["recommended"]

                optimization_report["optimized_config"] = optimized_config

                # Apply optimized configuration
                self.config.vector_index_config = optimized_config
                self.create_vector_index(optimized_config)

                logger.info("Applied optimization recommendations")

            return optimization_report

        except Exception as e:
            logger.error(f"Error in query optimization: {e}")
            optimization_report["error"] = str(e)
            return optimization_report

    def backup_container(self, backup_path: str) -> bool:
        """Create backup of container data"""
        try:
            import csv
            from pathlib import Path

            backup_dir = Path(backup_path)
            backup_dir.mkdir(parents=True, exist_ok=True)

            # Create backup file
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            backup_file = backup_dir / f"cosmos_backup_{timestamp}.jsonl"

            # Query all documents
            query = "SELECT * FROM c"
            items = self.container.query_items(query=query, enable_cross_partition_query=True)

            # Write to JSONL file
            with open(backup_file, "w", encoding="utf-8") as f:
                for item in items:
                    # Remove Cosmos DB internal fields
                    for field in ["_rid", "_self", "_etag", "_attachments", "_ts"]:
                        item.pop(field, None)

                    f.write(json.dumps(item, ensure_ascii=False) + "\n")

            # Create metadata file
            metadata = {
                "backup_date": timestamp,
                "container_name": self.config.container_name,
                "database_name": self.config.database_name,
                "document_count": sum(1 for _ in open(backup_file, "r", encoding="utf-8")),
                "backup_file": str(backup_file.name),
            }

            metadata_file = backup_dir / f"backup_metadata_{timestamp}.json"
            with open(metadata_file, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=2)

            logger.info(f"Backup created: {backup_file} ({metadata['document_count']} documents)")
            return True

        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return False

    def restore_from_backup(self, backup_file: str, metadata_file: str) -> Dict[str, Any]:
        """Restore container from backup"""
        results = {"total_restored": 0, "errors": [], "warnings": []}

        try:
            # Read metadata
            with open(metadata_file, "r", encoding="utf-8") as f:
                metadata = json.load(f)

            # Check if container matches
            if (
                metadata.get("container_name") != self.config.container_name
                or metadata.get("database_name") != self.config.database_name
            ):
                results["warnings"].append(
                    f"Backup is for {metadata.get('database_name')}/{metadata.get('container_name')}, "
                    f"but restoring to {self.config.database_name}/{self.config.container_name}"
                )

            # Read backup data
            with open(backup_file, "r", encoding="utf-8") as f:
                lines = f.readlines()

            # Restore documents
            batch_size = 100
            for i in range(0, len(lines), batch_size):
                batch_lines = lines[i : i + batch_size]

                for line in batch_lines:
                    try:
                        item = json.loads(line.strip())

                        # Ensure required fields
                        if "id" not in item:
                            item["id"] = str(uuid.uuid4())

                        if "document_type" not in item:
                            item["document_type"] = "unknown"

                        # Add timestamps
                        current_time = datetime.utcnow().isoformat()
                        if "created_at" not in item:
                            item["created_at"] = current_time
                        item["updated_at"] = current_time

                        # Restore document
                        self.container.create_item(item)
                        results["total_restored"] += 1

                    except Exception as e:
                        results["errors"].append(
                            {"line": i + batch_lines.index(line) + 1, "error": str(e)}
                        )

                logger.info(f"Restored batch {i//batch_size + 1}: {len(batch_lines)} documents")

            logger.info(f"Restore complete: {results['total_restored']} documents restored")
            return results

        except Exception as e:
            logger.error(f"Error restoring from backup: {e}")
            results["errors"].append({"error": str(e)})
            return results

    def close(self):
        """Close Cosmos DB connections"""
        try:
            if self.async_client:
                asyncio.run(self.async_client.close())
            logger.info("Cosmos DB connections closed")
        except Exception as e:
            logger.error(f"Error closing connections: {e}")


class CosmosDBManager:
    """Manager class for multiple Cosmos DB vector stores"""

    def __init__(self, default_config: CosmosDBConfig = None):
        self.default_config = default_config
        self.stores: Dict[str, CosmosDBVectorStore] = {}
        self.active_store = None

        logger.info("Cosmos DB Manager initialized")

    def create_store(
        self, store_name: str, config: CosmosDBConfig = None, set_as_active: bool = True
    ) -> CosmosDBVectorStore:
        """Create a new vector store"""
        if config is None:
            if self.default_config is None:
                raise ValueError("No configuration provided")
            config = self.default_config

        # Create store with unique container name
        store_config = CosmosDBConfig(
            endpoint=config.endpoint,
            key=config.key,
            database_name=config.database_name,
            container_name=f"{config.container_name}_{store_name}",
            partition_key=config.partition_key,
            vector_dimension=config.vector_dimension,
            indexing_policy=config.indexing_policy,
            vector_index_config=config.vector_index_config,
        )

        store = CosmosDBVectorStore(store_config)
        self.stores[store_name] = store

        if set_as_active:
            self.active_store = store

        logger.info(f"Created vector store: {store_name}")
        return store

    def get_store(self, store_name: str) -> Optional[CosmosDBVectorStore]:
        """Get a vector store by name"""
        return self.stores.get(store_name)

    def set_active_store(self, store_name: str) -> bool:
        """Set active vector store"""
        if store_name in self.stores:
            self.active_store = self.stores[store_name]
            logger.info(f"Active store set to: {store_name}")
            return True
        return False

    def delete_store(self, store_name: str, delete_data: bool = False) -> bool:
        """Delete a vector store"""
        if store_name not in self.stores:
            return False

        store = self.stores[store_name]

        if delete_data:
            # Delete all documents in the store
            store.delete_documents_by_filter({})

        # Close connections
        store.close()

        # Remove from stores dict
        del self.stores[store_name]

        # Update active store if needed
        if self.active_store == store:
            self.active_store = next(iter(self.stores.values())) if self.stores else None

        logger.info(f"Deleted vector store: {store_name}")
        return True

    def get_store_statistics(self) -> Dict[str, Any]:
        """Get statistics for all stores"""
        statistics = {}

        for store_name, store in self.stores.items():
            try:
                stats = store.get_statistics()
                statistics[store_name] = stats
            except Exception as e:
                statistics[store_name] = {"error": str(e)}

        return statistics

    def migrate_data(
        self,
        source_store_name: str,
        target_store_name: str,
        batch_size: int = 100,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Migrate data between stores"""
        results = {"total_migrated": 0, "errors": [], "warnings": []}

        try:
            source_store = self.get_store(source_store_name)
            target_store = self.get_store(target_store_name)

            if not source_store or not target_store:
                raise ValueError("Source or target store not found")

            # Query all documents from source
            query = "SELECT * FROM c"
            if filters:
                where_conditions = []
                for key, value in filters.items():
                    if isinstance(value, list):
                        values_str = ", ".join(f"'{v}'" for v in value)
                        where_conditions.append(f"c.{key} IN ({values_str})")
                    else:
                        where_conditions.append(f"c.{key} = '{value}'")

                if where_conditions:
                    query += " WHERE " + " AND ".join(where_conditions)

            items = source_store.container.query_items(
                query=query, enable_cross_partition_query=True
            )

            # Migrate in batches
            items_list = list(items)

            for i in range(0, len(items_list), batch_size):
                batch = items_list[i : i + batch_size]

                for item in batch:
                    try:
                        # Convert to VectorDocument
                        document = VectorDocument.from_dict(item)

                        # Store in target
                        target_store.store_document(document)
                        results["total_migrated"] += 1

                    except Exception as e:
                        results["errors"].append(
                            {"document_id": item.get("id", "unknown"), "error": str(e)}
                        )

                logger.info(f"Migrated batch {i//batch_size + 1}: {len(batch)} documents")

            logger.info(f"Migration complete: {results['total_migrated']} documents migrated")
            return results

        except Exception as e:
            logger.error(f"Error in data migration: {e}")
            results["errors"].append({"error": str(e)})
            return results

    def close_all(self):
        """Close all vector stores"""
        for store_name, store in self.stores.items():
            try:
                store.close()
                logger.info(f"Closed store: {store_name}")
            except Exception as e:
                logger.error(f"Error closing store {store_name}: {e}")

        self.stores.clear()
        self.active_store = None
        logger.info("All Cosmos DB stores closed")
