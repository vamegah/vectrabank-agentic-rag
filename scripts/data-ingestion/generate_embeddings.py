#!/usr/bin/env python3
"""
Embedding Generation Script
Generates embeddings for processed documents and uploads to Azure AI Search
"""
import os
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any
import numpy as np
from tqdm import tqdm
import yaml
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    VectorSearch,
    VectorSearchProfile,
    HnswVectorSearchAlgorithmConfiguration,
    SemanticSettings,
    SemanticConfiguration,
    PrioritizedFields,
    SemanticField
)
from sentence_transformers import SentenceTransformer
import openai
from tenacity import retry, stop_after_attempt, wait_exponential

class EmbeddingGenerator:
    """Generates and stores embeddings for RAG system"""
    
    def __init__(self, config_path: str):
        self.config = self.load_config(config_path)
        self.setup_clients()
        self.local_model = None
        
    def load_config(self, config_path: str) -> Dict:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def setup_clients(self):
        """Setup Azure AI Search and OpenAI clients"""
        # Azure AI Search
        search_endpoint = self.config['azure']['ai_search']['endpoint']
        search_key = self.config['azure']['ai_search']['key']
        self.search_index_name = self.config['azure']['ai_search']['index_name']
        
        self.search_client = SearchClient(
            endpoint=search_endpoint,
            index_name=self.search_index_name,
            credential=AzureKeyCredential(search_key)
        )
        
        self.index_client = SearchIndexClient(
            endpoint=search_endpoint,
            credential=AzureKeyCredential(search_key)
        )
        
        # OpenAI for embeddings
        openai.api_key = self.config['azure']['openai']['key']
        openai.api_base = self.config['azure']['openai']['endpoint']
        openai.api_type = "azure"
        openai.api_version = "2023-05-15"
        
        self.openai_deployment = self.config['azure']['openai']['embedding_deployment']
        
        # Optionally load local model for testing
        if self.config.get('use_local_model', False):
            print("Loading local embedding model...")
            self.local_model = SentenceTransformer('all-MiniLM-L6-v2')
    
    def create_search_index(self):
        """Create or update Azure AI Search index with vector support"""
        print(f"Creating/updating search index: {self.search_index_name}")
        
        # Define index fields
        fields = [
            SimpleField(name="id", type="Edm.String", key=True),
            SearchableField(name="content", type="Edm.String", 
                          analyzer_name="en.microsoft"),
            SearchableField(name="title", type="Edm.String"),
            SearchableField(name="category", type="Edm.String", 
                          filterable=True, facetable=True),
            SimpleField(name="source", type="Edm.String"),
            SimpleField(name="chunk_index", type="Edm.Int32"),
            SimpleField(name="total_chunks", type="Edm.Int32"),
            SimpleField(name="page_number", type="Edm.Int32"),
            SimpleField(name="document_id", type="Edm.String"),
            SimpleField(name="metadata", type="Edm.String"),
            SimpleField(name="embedding", 
                       type="Collection(Edm.Single)",
                       vector_search_dimensions=1536,  # OpenAI ada-002 dimension
                       vector_search_profile_name="myHnswProfile")
        ]
        
        # Configure vector search
        vector_search = VectorSearch(
            profiles=[
                VectorSearchProfile(
                    name="myHnswProfile",
                    algorithm_configuration_name="myHnswConfig"
                )
            ],
            algorithms=[
                HnswVectorSearchAlgorithmConfiguration(
                    name="myHnswConfig"
                )
            ]
        )
        
        # Configure semantic search (if supported)
        semantic_config = SemanticConfiguration(
            name="my-semantic-config",
            prioritized_fields=PrioritizedFields(
                title_field=SemanticField(field_name="title"),
                prioritized_content_fields=[
                    SemanticField(field_name="content")
                ]
            )
        )
        
        semantic_settings = SemanticSettings(configurations=[semantic_config])
        
        # Create index
        index = SearchIndex(
            name=self.search_index_name,
            fields=fields,
            vector_search=vector_search,
            semantic_settings=semantic_settings
        )
        
        try:
            self.index_client.create_or_update_index(index)
            print(f"✅ Index {self.search_index_name} created/updated")
        except Exception as e:
            print(f"❌ Error creating index: {e}")
            raise
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def generate_embedding_openai(self, text: str) -> List[float]:
        """Generate embedding using OpenAI"""
        response = openai.Embedding.create(
            input=text,
            engine=self.openai_deployment
        )
        return response['data'][0]['embedding']
    
    def generate_embedding_local(self, text: str) -> List[float]:
        """Generate embedding using local model"""
        if not self.local_model:
            raise ValueError("Local model not loaded")
        return self.local_model.encode(text).tolist()
    
    def generate_embedding(self, text: str, use_local: bool = False) -> List[float]:
        """Generate embedding using configured method"""
        if use_local and self.local_model:
            return self.generate_embedding_local(text)
        else:
            return self.generate_embedding_openai(text)
    
    def chunk_document(self, document: Dict, 
                      chunk_size: int = 1000,
                      overlap: int = 200) -> List[Dict[str, Any]]:
        """Chunk document text for embedding generation"""
        text = document['content']['text']
        document_id = document['id']
        
        # Simple chunking by character count
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + chunk_size
            
            # Try to end at a sentence boundary
            if end < len(text):
                # Look for sentence endings
                for i in range(end, min(end + 100, len(text))):
                    if text[i] in ['.', '!', '?', '\n']:
                        end = i + 1
                        break
            
            chunk_text = text[start:end].strip()
            
            if chunk_text:  # Skip empty chunks
                chunks.append({
                    'text': chunk_text,
                    'start': start,
                    'end': end,
                    'document_id': document_id,
                    'metadata': {
                        'original_filename': document['metadata']['filename'],
                        'document_type': document['metadata']['document_type'],
                        'chunk_size': len(chunk_text),
                        'position': len(chunks)
                    }
                })
            
            start = end - overlap  # Overlap chunks
        
        return chunks
    
    def process_chunks(self, chunks: List[Dict], 
                      batch_size: int = 10) -> List[Dict[str, Any]]:
        """Process chunks and generate embeddings"""
        processed_chunks = []
        
        print(f"Generating embeddings for {len(chunks)} chunks...")
        
        for i in tqdm(range(0, len(chunks), batch_size)):
            batch = chunks[i:i + batch_size]
            
            try:
                # Generate embeddings for batch
                for chunk in batch:
                    embedding = self.generate_embedding(
                        chunk['text'],
                        use_local=self.config.get('use_local_model', False)
                    )
                    
                    processed_chunk = {
                        'id': f"{chunk['document_id']}_{chunk['metadata']['position']}",
                        'content': chunk['text'],
                        'title': f"Chunk {chunk['metadata']['position']}",
                        'category': 'banking_document',
                        'source': chunk['metadata']['original_filename'],
                        'chunk_index': chunk['metadata']['position'],
                        'total_chunks': len(chunks),
                        'page_number': 0,  # Could be extracted
                        'document_id': chunk['document_id'],
                        'metadata': json.dumps(chunk['metadata']),
                        'embedding': embedding
                    }
                    
                    processed_chunks.append(processed_chunk)
            
            except Exception as e:
                print(f"Error processing batch starting at {i}: {e}")
                continue
        
        return processed_chunks
    
    def upload_to_search_index(self, chunks: List[Dict]):
        """Upload chunks with embeddings to Azure AI Search"""
        print(f"Uploading {len(chunks)} chunks to search index...")
        
        # Upload in batches
        batch_size = 100
        success_count = 0
        
        for i in tqdm(range(0, len(chunks), batch_size)):
            batch = chunks[i:i + batch_size]
            
            try:
                result = self.search_client.upload_documents(documents=batch)
                
                # Check for errors
                batch_success = sum(1 for r in result if r.succeeded)
                success_count += batch_success
                
                if batch_success < len(batch):
                    print(f"Warning: {len(batch) - batch_success} documents failed")
            
            except Exception as e:
                print(f"Error uploading batch {i}: {e}")
        
        print(f"✅ Uploaded {success_count}/{len(chunks)} chunks successfully")
    
    def process_documents_from_directory(self, 
                                        processed_dir: Path,
                                        max_documents: int = None):
        """Process all documents from processed directory"""
        processed_files = list(processed_dir.glob("*.json"))
        
        if max_documents:
            processed_files = processed_files[:max_documents]
        
        all_chunks = []
        
        for file_path in tqdm(processed_files, desc="Processing documents"):
            try:
                with open(file_path, 'r') as f:
                    document = json.load(f)
                
                # Generate chunks
                chunks = self.chunk_document(
                    document,
                    chunk_size=self.config.get('chunk_size', 1000),
                    overlap=self.config.get('chunk_overlap', 200)
                )
                
                # Process chunks
                processed_chunks = self.process_chunks(chunks)
                all_chunks.extend(processed_chunks)
                
                # Update document with chunk info
                document['chunks'] = [
                    {
                        'chunk_id': chunk['id'],
                        'start': chunk.get('start', 0),
                        'end': chunk.get('end', 0)
                    }
                    for chunk in processed_chunks
                ]
                
                # Save updated document
                with open(file_path, 'w') as f:
                    json.dump(document, f, indent=2)
                
                print(f"Processed {len(processed_chunks)} chunks from {file_path.name}")
            
            except Exception as e:
                print(f"Error processing {file_path}: {e}")
        
        return all_chunks
    
    def run(self, processed_dir: str, max_documents: int = None):
        """Main execution method"""
        print("Starting embedding generation pipeline...")
        
        # 1. Create/update search index
        self.create_search_index()
        
        # 2. Process documents
        all_chunks = self.process_documents_from_directory(
            Path(processed_dir),
            max_documents
        )
        
        # 3. Upload to Azure AI Search
        if all_chunks:
            self.upload_to_search_index(all_chunks)
            
            # Save chunk metadata locally
            chunks_file = Path(processed_dir) / "embeddings_metadata.json"
            chunks_summary = {
                'total_chunks': len(all_chunks),
                'chunk_ids': [chunk['id'] for chunk in all_chunks],
                'documents_processed': len(set(chunk['document_id'] 
                                             for chunk in all_chunks)),
                'total_tokens_estimated': sum(
                    len(chunk['content'].split()) for chunk in all_chunks
                )
            }
            
            with open(chunks_file, 'w') as f:
                json.dump(chunks_summary, f, indent=2)
            
            print(f"\n📊 Embedding Generation Complete:")
            print(f"  Total chunks: {len(all_chunks)}")
            print(f"  Documents processed: {chunks_summary['documents_processed']}")
            print(f"  Estimated tokens: {chunks_summary['total_tokens_estimated']}")
            print(f"  Metadata saved to: {chunks_file}")
        else:
            print("No chunks generated")

def main():
    parser = argparse.ArgumentParser(
        description='Generate embeddings for banking documents'
    )
    parser.add_argument('--config', type=str,
                       default='../config/environments/development.yaml',
                       help='Configuration file path')
    parser.add_argument('--processed-dir', type=str,
                       default='../data/processed_documents',
                       help='Directory with processed documents')
    parser.add_argument('--max-documents', type=int,
                       help='Maximum number of documents to process')
    parser.add_argument('--create-index-only', action='store_true',
                       help='Only create/update search index')
    
    args = parser.parse_args()
    
    generator = EmbeddingGenerator(args.config)
    
    if args.create_index_only:
        generator.create_search_index()
    else:
        generator.run(args.processed_dir, args.max_documents)

if __name__ == "__main__":
    main()