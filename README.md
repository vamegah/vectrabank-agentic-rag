# VectraBank: Agentic RAG for Banking

An enterprise-grade multi-agent Retrieval Augmented Generation (RAG) system built for banking applications using Microsoft Azure and Semantic Kernel.

## Overview

VectraBank is a production-ready multi-agent AI system designed to handle complex customer queries in the banking domain. By combining Semantic Kernel, Azure AI services, and a modular agent architecture, this system provides intelligent, context-aware responses while maintaining compliance with banking regulations.

### Key Features

- **Multi-Agent Architecture**: 7 specialized agents (Router, Coordinator, Account, Loan, Fraud, Document, Support)
- **Semantic Kernel Integration**: Full SK implementation with plugins, planners, and orchestration
- **Agentic RAG**: Complete RAG pipeline with Azure AI Search vector storage
- **Azure Services**: OpenAI (GPT-4), AI Search, Cosmos DB, Redis Cache
- **Enterprise Security**: Authentication, authorization, PII detection, audit logging
- **Production Ready**: Docker, Kubernetes, monitoring, comprehensive testing

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    API Layer (FastAPI)                      │
│              /api/v1/chat/conversation                      │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│         Enhanced SK Orchestration Service                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ SK Router    │  │ SK Coordinator│  │ RAG Service  │     │
│  │ Agent        │  │ Agent         │  │              │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ 5 Specialized SK Agents                              │  │
│  │ Account | Loan | Fraud | Document | Support         │  │
│  └──────────────────────────────────────────────────────┘  │
└────────────────────────┬────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┬───────────────┐
         │               │               │               │
         ▼               ▼               ▼               ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│ Semantic     │ │ Azure AI     │ │ Cosmos DB    │ │ Redis Cache  │
│ Kernel       │ │ Search       │ │ (State)      │ │ (Fast)       │
│ + GPT-4      │ │ (Vectors)    │ │              │ │              │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
```

## Quick Start

### Prerequisites

- Python 3.11+
- Azure Account with OpenAI access
- Azure AI Search service
- Azure Cosmos DB account
- Redis (optional, for caching)

### Installation

```bash
# Clone repository
git clone https://github.com/yourusername/vectrabank-agentic-rag.git
cd vectrabank-agentic-rag

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your Azure credentials
```

### Configuration

Update `.env` with your Azure credentials:

```bash
# Azure OpenAI
AZURE_OPENAI_API_KEY=your_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4-turbo

# Azure AI Search
AZURE_SEARCH_SERVICE_ENDPOINT=https://your-search.search.windows.net
AZURE_SEARCH_API_KEY=your_key_here

# Cosmos DB
COSMOS_DB_ENDPOINT=https://your-cosmos.documents.azure.com:443/
COSMOS_DB_KEY=your_key_here
```

### Run Application

```bash
# Start the application
python start.py

# Or use uvicorn directly
uvicorn src.api:app --reload --port 8000
```

Access the application:
- API: http://localhost:8000
- Documentation: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

## Testing

```bash
# Run all tests
python run_tests.py all

# Run specific test suites
python run_tests.py unit
python run_tests.py integration
python run_tests.py e2e

# Run with pytest directly
pytest tests/ -v
pytest tests/ --cov=src
```

## API Usage

### Chat Endpoint

```bash
curl -X POST "http://localhost:8000/api/v1/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What are the requirements for opening a savings account?",
    "customer_id": "cust_12345",
    "session_id": "session_abc"
  }'
```

### Available Agents

| Agent | Purpose | Capabilities |
|-------|---------|-------------|
| Router | Route queries to appropriate agents | Intent recognition, load balancing |
| Coordinator | Orchestrate multi-agent workflows | Sequential/Stepwise planning |
| Account | Handle account queries | Balance, transactions, statements |
| Loan | Process loan applications | Eligibility, rates, applications |
| Fraud | Detect suspicious activities | Pattern recognition, risk scoring |
| Document | Retrieve banking documents | Semantic search, RAG |
| Support | General customer support | FAQs, product info |

## Deployment

### Docker

```bash
# Build image
docker build -f Dockerfile.prod -t vectrabank:latest .

# Run container
docker run -p 8000:8000 --env-file .env vectrabank:latest
```

### Kubernetes

```bash
# Deploy to Kubernetes
kubectl apply -f k8s-deployment.yaml

# Check status
kubectl get pods -l app=vectrabank
```

### Azure

```bash
# Automated deployment
python deploy.py production

# Manual deployment
az webapp up --name vectrabank --resource-group vectrabank-rg
```

## Project Structure

```
vectrabank-agentic-rag/
├── src/
│   ├── api/                    # FastAPI application
│   ├── core/
│   │   ├── semantic_kernel/    # SK integration (agents, plugins, planners)
│   │   ├── infrastructure/     # Azure services (Search, Cosmos, Redis)
│   │   └── application/        # Orchestration services
│   ├── agents/                 # Agent implementations
│   ├── monitoring/             # Observability setup
│   └── security/               # Security components
├── tests/                      # Comprehensive test suite
│   ├── unit/                   # Unit tests
│   ├── integration/            # Integration tests
│   ├── e2e/                    # End-to-end tests
│   └── performance/            # Load tests
├── config/                     # Configuration files
├── docs/                       # Documentation
├── infrastructure/             # IaC (Terraform, Kubernetes)
├── scripts/                    # Utility scripts
└── examples/                   # Usage examples
```

## Documentation

- [Quick Start Guide](docs/QUICKSTART.md)
- [User Guide](docs/USER_GUIDE.md)
- [Security Guide](docs/SECURITY.md)
- [Phase 1: Semantic Kernel](docs/PHASE1_IMPLEMENTATION.md)
- [Phase 2: Azure Services](docs/PHASE2_IMPLEMENTATION.md)
- [Phase 3: Testing](docs/PHASE3_IMPLEMENTATION.md)
- [Phase 4: Deployment](docs/PHASE4_IMPLEMENTATION.md)
- [Production Checklist](PRODUCTION_CHECKLIST.md)
- [Final Summary](FINAL_PROJECT_SUMMARY.md)

## Technology Stack

- **Framework**: Python 3.11, FastAPI, Pydantic
- **AI/ML**: Semantic Kernel 1.2+, Azure OpenAI (GPT-4)
- **Azure Services**: AI Search, Cosmos DB, Redis Cache
- **Testing**: pytest, pytest-asyncio, pytest-cov
- **Deployment**: Docker, Kubernetes, Azure App Service
- **Monitoring**: Application Insights, OpenTelemetry

## Performance

- Response time: <1s (target: <2s)
- Error rate: 0% (target: <1%)
- Cache hit ratio: 70-80%
- Concurrent requests: 10+
- Test coverage: 85%+

## Security

- Azure AD authentication
- JWT token-based authorization
- PII detection and masking
- Encryption at rest and in transit
- Rate limiting
- Audit logging
- GDPR, PCI-DSS, SOX compliant

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details on our code of conduct and the process for submitting pull requests.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Support

- Documentation: [docs/](docs/)
- Issues: [GitHub Issues](https://github.com/yourusername/vectrabank-agentic-rag/issues)
- Email: support@vectrabank.com

## Acknowledgments

- Microsoft Azure AI Services
- Semantic Kernel Team
- Multi-Agent AI Systems with Microsoft Azure course

