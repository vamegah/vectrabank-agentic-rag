# RAG Service
"""Complete RAG service integrating search, embeddings, and LLM"""
from typing import List, Dict, Any, Optional
import logging

from .search_service import AzureSearchService
from .embedding_service import EmbeddingService
from ..semantic_kernel.kernel_factory import KernelFactory

logger = logging.getLogger(__name__)


class RAGService:
    """Complete RAG service for document retrieval and generation"""
    
    def __init__(self):
        self.search_service = AzureSearchService()
        self.embedding_service = EmbeddingService()
        self.kernel = KernelFactory.create_kernel()
        
        logger.info("RAG Service initialized")
    
    async def retrieve_and_generate(
        self,
        query: str,
        top_k: int = 5,
        filters: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Retrieve documents and generate response"""
        try:
            # Generate query embedding
            query_vector = await self.embedding_service.generate_embedding(query)
            
            # Search for relevant documents
            documents = await self.search_service.search(
                query=query,
                vector=query_vector,
                top=top_k,
                filters=filters
            )
            
            if not documents:
                return {
                    "response": "I couldn't find relevant information to answer your question.",
                    "sources": [],
                    "confidence": 0.0
                }
            
            # Build context from retrieved documents
            context_text = self._build_context(documents)
            
            # Generate response using SK
            prompt = f"""Based on the following banking documents, answer the user's question accurately.

Retrieved Documents:
{context_text}

User Question: {query}

Provide a clear, accurate answer based on the documents above. If the documents don't contain enough information, say so."""
            
            result = await self.kernel.invoke_prompt(
                function_name="rag_response",
                plugin_name="rag",
                prompt=prompt
            )
            
            return {
                "response": str(result),
                "sources": [
                    {
                        "title": doc["title"],
                        "content": doc["content"][:200] + "...",
                        "score": doc["score"]
                    }
                    for doc in documents
                ],
                "confidence": documents[0]["score"] if documents else 0.0,
                "num_sources": len(documents)
            }
            
        except Exception as e:
            logger.error(f"RAG error: {e}")
            return {
                "response": "An error occurred while processing your request.",
                "sources": [],
                "confidence": 0.0,
                "error": str(e)
            }
    
    def _build_context(self, documents: List[Dict[str, Any]]) -> str:
        """Build context string from documents"""
        context_parts = []
        for i, doc in enumerate(documents, 1):
            context_parts.append(f"[{i}] {doc['title']}")
            context_parts.append(f"Content: {doc['content']}")
            context_parts.append(f"Type: {doc['document_type']}")
            context_parts.append("")
        return "\n".join(context_parts)
    
    async def index_document(
        self,
        document_id: str,
        content: str,
        title: str,
        document_type: str,
        category: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Index a document with embeddings"""
        try:
            # Generate embedding
            content_vector = await self.embedding_service.generate_embedding(content)
            
            # Prepare document
            document = {
                "id": document_id,
                "content": content,
                "title": title,
                "document_type": document_type,
                "category": category,
                "content_vector": content_vector,
                "metadata": str(metadata) if metadata else ""
            }
            
            # Upload to search
            return await self.search_service.upload_documents([document])
            
        except Exception as e:
            logger.error(f"Indexing error: {e}")
            return False
