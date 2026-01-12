#!/usr/bin/env python3
"""
Banking Document Processing Script
Processes banking documents (PDFs, Word, etc.) for RAG system
"""
import os
import sys
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
import PyPDF2
from docx import Document
import pandas as pd
import yaml
from azure.core.credentials import AzureKeyCredential
from azure.ai.formrecognizer import DocumentAnalysisClient
import hashlib

class BankingDocumentProcessor:
    """Processes banking documents for ingestion into RAG system"""
    
    def __init__(self, config_path: str = "../config/environments/development.yaml"):
        self.config = self.load_config(config_path)
        self.processed_dir = Path("../data/processed_documents")
        self.processed_dir.mkdir(exist_ok=True)
        
        # Initialize Azure Form Recognizer if configured
        if 'azure_form_recognizer' in self.config.get('azure', {}):
            self.form_recognizer_client = DocumentAnalysisClient(
                endpoint=self.config['azure']['form_recognizer']['endpoint'],
                credential=AzureKeyCredential(
                    self.config['azure']['form_recognizer']['key']
                )
            )
        else:
            self.form_recognizer_client = None
    
    def load_config(self, config_path: str) -> Dict:
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)
    
    def process_document(self, file_path: Path) -> Dict[str, Any]:
        """Process a single document based on its type"""
        print(f"Processing: {file_path.name}")
        
        if not file_path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")
        
        file_hash = self.calculate_file_hash(file_path)
        
        # Check if already processed
        processed_file = self.processed_dir / f"{file_hash}.json"
        if processed_file.exists():
            print(f"Document already processed: {file_path.name}")
            with open(processed_file, 'r') as f:
                return json.load(f)
        
        # Process based on file type
        file_ext = file_path.suffix.lower()
        
        if file_ext == '.pdf':
            content = self.process_pdf(file_path)
        elif file_ext in ['.docx', '.doc']:
            content = self.process_word(file_path)
        elif file_ext in ['.txt', '.md']:
            content = self.process_text(file_path)
        elif file_ext in ['.csv', '.xlsx', '.xls']:
            content = self.process_spreadsheet(file_path)
        else:
            print(f"Unsupported file type: {file_ext}")
            return None
        
        # Extract metadata
        metadata = self.extract_metadata(file_path, content)
        
        # Use Azure Form Recognizer for enhanced extraction if available
        if self.form_recognizer_client and file_ext == '.pdf':
            enhanced_data = self.process_with_form_recognizer(file_path)
            content.update(enhanced_data)
        
        # Create document record
        document_record = {
            'id': file_hash,
            'original_filename': file_path.name,
            'file_path': str(file_path),
            'file_size': file_path.stat().st_size,
            'file_hash': file_hash,
            'content': content,
            'metadata': metadata,
            'processed_at': datetime.now().isoformat(),
            'chunks': []  # Will be populated by chunking script
        }
        
        # Save processed document
        with open(processed_file, 'w') as f:
            json.dump(document_record, f, indent=2)
        
        print(f"✓ Processed: {file_path.name}")
        return document_record
    
    def process_pdf(self, file_path: Path) -> Dict[str, Any]:
        """Process PDF documents"""
        content = {
            'text': '',
            'pages': [],
            'tables': [],
            'images': []  # Placeholder for image extraction
        }
        
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                
                for page_num in range(len(pdf_reader.pages)):
                    page = pdf_reader.pages[page_num]
                    page_text = page.extract_text()
                    
                    content['text'] += page_text + '\n\n'
                    content['pages'].append({
                        'page_number': page_num + 1,
                        'text': page_text,
                        'has_tables': False,  # Could use table detection
                        'has_images': False   # Could use image detection
                    })
                
                # Extract metadata
                pdf_metadata = pdf_reader.metadata
                if pdf_metadata:
                    content['pdf_metadata'] = dict(pdf_metadata)
        
        except Exception as e:
            print(f"Error processing PDF {file_path}: {e}")
        
        return content
    
    def process_word(self, file_path: Path) -> Dict[str, Any]:
        """Process Word documents"""
        content = {
            'text': '',
            'paragraphs': [],
            'tables': [],
            'headers': [],
            'footers': []
        }
        
        try:
            doc = Document(file_path)
            
            # Extract paragraphs
            for i, paragraph in enumerate(doc.paragraphs):
                if paragraph.text.strip():
                    content['text'] += paragraph.text + '\n'
                    content['paragraphs'].append({
                        'index': i,
                        'text': paragraph.text,
                        'style': paragraph.style.name
                    })
            
            # Extract tables
            for table_num, table in enumerate(doc.tables):
                table_data = []
                for row in table.rows:
                    row_data = [cell.text for cell in row.cells]
                    table_data.append(row_data)
                
                content['tables'].append({
                    'table_number': table_num + 1,
                    'data': table_data
                })
        
        except Exception as e:
            print(f"Error processing Word document {file_path}: {e}")
        
        return content
    
    def process_text(self, file_path: Path) -> Dict[str, Any]:
        """Process plain text documents"""
        content = {
            'text': '',
            'lines': []
        }
        
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                lines = file.readlines()
                content['text'] = ''.join(lines)
                content['lines'] = [
                    {
                        'line_number': i + 1,
                        'text': line.rstrip('\n')
                    }
                    for i, line in enumerate(lines)
                ]
        
        except Exception as e:
            print(f"Error processing text file {file_path}: {e}")
        
        return content
    
    def process_spreadsheet(self, file_path: Path) -> Dict[str, Any]:
        """Process spreadsheet files"""
        content = {
            'sheets': [],
            'dataframes': {}
        }
        
        try:
            if file_path.suffix.lower() == '.csv':
                df = pd.read_csv(file_path)
                content['sheets'].append({
                    'name': 'Sheet1',
                    'rows': len(df),
                    'columns': list(df.columns)
                })
                content['dataframes']['Sheet1'] = df.to_dict('records')
            else:
                # Excel file
                xls = pd.ExcelFile(file_path)
                for sheet_name in xls.sheet_names:
                    df = pd.read_excel(file_path, sheet_name=sheet_name)
                    content['sheets'].append({
                        'name': sheet_name,
                        'rows': len(df),
                        'columns': list(df.columns)
                    })
                    content['dataframes'][sheet_name] = df.to_dict('records')
        
        except Exception as e:
            print(f"Error processing spreadsheet {file_path}: {e}")
        
        return content
    
    def process_with_form_recognizer(self, file_path: Path) -> Dict[str, Any]:
        """Use Azure Form Recognizer for advanced document processing"""
        if not self.form_recognizer_client:
            return {}
        
        try:
            with open(file_path, "rb") as f:
                poller = self.form_recognizer_client.begin_analyze_document(
                    "prebuilt-layout", document=f
                )
                result = poller.result()
            
            enhanced_content = {
                'form_recognizer_pages': [],
                'key_value_pairs': [],
                'tables_detected': []
            }
            
            for page in result.pages:
                page_content = {
                    'page_number': page.page_number,
                    'lines': [line.content for line in page.lines],
                    'words': [word.content for word in page.words],
                    'selection_marks': [mark for mark in page.selection_marks]
                }
                enhanced_content['form_recognizer_pages'].append(page_content)
            
            if result.key_value_pairs:
                for kv_pair in result.key_value_pairs:
                    if kv_pair.key and kv_pair.value:
                        enhanced_content['key_value_pairs'].append({
                            'key': kv_pair.key.content,
                            'value': kv_pair.value.content,
                            'confidence': kv_pair.confidence
                        })
            
            if result.tables:
                for table in result.tables:
                    table_data = []
                    for cell in table.cells:
                        table_data.append({
                            'row_index': cell.row_index,
                            'column_index': cell.column_index,
                            'content': cell.content,
                            'is_header': cell.kind == 'columnHeader'
                        })
                    enhanced_content['tables_detected'].append(table_data)
            
            return enhanced_content
        
        except Exception as e:
            print(f"Error with Form Recognizer: {e}")
            return {}
    
    def extract_metadata(self, file_path: Path, content: Dict) -> Dict[str, Any]:
        """Extract metadata from document"""
        metadata = {
            'filename': file_path.name,
            'file_extension': file_path.suffix.lower(),
            'file_size_mb': round(file_path.stat().st_size / (1024 * 1024), 2),
            'created_at': datetime.fromtimestamp(
                file_path.stat().st_ctime
            ).isoformat(),
            'modified_at': datetime.fromtimestamp(
                file_path.stat().st_mtime
            ).isoformat(),
            'document_type': self.classify_document(file_path, content),
            'estimated_pages': len(content.get('pages', [])),
            'word_count': len(content.get('text', '').split()),
            'character_count': len(content.get('text', ''))
        }
        
        return metadata
    
    def classify_document(self, file_path: Path, content: Dict) -> str:
        """Classify document type based on content and filename"""
        filename_lower = file_path.name.lower()
        text_lower = content.get('text', '').lower()
        
        # Banking document classification
        if any(term in filename_lower for term in ['policy', 'procedure']):
            return 'policy_document'
        elif any(term in filename_lower for term in ['regulation', 'compliance']):
            return 'regulation_document'
        elif any(term in filename_lower for term in ['faq', 'help', 'guide']):
            return 'faq_document'
        elif any(term in filename_lower for term in ['form', 'template']):
            return 'form_document'
        elif any(term in filename_lower for term in ['report', 'statement']):
            return 'report_document'
        elif any(term in text_lower for term in ['terms and conditions', 'agreement']):
            return 'terms_document'
        else:
            return 'general_document'
    
    def calculate_file_hash(self, file_path: Path) -> str:
        """Calculate MD5 hash of file"""
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    
    def process_directory(self, directory_path: Path, recursive: bool = True):
        """Process all documents in a directory"""
        if not directory_path.exists():
            print(f"Directory not found: {directory_path}")
            return []
        
        supported_extensions = ['.pdf', '.docx', '.doc', '.txt', '.md', 
                               '.csv', '.xlsx', '.xls']
        
        processed_documents = []
        
        if recursive:
            file_iterator = directory_path.rglob('*')
        else:
            file_iterator = directory_path.glob('*')
        
        for file_path in file_iterator:
            if file_path.is_file() and file_path.suffix.lower() in supported_extensions:
                try:
                    document = self.process_document(file_path)
                    if document:
                        processed_documents.append(document)
                except Exception as e:
                    print(f"Error processing {file_path}: {e}")
        
        # Generate processing report
        self.generate_processing_report(processed_documents, directory_path)
        
        return processed_documents
    
    def generate_processing_report(self, documents: List[Dict], source_dir: Path):
        """Generate a report of processed documents"""
        if not documents:
            print("No documents processed")
            return
        
        report = {
            'processing_date': datetime.now().isoformat(),
            'source_directory': str(source_dir),
            'total_documents': len(documents),
            'document_types': {},
            'file_extensions': {},
            'processing_summary': {
                'successful': len(documents),
                'failed': 0,  # Would track failures
                'total_size_mb': sum(
                    d['metadata']['file_size_mb'] for d in documents
                )
            },
            'documents': [
                {
                    'id': doc['id'],
                    'filename': doc['metadata']['filename'],
                    'type': doc['metadata']['document_type'],
                    'size_mb': doc['metadata']['file_size_mb'],
                    'word_count': doc['metadata']['word_count']
                }
                for doc in documents
            ]
        }
        
        # Count document types
        for doc in documents:
            doc_type = doc['metadata']['document_type']
            report['document_types'][doc_type] = \
                report['document_types'].get(doc_type, 0) + 1
            
            file_ext = doc['metadata']['file_extension']
            report['file_extensions'][file_ext] = \
                report['file_extensions'].get(file_ext, 0) + 1
        
        # Save report
        report_path = self.processed_dir / "processing_report.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n📊 Processing Report:")
        print(f"  Total documents: {report['total_documents']}")
        print(f"  Document types: {report['document_types']}")
        print(f"  Total size: {report['processing_summary']['total_size_mb']:.2f} MB")
        print(f"  Report saved to: {report_path}")

def main():
    parser = argparse.ArgumentParser(
        description='Process banking documents for RAG system'
    )
    parser.add_argument('directory', type=str,
                       help='Directory containing documents to process')
    parser.add_argument('--config', type=str,
                       default='../config/environments/development.yaml',
                       help='Configuration file path')
    parser.add_argument('--recursive', action='store_true',
                       help='Process directories recursively')
    parser.add_argument('--skip-existing', action='store_true',
                       help='Skip already processed documents')
    
    args = parser.parse_args()
    
    processor = BankingDocumentProcessor(args.config)
    processor.process_directory(Path(args.directory), args.recursive)

if __name__ == "__main__":
    main()