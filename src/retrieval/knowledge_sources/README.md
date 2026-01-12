# Knowledge Sources for VectraBank RAG System

This directory contains the knowledge base for the banking RAG system.

## Directory Structure

### banking_documents/
Contains general banking documents:
- Account agreements
- Terms and conditions
- Fee schedules
- Product brochures
- Customer support FAQs

### regulatory_docs/
Contains regulatory and compliance documents:
- Banking regulations
- Compliance guidelines
- Regulatory disclosures
- Audit requirements

### product_catalog/
Contains product-specific information:
- Product specifications
- Feature comparisons
- Pricing information
- Eligibility criteria

## Document Format Guidelines

1. **File Formats**: PDF, DOCX, TXT, MD
2. **Naming Convention**: `{document_type}_{product}_{region}_{date}.{ext}`
   - Example: `terms_conditions_checking_us_20240101.pdf`
3. **Metadata**: Each document should include metadata in the first few lines:

title: Personal Checking Account Agreement
document_type: account_agreement
product_type: checking
region: US
effective_date: 2024-01-01
confidentiality_level: internal

text

## Adding New Documents

1. Place document in appropriate directory
2. Ensure proper metadata is included
3. Update document index (if using separate index)
4. Run embedding generation pipeline

## Document Categories

### Banking Documents
- account_agreement
- terms_conditions
- privacy_policy
- fee_schedule
- disclosure
- statement_template

### Regulatory Documents
- regulation
- compliance_guideline
- audit_standard
- risk_assessment
- regulatory_notice

### Product Documents
- product_specification
- feature_guide
- pricing_sheet
- eligibility_matrix
- comparison_chart