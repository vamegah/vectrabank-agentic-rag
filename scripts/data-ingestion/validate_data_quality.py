#!/usr/bin/env python3
"""
Data Quality Validation Script
Validates processed documents and embeddings for quality assurance
"""
import json
import argparse
from pathlib import Path
from typing import Dict, List, Any
import pandas as pd
import numpy as np
from sklearn.manifold import TSNE
import matplotlib.pyplot as plt
from sentence_transformers import SentenceTransformer, util
import yaml

class DataQualityValidator:
    """Validates data quality for RAG system"""
    
    def __init__(self, config_path: str):
        self.config = self.load_config(config_path)
        self.metrics = {}
        
    def load_config(self, config_path: str) -> Dict:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def validate_document_structure(self, document: Dict) -> Dict[str, Any]:
        """Validate document structure and content"""
        issues = []
        
        # Required fields
        required_fields = ['id', 'content', 'metadata']
        for field in required_fields:
            if field not in document:
                issues.append(f"Missing required field: {field}")
        
        # Content validation
        if 'content' in document:
            content = document['content']
            if 'text' not in content:
                issues.append("Document content missing 'text' field")
            elif not content['text'].strip():
                issues.append("Document text is empty")
            
            # Text length validation
            text_length = len(content.get('text', ''))
            if text_length < 50:
                issues.append(f"Text too short: {text_length} characters")
            elif text_length > 100000:
                issues.append(f"Text too long: {text_length} characters")
        
        # Metadata validation
        if 'metadata' in document:
            metadata = document['metadata']
            if 'filename' not in metadata:
                issues.append("Metadata missing filename")
            if 'document_type' not in metadata:
                issues.append("Metadata missing document_type")
        
        return {
            'has_issues': len(issues) > 0,
            'issues': issues,
            'text_length': len(document.get('content', {}).get('text', '')),
            'word_count': len(document.get('content', {}).get('text', '').split())
        }
    
    def validate_embeddings(self, embeddings_file: Path) -> Dict[str, Any]:
        """Validate embedding quality"""
        try:
            with open(embeddings_file, 'r') as f:
                embeddings_data = json.load(f)
            
            if 'embeddings' not in embeddings_data:
                return {'error': 'No embeddings found in file'}
            
            embeddings = np.array(embeddings_data['embeddings'])
            
            # Calculate metrics
            metrics = {
                'total_embeddings': len(embeddings),
                'embedding_dimension': embeddings.shape[1] if len(embeddings) > 0 else 0,
                'mean_vector_norm': float(np.mean(np.linalg.norm(embeddings, axis=1))),
                'std_vector_norm': float(np.std(np.linalg.norm(embeddings, axis=1))),
                'cosine_similarity_stats': self.calculate_cosine_similarity_stats(embeddings),
                'outliers': self.detect_embedding_outliers(embeddings)
            }
            
            return metrics
        
        except Exception as e:
            return {'error': str(e)}
    
    def calculate_cosine_similarity_stats(self, embeddings: np.ndarray) -> Dict[str, float]:
        """Calculate cosine similarity statistics"""
        if len(embeddings) < 2:
            return {}
        
        # Calculate pairwise cosine similarities
        similarities = util.cos_sim(embeddings, embeddings)
        
        # Get upper triangle (excluding diagonal)
        triu_indices = np.triu_indices(len(embeddings), k=1)
        pairwise_similarities = similarities[triu_indices].numpy()
        
        return {
            'mean_similarity': float(np.mean(pairwise_similarities)),
            'std_similarity': float(np.std(pairwise_similarities)),
            'min_similarity': float(np.min(pairwise_similarities)),
            'max_similarity': float(np.max(pairwise_similarities))
        }
    
    def detect_embedding_outliers(self, embeddings: np.ndarray, 
                                 threshold: float = 3) -> List[int]:
        """Detect outlier embeddings using z-score"""
        if len(embeddings) < 3:
            return []
        
        norms = np.linalg.norm(embeddings, axis=1)
        z_scores = np.abs((norms - np.mean(norms)) / np.std(norms))
        outliers = np.where(z_scores > threshold)[0].tolist()
        
        return outliers
    
    def validate_chunk_overlap(self, document: Dict) -> Dict[str, Any]:
        """Validate chunk overlap for coherence"""
        if 'chunks' not in document:
            return {'error': 'No chunks found'}
        
        chunks = document['chunks']
        if len(chunks) < 2:
            return {'total_chunks': len(chunks)}
        
        # Calculate overlap statistics
        overlaps = []
        for i in range(len(chunks) - 1):
            if 'end' in chunks[i] and 'start' in chunks[i + 1]:
                overlap = chunks[i]['end'] - chunks[i + 1]['start']
                overlaps.append(overlap)
        
        return {
            'total_chunks': len(chunks),
            'mean_overlap': float(np.mean(overlaps)) if overlaps else 0,
            'std_overlap': float(np.std(overlaps)) if overlaps else 0,
            'min_overlap': float(np.min(overlaps)) if overlaps else 0,
            'max_overlap': float(np.max(overlaps)) if overlaps else 0
        }
    
    def generate_visualizations(self, embeddings: np.ndarray, 
                               output_dir: Path):
        """Generate visualization of embeddings"""
        if len(embeddings) < 3:
            print("Not enough embeddings for visualization")
            return
        
        # Reduce dimensionality with t-SNE
        tsne = TSNE(n_components=2, random_state=42)
        embeddings_2d = tsne.fit_transform(embeddings)
        
        # Create scatter plot
        plt.figure(figsize=(10, 8))
        plt.scatter(embeddings_2d[:, 0], embeddings_2d[:, 1], alpha=0.6)
        plt.title('Embedding Space Visualization (t-SNE)')
        plt.xlabel('Dimension 1')
        plt.ylabel('Dimension 2')
        
        # Save plot
        viz_path = output_dir / 'embedding_visualization.png'
        plt.savefig(viz_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        print(f"Visualization saved to: {viz_path}")
    
    def run_validation(self, processed_dir: Path, 
                      generate_viz: bool = False) -> Dict[str, Any]:
        """Run comprehensive validation"""
        print("Starting data quality validation...")
        
        processed_files = list(processed_dir.glob("*.json"))
        
        validation_results = {
            'documents_processed': len(processed_files),
            'document_validations': [],
            'summary_metrics': {
                'total_documents': 0,
                'valid_documents': 0,
                'documents_with_issues': 0,
                'total_words': 0,
                'avg_word_count': 0
            }
        }
        
        for file_path in processed_files:
            try:
                with open(file_path, 'r') as f:
                    document = json.load(f)
                
                # Validate document structure
                doc_validation = self.validate_document_structure(document)
                
                # Validate chunks if present
                if 'chunks' in document:
                    chunk_validation = self.validate_chunk_overlap(document)
                    doc_validation['chunk_validation'] = chunk_validation
                
                validation_results['document_validations'].append({
                    'filename': file_path.name,
                    'validation': doc_validation
                })
                
                # Update summary metrics
                validation_results['summary_metrics']['total_documents'] += 1
                if not doc_validation['has_issues']:
                    validation_results['summary_metrics']['valid_documents'] += 1
                else:
                    validation_results['summary_metrics']['documents_with_issues'] += 1
                
                validation_results['summary_metrics']['total_words'] += \
                    doc_validation['word_count']
            
            except Exception as e:
                print(f"Error validating {file_path}: {e}")
        
        # Calculate averages
        if validation_results['summary_metrics']['total_documents'] > 0:
            validation_results['summary_metrics']['avg_word_count'] = \
                validation_results['summary_metrics']['total_words'] / \
                validation_results['summary_metrics']['total_documents']
        
        # Generate report
        report_path = processed_dir / 'data_quality_report.json'
        with open(report_path, 'w') as f:
            json.dump(validation_results, f, indent=2)
        
        print(f"\n📊 Data Quality Report:")
        print(f"  Total documents: {validation_results['summary_metrics']['total_documents']}")
        print(f"  Valid documents: {validation_results['summary_metrics']['valid_documents']}")
        print(f"  Documents with issues: {validation_results['summary_metrics']['documents_with_issues']}")
        print(f"  Average word count: {validation_results['summary_metrics']['avg_word_count']:.0f}")
        print(f"  Report saved to: {report_path}")
        
        return validation_results

def main():
    parser = argparse.ArgumentParser(
        description='Validate data quality for RAG system'
    )
    parser.add_argument('--config', type=str,
                       default='../config/environments/development.yaml',
                       help='Configuration file path')
    parser.add_argument('--processed-dir', type=str,
                       default='../data/processed_documents',
                       help='Directory with processed documents')
    parser.add_argument('--visualize', action='store_true',
                       help='Generate visualizations')
    
    args = parser.parse_args()
    
    validator = DataQualityValidator(args.config)
    validator.run_validation(Path(args.processed_dir), args.visualize)

if __name__ == "__main__":
    main()