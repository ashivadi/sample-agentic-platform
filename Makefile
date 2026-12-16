# Makefile for the Agentic Platform
# Run `make help` to see available commands

.PHONY: help install test test-unit test-cov lint security labs clean dev\:envsetup

PORT ?= 8080

#==============================================================================
# Help
#==============================================================================

help:
	@echo "Agentic Platform - Make Commands"
	@echo ""
	@echo "Setup & Testing:"
	@echo "  make install              Install dependencies"
	@echo "  make test                 Run local tests (live test skipped)"
	@echo "  make test LIVE=1          Run local tests, start chat dependencies and agent, then smoke-test Bedrock"
	@echo "  AWS_PROFILE=default AWS_REGION=us-west-2 make test LIVE=1 WITH_BEDROCK_TEMP_API_KEY=1"
	@echo "                            Also generate a temporary Bedrock key and reload LiteLLM"
	@echo "  make test LIVE=1 PORT=8081 Use another local agent port"
	@echo "                            Test-started agents and containers are cleaned up automatically"
	@echo "  make test-unit            Run unit tests only"
	@echo "  make test-cov             Run tests with coverage"
	@echo "  make lint                 Run linter"
	@echo "  make security             Run gitleaks"
	@echo ""
	@echo "Run Locally:"
	@echo "  make dev:envsetup                  Create local Compose and agentic_chat .env files"
	@echo "  make dev:envsetup WITH_BEDROCK_TEMP_API_KEY=1   Also generate a short-lived Bedrock token"
	@echo "  make dev:deps                      Start local dependencies (Postgres, Redis, LiteLLM, etc.)"
	@echo "  make dev:deps-stop                 Stop local dependencies"
	@echo "  make dev <name> [PORT=<port>]      Run agent or MCP server locally"
	@echo "  make service <name>                Run a gateway service locally"
	@echo ""
	@echo "Build & Deploy:"
	@echo "  make build <name>                  Build container image"
	@echo "  make deploy-eks <name>             Build + deploy to EKS"
	@echo "  make deploy-ac <name>              Build + deploy to AgentCore"
	@echo ""
	@echo "Available:"
	@echo "  Agents:   agentic_chat, agentic_rag, jira_agent, langgraph_chat, strands_glue_athena"
	@echo "  MCP:      bedrock_kb_mcp_server"
	@echo "  Services: memory_gateway, retrieval_gateway"
	@echo ""
	@echo "Other:"
	@echo "  make labs                 Start Jupyter Lab"
	@echo "  make clean                Remove cache files and local Compose and agentic_chat .env files"

#==============================================================================
# Setup & Testing
#==============================================================================

install:
	uv sync

# Local tests require no running services:
#   make test
# Start Docker first, then run local tests and an automatically managed live test:
#   make test LIVE=1
# Generate a fresh temporary Bedrock key using your host AWS credentials:
#   AWS_PROFILE=default AWS_REGION=us-west-2 make test LIVE=1 WITH_BEDROCK_TEMP_API_KEY=1
# Override the agent model or port when the runner starts a new agent:
#   AGENTIC_CHAT_MODEL_ID=amazon.ergo-1.0 make test LIVE=1 PORT=8081
# A healthy existing agent is reused. Test-started agents and containers are cleaned up.
# A stack started entirely by the test is shut down with make dev:deps-stop.
# Services already running before the test are preserved, along with data volumes.
test:
	LIVE=0 uv run pytest
ifeq ($(LIVE),1)
	uv run python scripts/run_live_tests.py --port "$(PORT)" $(if $(filter 1,$(WITH_BEDROCK_TEMP_API_KEY)),--with-bedrock)
endif

test-unit:
	uv run pytest tests/unit/

# Real-Postgres integration tests. Needs a migrated local Postgres (make dev:deps && uv run alembic upgrade head).
# --confcutdir skips tests/conftest.py, which mocks the database drivers.
test-integ-db:
	uv run pytest tests/integ/gateways/memory_gateway/test_memory_gateway_pg_scoping.py --confcutdir=tests/integ

test-cov:
	uv run pytest --cov=src/agentic_platform --cov-report=term-missing

lint:
	uv run ruff check src/

security:
	gitleaks detect .

#==============================================================================
# Run Locally
#==============================================================================

dev\:envsetup:
	uv run python scripts/setup_dev_env.py $(if $(filter 1,$(WITH_BEDROCK_TEMP_API_KEY)),--with-bedrock)

# make dev:deps
dev\:deps:
	docker compose up -d

# make dev:deps-stop
dev\:deps-stop:
	docker compose down

# make dev agentic_chat
dev:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make dev <name>"; exit 1; fi
	cd src && uv run --env-file agentic_platform/agent/$(NAME)/.env -- \
		uvicorn agentic_platform.agent.$(NAME).server:app --reload --port $(PORT)

# make dev:mcp bedrock_kb_mcp_server
dev\:mcp:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make dev:mcp <name>"; exit 1; fi
	cd src && uv run --env-file agentic_platform/mcp_server/$(NAME)/.env -- \
		python -m agentic_platform.mcp_server.$(NAME).server

# make service memory_gateway
service:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make service <name>"; exit 1; fi
	cd src && uv run --env-file agentic_platform/service/$(NAME)/.env -- \
		uvicorn agentic_platform.service.$(NAME).server:app --reload

#==============================================================================
# Build & Deploy
#==============================================================================

# make build agentic-chat
build:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make build <name>"; exit 1; fi
	./deploy/build-container.sh $(NAME) agent

# make build:mcp bedrock-kb-mcp-server
build\:mcp:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make build:mcp <name>"; exit 1; fi
	./deploy/build-container.sh $(NAME) mcp_server

# make deploy-eks agentic-chat
deploy-eks:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make deploy-eks <name>"; exit 1; fi
	./deploy/build-container.sh $(NAME) agent
	./deploy/deploy-application.sh $(NAME) agent

# make deploy-eks:mcp bedrock-kb-mcp-server
deploy-eks\:mcp:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make deploy-eks:mcp <name>"; exit 1; fi
	./deploy/build-container.sh $(NAME) mcp_server
	./deploy/deploy-mcp-server.sh $(NAME)

# make deploy-ac agentic_chat
deploy-ac:
	$(eval NAME := $(filter-out $@,$(MAKECMDGOALS)))
	@if [ -z "$(NAME)" ]; then echo "Usage: make deploy-ac <name>"; exit 1; fi
	./deploy/build-container.sh $(NAME) agent
	cd infrastructure/stacks/agentcore-runtime && terraform apply -var-file="$(NAME).tfvars" -auto-approve

deploy-gateways:
	./deploy/deploy-gateways.sh --build

#==============================================================================
# Other
#==============================================================================

labs:
	uv run jupyter lab

clean:
	rm -f -- .env src/agentic_platform/agent/agentic_chat/.env
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Catch-all for positional arguments
%:
	@:
