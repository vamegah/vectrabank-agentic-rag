# Copilot Instructions for vectrabank-agentic-rag

## Project Overview
vectrabank-agentic-rag is a modular, agentic Retrieval-Augmented Generation (RAG) platform for banking, designed for compliance, extensibility, and cloud-native deployment. The codebase uses strong separation of concerns, domain-driven design, and orchestration patterns to support complex workflows and integrations.

## Architecture & Key Patterns
- **Domain-Driven Design:**
	- Core abstractions, domain models, and aggregates: [src/core/domain/](src/core/domain/)
	- Application services and ports: [src/core/application/](src/core/application/)
- **Agent System:**
	- Base classes, factories, and plugins: [src/agents/](src/agents/)
	- Specialized agents: [src/agents/specialized/](src/agents/specialized/)
	- Plugins (Semantic Kernel pattern): [src/agents/plugins/](src/agents/plugins/)
	- Dynamic agent instantiation: [src/agents/factories/](src/agents/factories/)
- **Orchestration Layer:**
	- Business workflows (sequential, parallel, saga, etc.): [src/orchestration/](src/orchestration/)
- **Retrieval Layer:**
	- RAG logic, chunking, embedding, vector store integrations: [src/retrieval/](src/retrieval/)
- **API Layer:**
	- FastAPI-based, versioned endpoints: [src/api/v1/](src/api/v1/)
	- API gateway, middleware, schemas: [src/api/gateway/](src/api/gateway/)
- **Infrastructure:**
	- Azure, Terraform, Kubernetes manifests: [infrastructure/](infrastructure/), [.azure/](.azure/)
- **Monitoring & Security:**
	- Observability: [src/monitoring/](src/monitoring/)
	- Security modules: [src/security/](src/security/)

## Developer Workflows
- **Build & Lint:** Use `Makefile` for common commands:
	- `make build` — Build the project
	- `make test` — Run all tests
	- `make lint` — Lint codebase
- **Local Development:**
	- Use [docker-compose.yml](docker-compose.yml) for local stack
	- Environment variables: `.env.example`
- **Testing:**
	- Tests mirror `src/` structure under [src/tests/](src/tests/)
	- Types: unit, integration, e2e, performance
- **CI/CD:**
	- GitHub Actions: [.github/workflows/](.github/workflows/)
	- Azure Pipelines: [.azure/pipelines/](.azure/pipelines/)
- **Pre-commit:**
	- Hooks: [.pre-commit-config.yaml](.pre-commit-config.yaml)

## Project-Specific Conventions
- **Configuration:**
	- All environment and agent configs: [config/](config/)
	- Feature flags: [config/feature-flags.yaml](config/feature-flags.yaml)
- **Agent Factories:**
	- Register new agents/plugins in [src/agents/factories/](src/agents/factories/)
- **Plugins:**
	- Extend agent skills via [src/agents/plugins/](src/agents/plugins/)
- **Data:**
	- Knowledge base, embeddings: [data/](data/)
- **Docs:**
	- Architecture, data flow, security: [docs/architecture/](docs/architecture/)

## Integration Points
- **Azure Services:**
	- Integrations: [src/core/infrastructure/azure/](src/core/infrastructure/azure/)
- **Messaging:**
	- Event bus, message handlers: [src/core/infrastructure/messaging/](src/core/infrastructure/messaging/)
- **Cache:**
	- Redis, distributed cache: [src/core/infrastructure/cache/](src/core/infrastructure/cache/)
- **API Gateway:**
	- Routing, circuit breaker, load balancer: [src/api/gateway/](src/api/gateway/)

## Examples
- **Add a new agent:**
	- Implement in [src/agents/specialized/](src/agents/specialized/)
	- Register in the relevant factory
	- Update orchestration if needed
- **Add a new workflow:**
	- Implement in [src/orchestration/workflows/](src/orchestration/workflows/)
	- Register with the workflow engine
- **Add a new retrieval strategy:**
	- Implement in [src/retrieval/retrieval_strategies/](src/retrieval/retrieval_strategies/)

## References
- [docs/architecture/](docs/architecture/) — System design, data flow, security
- [config/](config/) — All environment and agent configuration
- [Makefile](Makefile), [.pre-commit-config.yaml](.pre-commit-config.yaml) — Developer workflow automation

---

For questions or unclear patterns, consult the architecture docs or reach out to project maintainers.
