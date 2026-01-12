# Makefile for VectraBank Agentic RAG System

.PHONY: help install dev test lint format security clean docker-up docker-down docker-build deploy

# Default target
help:
	@echo "VectraBank Agentic RAG System - Available Commands:"
	@echo ""
	@echo "Development:"
	@echo "  install          Install dependencies"
	@echo "  dev              Install development dependencies"
	@echo "  dev-env          Setup development environment"
	@echo "  test             Run tests"
	@echo "  test-cov         Run tests with coverage"
	@echo "  lint             Run linters"
	@echo "  format           Format code"
	@echo "  security         Run security checks"
	@echo "  type-check       Run type checking"
	@echo ""
	@echo "Docker:"
	@echo "  docker-up        Start all services with docker-compose"
	@echo "  docker-down      Stop all services"
	@echo "  docker-build     Build Docker images"
	@echo "  docker-logs      View Docker logs"
	@echo ""
	@echo "Database:"
	@echo "  db-migrate       Run database migrations"
	@echo "  db-seed          Seed database with sample data"
	@echo ""
	@echo "Deployment:"
	@echo "  deploy-dev       Deploy to development environment"
	@echo "  deploy-staging   Deploy to staging environment"
	@echo "  deploy-prod      Deploy to production environment"
	@echo ""
	@echo "Utilities:"
	@echo "  clean            Clean temporary files"
	@echo "  docs             Generate documentation"
	@echo "  pre-commit       Install pre-commit hooks"

# Development
install:
	@echo "Installing dependencies..."
	pip install -e .[azure,ai,api,data,monitoring,utils]

dev:
	@echo "Installing development dependencies..."
	pip install -e .[dev,azure,ai,api,data,monitoring,utils]

dev-env:
	@echo "Setting up development environment..."
	cp .env.example .env
	@echo "Please update .env with your configuration"
	pre-commit install
	mkdir -p logs data/embeddings data/documents

test:
	@echo "Running tests..."
	pytest tests/unit -v

test-cov:
	@echo "Running tests with coverage..."
	pytest tests/ --cov=src --cov-report=html --cov-report=term

lint:
	@echo "Running linters..."
	flake8 src tests
	isort --check-only src tests
	black --check src tests

format:
	@echo "Formatting code..."
	isort src tests
	black src tests

security:
	@echo "Running security checks..."
	bandit -r src -c pyproject.toml
	safety check

type-check:
	@echo "Running type checking..."
	mypy src

# Docker
docker-up:
	@echo "Starting Docker services..."
	docker-compose up -d

docker-down:
	@echo "Stopping Docker services..."
	docker-compose down

docker-build:
	@echo "Building Docker images..."
	docker-compose build

docker-logs:
	@echo "Showing Docker logs..."
	docker-compose logs -f

# Database
db-migrate:
	@echo "Running database migrations..."
	alembic upgrade head

db-seed:
	@echo "Seeding database..."
	python scripts/seed_database.py

# Deployment
deploy-dev:
	@echo "Deploying to development environment..."
	@echo "Environment: development"
	@echo "Please ensure you have Azure CLI configured"
	az deployment group create \
		--resource-group vectrabank-dev-rg \
		--template-file infrastructure/azure/bicep/main.bicep \
		--parameters environment=development

deploy-staging:
	@echo "Deploying to staging environment..."
	@echo "Environment: staging"
	az deployment group create \
		--resource-group vectrabank-staging-rg \
		--template-file infrastructure/azure/bicep/main.bicep \
		--parameters environment=staging

deploy-prod:
	@echo "Deploying to production environment..."
	@echo "Environment: production"
	@echo "WARNING: This will deploy to production!"
	@read -p "Are you sure? (y/n): " sure && [ $${sure:-n} = y ]
	az deployment group create \
		--resource-group vectrabank-prod-rg \
		--template-file infrastructure/azure/bicep/main.bicep \
		--parameters environment=production

# Utilities
clean:
	@echo "Cleaning temporary files..."
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type d -name ".coverage" -exec rm -rf {} +
	find . -type d -name "htmlcov" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type f -name ".Python" -delete
	find . -type f -name "pip-log.txt" -delete
	find . -type f -name "pip-delete-this-directory.txt" -delete

docs:
	@echo "Generating documentation..."
	pdoc src --html --output-dir docs/api --force

pre-commit:
	@echo "Installing pre-commit hooks..."
	pre-commit install
	pre-commit autoupdate

# Agents
agents-start:
	@echo "Starting agent system..."
	python src/agents/main.py

agents-train:
	@echo "Training agents..."
	python scripts/train_agents.py --config config/agent-configurations/training.yaml

# Data
data-ingest:
	@echo "Ingesting banking documents..."
	python scripts/ingest_documents.py \
		--source data/banking_documents \
		--config config/data-ingestion.yaml

# Monitoring
monitoring-start:
	@echo "Starting monitoring services..."
	docker-compose -f docker-compose.monitoring.yml up -d

monitoring-stop:
	@echo "Stopping monitoring services..."
	docker-compose -f docker-compose.monitoring.yml down

# Data Processing
process-documents:
	@echo "Processing banking documents..."
	@python scripts/data-ingestion/process_banking_documents.py data/banking_documents --recursive

generate-embeddings:
	@echo "Generating embeddings..."
	@python scripts/data-ingestion/generate_embeddings.py --processed-dir data/processed_documents

validate-data:
	@echo "Validating data quality..."
	@python scripts/data-ingestion/validate_data_quality.py

# Training
train-agents:
	@echo "Fine-tuning agents..."
	@python scripts/agent-training/finetune_agents.py --method local --model microsoft/DialoGPT-small

# Monitoring
monitor-performance:
	@echo "Monitoring agent performance..."
	@python scripts/monitoring/agent_performance_monitor.py --time-range 24h

run-tests:
	@echo "Running test scenarios..."
	@python -m pytest tests/ -v

# Deployment
setup-infrastructure:
	@echo "Setting up Azure infrastructure..."
	@python scripts/deployment/setup_azure_infrastructure.py --dry-run

deploy-agents:
	@echo "Deploying agents..."
	@python scripts/deployment/deploy_agents.py --environment staging --method containers

# Complete Pipeline
data-pipeline: process-documents generate-embeddings validate-data

training-pipeline: train-agents

deployment-pipeline: setup-infrastructure deploy-agents

all: data-pipeline training-pipeline deployment-pipeline

.PHONY: process-documents generate-embeddings validate-data train-agents monitor-performance run-tests setup-infrastructure deploy-agents data-pipeline training-pipeline deployment-pipeline all