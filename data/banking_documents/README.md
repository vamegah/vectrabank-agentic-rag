# Banking Documents

This directory contains banking documents for the VectraBank RAG system.

## Directory Structure
banking_documents/
├── policies/
│ ├── account_policies/
│ │ ├── checking_account_policy.pdf
│ │ ├── savings_account_policy.docx
│ │ └── joint_account_policy.pdf
│ ├── loan_policies/
│ │ ├── personal_loan_policy.pdf
│ │ ├── mortgage_policy.pdf
│ │ └── auto_loan_policy.docx
│ └── compliance_policies/
│ ├── anti_money_laundering.pdf
│ ├── kyc_procedures.docx
│ └── data_privacy_policy.pdf
├── procedures/
│ ├── customer_onboarding/
│ │ ├── new_account_setup.pdf
│ │ └── identity_verification.docx
│ ├── transactions/
│ │ ├── wire_transfer_procedure.pdf
│ │ └── check_processing.docx
│ └── operations/
│ ├── branch_operations.pdf
│ └── atm_management.docx
├── regulatory/
│ ├── federal_regulations/
│ │ ├── truth_in_savings.pdf
│ │ └── fair_credit_reporting.pdf
│ ├── state_regulations/
│ │ └── [state-specific regulations]
│ └── international/
│ └── basel_iii.pdf
├── product_information/
│ ├── accounts/
│ │ ├── checking_accounts.pdf
│ │ ├── savings_accounts.docx
│ │ └── certificates_of_deposit.pdf
│ ├── loans/
│ │ ├── personal_loans.pdf
│ │ ├── mortgages.docx
│ │ └── home_equity_loans.pdf
│ └── investments/
│ ├── mutual_funds.pdf
│ └── retirement_accounts.docx
├── forms/
│ ├── account_application.pdf
│ ├── loan_application.docx
│ └── wire_transfer_form.pdf
└── reports/
├── annual_reports/
├── financial_statements/
└── audit_reports/


## Document Guidelines

1. **Format**: Use PDF, DOCX, or TXT formats
2. **Naming**: Use descriptive, lowercase names with underscores
3. **Structure**: Maintain consistent folder structure
4. **Updates**: Version documents when updated
5. **Sensitive Data**: Do not include real customer data

## Adding New Documents

1. Place document in appropriate category folder
2. Update this README if adding new categories
3. Run the data ingestion script to process and index
