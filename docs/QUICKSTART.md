# Quick Start: Semantic Kernel Integration

## Prerequisites
- Python 3.11+
- Azure OpenAI access
- API keys configured

## Setup (5 minutes)

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
```bash
cp .env.example .env
```

Edit `.env` and add your Azure OpenAI credentials:
```bash
AZURE_OPENAI_API_KEY=your_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4-turbo
```

### 3. Run Demo
```bash
python examples/sk_integration_demo.py
```

## Basic Usage

### Single Agent
```python
from src.core.semantic_kernel import SKAccountAgent

agent = SKAccountAgent()
result = await agent.process("What is my account balance?")
print(result['response'])
```

### With Orchestration Service
```python
from src.core.application.services.sk_orchestration_service import SKOrchestrationService

service = SKOrchestrationService()

class Request:
    message = "I want to check my balance"
    context = {"customer_id": "123"}

result = await service.process_chat_request(Request())
print(result['response'])
```

### Start API Server
```bash
uvicorn src.api.main:app --reload
```

Test endpoint:
```bash
curl -X POST "http://localhost:8000/api/v1/chat/conversation" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "What is my account balance?",
    "customer_id": "cust_12345"
  }'
```

## Key Components

| Component | Purpose | File |
|-----------|---------|------|
| KernelFactory | Create SK instances | `kernel_factory.py` |
| Plugins | Banking functions | `plugins.py` |
| SKAgent | Base agent class | `sk_agent.py` |
| Specialized Agents | Domain agents | `specialized_agents.py` |
| Orchestration | Service layer | `sk_orchestration_service.py` |

## Next Steps
- Review `docs/PHASE1_IMPLEMENTATION.md` for details
- Explore `examples/sk_integration_demo.py` for more examples
- Check API documentation at `/docs` when server is running
