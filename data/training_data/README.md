# Fine-tuning datasets
# Training Data

This directory contains training data for fine-tuning agents and evaluating system performance.

## Structure
training_data/
├── conversations/
│ ├── banking_conversations.json # Annotated conversations
│ ├── customer_service_dialogues.csv # Customer service dialogues
│ └── multilingual_conversations/ # Non-English conversations
├── qa_pairs/
│ ├── banking_qa_pairs.csv # Question-answer pairs
│ ├── compliance_qa.json # Compliance questions
│ └── product_qa/ # Product-specific Q&A
├── fine_tuning/
│ ├── datasets/ # Formatted datasets
│ ├── prompts/ # Prompt templates
│ └── completions/ # Expected completions
├── evaluation/
│ ├── test_cases.json # Test scenarios
│ ├── golden_answers.csv # Correct answers for evaluation
│ └── benchmark_results/ # Performance benchmarks
└── synthetic/
├── generated_conversations/ # AI-generated conversations
└── augmented_data/ # Data augmentation files

## Data Formats

### Conversations Format (JSON)
```json
{
  "conversation_id": "conv_001",
  "customer_profile": {
    "customer_type": "individual",
    "segment": "premium",
    "tenure_months": 24
  },
  "messages": [
    {
      "role": "customer",
      "content": "I need to check my account balance",
      "timestamp": "2024-01-15T10:30:00Z"
    },
    {
      "role": "agent",
      "content": "I can help you with that. For security, I'll need to verify your identity first.",
      "timestamp": "2024-01-15T10:30:05Z"
    }
  ],
  "intent": "balance_inquiry",
  "sentiment": "neutral",
  "resolution": "successful"
}

Q&A Pairs Format (CSV)
csv
question,answer,category,difficulty,source
"What's my account balance?","You can check your balance by logging into online banking or visiting an ATM.","account",1,"faq"
"How do I wire money?","To wire money, you'll need the recipient's account and routing numbers. Fees may apply.","transfers",2,"policy"
Usage Guidelines
Privacy: No real customer data

Diversity: Include various scenarios and customer types

Quality: Regular validation of data quality

Versioning: Track changes to training data