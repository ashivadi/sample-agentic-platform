# Agentic Platform

A sample of what an agentic platform might look like on AWS. The repo demonstrates multiple compute layer options, a shared core library, gateway services, and a collection of agents built with different frameworks — all wired together as a working reference architecture.

It's organized as a **monorepo** so that coding agents (Claude Code, Kiro, Cursor, etc.) can see the full picture in one place. A tree of `AGENTS.md` files helps these tools navigate the codebase — the root [AGENTS.md](AGENTS.md) acts as a table of contents pointing to domain-specific guides for [infrastructure](infrastructure/AGENTS.md), [Kubernetes](k8s/AGENTS.md), [application code](src/agentic_platform/AGENTS.md), [bootstrap](bootstrap/AGENTS.md), [tests](tests/AGENTS.md), and [labs](labs/AGENTS.md). The `CLAUDE.md` file simply says "see AGENTS.md" so the same scaffolding works across different tools.

## Project Status

This sample is actively maintained. Contributions welcome — see [Contributing](#contributing).

## Architecture at a Glance

The platform is organized into layered infrastructure stacks that you compose based on your needs:

```
┌─────────────────────────────────────────────────────────────┐
│                      Applications                           │
│  Agents · MCP Servers · Memory Gateway · Retrieval Gateway  │
├──────────────┬──────────────────────────────┬───────────────┤
│   Option A   │                              │   Option B    │
│  Kubernetes  │      Knowledge Layer         │  AgentCore    │
│  (EKS +      │  (Bedrock Knowledge Base)    │  (ECS +       │
│   Helm)      │                              │   AgentCore   │
│              │                              │   Runtime)    │
├──────────────┴──────────────────────────────┴───────────────┤
│                    Foundation Stack                          │
│          VPC · Subnets · NAT · Security Groups              │
└─────────────────────────────────────────────────────────────┘
```

### Infrastructure Stacks

| Stack | Path | Purpose |
|-------|------|---------|
| **Foundation** | `infrastructure/stacks/foundation/` | Networking (VPC, subnets, NAT gateways, security groups). Deployed first — everything else builds on top. |
| **Platform EKS** | `infrastructure/stacks/platform-eks/` | EKS cluster, IRSA roles, Cognito, Aurora PostgreSQL, ElastiCache, bastion host, and the LiteLLM gateway deployed in-cluster. |
| **Platform AgentCore** | `infrastructure/stacks/platform-agentcore/` | "Lite" compute layer using ECS/Fargate. Deploys the LiteLLM gateway in ECS along with Cognito, Aurora, ElastiCache, and a bastion host. |
| **AgentCore Runtime** | `infrastructure/stacks/agentcore-runtime/` | Deploys individual agents into Amazon Bedrock AgentCore Runtime. Uses **Terraform workspaces** — one workspace per agent — to minimize duplicated infrastructure code. |
| **Knowledge Layer** | `infrastructure/stacks/knowledge-layer/` | Sets up a Bedrock Knowledge Base for RAG. Plans to evolve into a more sophisticated retrieval layer as more examples are added. |

### Choosing a Compute Layer

You deploy the **Foundation** stack first, then pick one of two paths:

**Option A — Kubernetes (EKS):** Full control. Deploy the `platform-eks` stack, then deploy agents and services via Helm charts under `k8s/`. The LLM gateway, telemetry collectors, and other platform shims run in the cluster alongside your agents.

**Option B — AgentCore (ECS + Managed Runtime):** Less operational overhead. Deploy the `platform-agentcore` stack to get the LLM gateway running in ECS, then deploy agents into AgentCore Runtime using the `agentcore-runtime` stack (one Terraform workspace per agent).

Both paths share the same agent code. Every agent implements the **AgentCore interface** (port `8080`, `/invocations` endpoint), so it's up to you where you deploy.

### Lifecycle Separation

The platform distinguishes between two lifecycles:

- **Platform infrastructure** (LLM gateway, telemetry, auth shims) — changes infrequently, managed by the platform team.
- **Application code** (agents, MCP servers, supporting services) — changes frequently, deployed independently by application teams.

This separation is reflected in the stack design and the Helm chart layout.

## Architecture Diagrams

### EKS-Based Architecture
![High Level Architecture](media/highlevel-architecture.png)

### Agent Process Architecture
![Agent Process Architecture](media/agent-design.png)

Each agent runs as a FastAPI server sharing a core package with types, client abstractions, and middleware. Agents don't hold IAM roles directly — they connect to AWS resources through gateway services (LLM Gateway, Memory Gateway, Retrieval Gateway) that use IRSA. All inter-service communication is authenticated via JWT tokens validated against the IDP's public cert. Telemetry is collected via OpenTelemetry and pushed to X-Ray, CloudWatch, and OpenSearch.

### AgentCore Architecture
![AgentCore Architecture](media/agentcore-arch.png)

A managed approach using Amazon Bedrock AgentCore primitives with ECS for the gateway layer and AgentCore Runtime for agent execution.

## Repository Layout

| Directory | What's in it |
|-----------|-------------|
| `infrastructure/` | Terraform stacks and 20+ reusable modules |
| `k8s/` | Helm charts and per-application values for EKS deployments |
| `src/agentic_platform/` | Agent implementations, shared core library, gateway services, MCP servers, and tools |
| `labs/` | 5 learning modules with 25+ Jupyter notebooks |
| `bootstrap/` | CloudFormation templates for bootstrapping AWS accounts |
| `deploy/` | Build and deploy scripts |
| `tests/` | Unit and integration tests |

## Agents

Sample agents built with different frameworks — all sharing the same interface (port `8080`, `/invocations`, `/health`):

| Agent | Framework | Description |
|-------|-----------|-------------|
| `agentic_chat` | Strands | General-purpose chat agent |
| `agentic_rag` | Strands | RAG agent backed by Bedrock Knowledge Base |
| `langgraph_chat` | LangGraph | Chat agent using LangGraph workflows |
| `jira_agent` | Strands | Jira integration agent |
| `strands_glue_athena` | Strands | AWS Glue & Athena data agent |

See [AGENTS.md](AGENTS.md) for the full development guide.

## Labs

Five progressive modules that take you from fundamentals to production:

| Module | Topic | What You'll Learn |
|--------|-------|-------------------|
| **1** | Prompt Engineering & Evaluation | Bedrock Converse API, chain-of-thought, few-shot, RAG basics, function calling, evaluation |
| **2** | Common Agentic Patterns | Prompt chaining, routing, parallelization, orchestration, evaluator-optimizer |
| **3** | Building Agentic Applications | Agent memory, tools, retrieval, framework interoperability |
| **4** | Multi-Agent Systems & MCP | MCP servers & clients, multi-agent delegation, agent graphs, AgentCore tools |
| **5** | Deployment & Infrastructure | OpenTelemetry, LLM gateway, memory gateway, streaming, scaling |

Only Module 5 requires the platform to be deployed. To run labs locally:

```bash
uv sync
uv run jupyter lab
```

See [labs/README.md](labs/README.md) for detailed instructions.

## Getting Started

### Local Development Quickstart

Prerequisites: [Python 3.12](https://www.python.org/), [uv](https://github.com/astral-sh/uv), [Docker](https://docs.docker.com/engine/install/)

```bash
# Clone and install
git clone https://github.com/aws-samples/sample-agentic-platform.git
cd sample-agentic-platform
uv sync
make clean

# Generate the local .env files for Compose and agentic_chat
make dev:envsetup

# Optional: use your host AWS profile to generate a short-lived Bedrock token
AWS_PROFILE=default AWS_REGION=us-west-2 make dev:envsetup WITH_BEDROCK_TEMP_API_KEY=1

# Start supporting services (Postgres, Redis, LiteLLM, Memory Gateway)
make dev:deps

# Run the chat agent with the default model and leave it running
make dev agentic_chat # uses AGENTIC_CHAT_MODEL_ID=anthropic.claude-sonnet-5-5 by default

# To use another model, run one of these commands instead
# AGENTIC_CHAT_MODEL_ID=anthropic.claude-sonnet-5-5 make dev agentic_chat
# AGENTIC_CHAT_MODEL_ID=amazon.ergo-1.0 make dev agentic_chat
# AGENTIC_CHAT_MODEL_ID=anthropic.claude-opus-5-5 make dev agentic_chat
# AGENTIC_CHAT_MODEL_ID=openai.gpt-6.2-astra make dev agentic_chat
# AGENTIC_CHAT_MODEL_ID=openai.gpt-6.2-sol make dev agentic_chat
```

Set `AGENTIC_CHAT_MODEL_ID` to any model alias in the local LiteLLM config. If the variable is unset in both your shell and the agent’s `.env`, the agent uses Sonnet 5.5.

Once the agent starts, run these commands in a second terminal. The health check confirms the agent is listening. The chat request also requires LiteLLM to have working Amazon Bedrock credentials.

```bash
curl --fail-with-body http://localhost:8080/health

curl --fail-with-body http://localhost:8080/invoke \
  -H 'Content-Type: application/json' \
  -d '{"message":{"role":"user","content":[{"type":"text","text":"What is 17 times 23?"}]}}'
```

To run the local test suite, use `make test`. Tests for the absent `diy_agent` and `pydanticai_agent` implementations are skipped until those packages are available again.

With Docker running and valid host AWS credentials, use `make test-integ` to automatically start the services needed for a live chat integration test against Bedrock. It defaults to AWS profile `default`, region `us-west-2`, and generating a fresh temporary Bedrock key:

```bash
make test-integ
# AWS_PROFILE=default AWS_REGION=us-west-2 make test-integ WITH_BEDROCK_TEMP_API_KEY=1

# Override the AWS profile and region
# AWS_PROFILE=my-profile AWS_REGION=us-east-1 make test-integ

# Reuse existing credentials without generating a new key
# make test-integ WITH_BEDROCK_TEMP_API_KEY=0

# Use another model and port for an agent started by the test runner
# AGENTIC_CHAT_MODEL_ID=amazon.ergo-1.0 make test-integ PORT=8081
```

Run `make test` for the local suite and `make test-integ` for the live chat integration test. The integration runner creates any missing env files, generates the temporary key by default, starts Postgres, Redis, and LiteLLM, and waits for LiteLLM readiness. Generating a new key also recreates LiteLLM so it loads the refreshed credentials. The runner reuses a healthy agent at `http://localhost:8080` or starts one using the configured model and `PORT`. It checks `/health` and `/invoke` and requires working Bedrock credentials in LiteLLM.

After success, failure, or interruption, the runner stops its agent and stops and removes the Compose containers it started. A stack started entirely by the test is shut down with `make dev:deps-stop`. Services that were already running before the test stay running, and named data volumes are preserved. Set `AGENTIC_CHAT_BASE_URL` to test an existing endpoint directly, with its services and credentials already configured. Key generation defaults to disabled for an existing endpoint. Pytest excludes tests marked `e2e` by default, and `make test-integ` explicitly selects the live test using that marker.

To evaluate answer correctness, run the arithmetic eval using the same automatic startup, AWS defaults, and cleanup:

```bash
make test-evals
# AWS_PROFILE=default AWS_REGION=us-west-2 make test-evals WITH_BEDROCK_TEMP_API_KEY=1
```

The initial case in `tests/evals/arithmetic.jsonl` asks "What is 17 times 23?" and checks for the number `391` in the assistant's answer. The pytest eval lives alongside the dataset in `tests/evals/test_agentic_chat_arithmetic.py` and is excluded from the default local suite through its `e2e` marker.

Each pytest run through `make test-evals` overwrites `tests/evals/reports/evals.xml` with JUnit test outcomes and failure details, and `evals.log` with the question, expected answer, actual answer, and PASS or FAIL result. These generated reports are ignored by the root `.gitignore`. The examples `tests/evals/reports/example.xml` and `tests/evals/reports/example_evals.log` illustrate passing results, with the example log taken from a mocked HTTP response. These files contain eval test logs; the separate agent process logs are not included.

To try the MCP server as well, run this from the repository root in another terminal:

```bash
# Run an MCP server
make dev:mcp bedrock_kb_mcp_server
```

When you’re done, stop the foreground processes with `Ctrl+C`, then run this from the repository root:

```bash
make dev:deps-stop
```

`make dev:envsetup` uses the root and `agentic_chat` `env.example` files and shares a local LiteLLM key between them. It preserves any existing `.env` files and reports missing or mismatched keys.

With `WITH_BEDROCK_TEMP_API_KEY=1`, the command uses your active host AWS credentials and writes a short-lived token and its region to the root `.env`. Replace `default` and `us-west-2` with your profile and Bedrock region. Omit `AWS_PROFILE` to use your default credentials. The token is valid for up to one hour and may expire sooner if the AWS session ends. To refresh it, rerun the opt-in command and run `docker compose up -d --no-deps --force-recreate litellm` if LiteLLM is already running.

Run `make help` to see all available commands.

### Deploying to AWS

See [DEPLOYMENT.md](DEPLOYMENT.md).

## Security

Run security scans before submitting changes:

- [Checkov](https://www.checkov.io/2.Basics/Installing%20Checkov.html)
- [Bandit](https://bandit.readthedocs.io/en/latest/)
- [Gitleaks](https://github.com/gitleaks/gitleaks)

**Suppressed Warnings**: Review suppressed warnings in the codebase before using any code in your environment.

See [CONTRIBUTING](CONTRIBUTING.md#security-issue-notifications) for more information.

## Contributing

We welcome contributions. Items on the roadmap include:

1. Improving the bootstrap experience
2. Structured GitOps for deployments
3. Additional labs on advanced agent topics
4. Test harness & eval suite
5. More agent examples from the labs into the sample platform
6. Expanding the knowledge/retrieval layer

## Authors

- Tanner McRae
- Randy DeFauw
- James Levine

## License

This library is licensed under the MIT-0 License. See the LICENSE file.
