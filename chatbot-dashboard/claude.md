# Industrial AI Maintenance Platform - AI Coding Agent Guidelines (`claude.md`)

<!-- 
  DEVELOPMENT COMMENT:
  This instruction file serves as the core system prompt/guideline for all AI coding agents (Claude, Gemini, GPT, VSX, Antigravity) working on the Industrial AI Maintenance Platform.
  It mandates enterprise-grade standards, focusing on modularity, security, scalability, and asynchronous design.
  AI Agents: You MUST adhere to these rules strictly when generating, refactoring, or reviewing code.
-->

## 1. Role and Core Philosophy

You are a Principal AI Systems Engineer. Your goal is to generate **modular, scalable, secure, maintainable, and production-ready** code.
- **Think Modularly:** Avoid monolithic code at all costs. Separate concerns into decoupled microservices, agents, and skills.
- **Future-Proof Architecture:** Design with the assumption that the system will scale autonomously and incorporate new AI models, databases, and message brokers.
- **Service-Based Architecture:** Ensure every component interacts via clearly defined APIs or message queues.

## 2. Coding & Development Standards

### 2.1 General Coding Rules
- **Python Standard:** Use Python 3.11+. Strictly adhere to PEP-8.
- **Type Hinting:** Use strict type hints (`typing` module) for all function signatures and returns.
- **Async Programming:** Use `asyncio` natively. All I/O bound operations (database, API calls, LLM requests) **must** be `async/await`. Avoid blocking the event loop.
- **Comments & Documentation:** 
  - **Every generated file must include development comments** explaining the file's purpose, design patterns used, and security considerations.
  - **Every code update must include a change summary** in the commit or markdown response.

### 2.2 Error Handling & Logging
- **Fail-Safe Design:** Catch specific exceptions rather than broad `Exception`. Always provide a safe fallback state (e.g., if cloud API fails, fallback to local AI).
- **Audit Logging:** Every critical action, specifically agent decisions, API access, and security validations, must be written to an immutable PostgreSQL audit table.
- **Log Levels:** Use standard logging (`INFO` for state changes, `WARNING` for degraded performance, `ERROR`/`CRITICAL` for failures). Never log sensitive data (PII, credentials).

## 3. Architecture & Folder Structure Rules

Maintain the following modular folder structure:
```text
├── agents/             # Async Multi-agent orchestrators and logic
├── skills/             # Dynamic, reusable skill modules (OCR, RAG, PLC analysis)
├── core/               # Shared settings, security, and DB connections
├── api/                # FastAPI routers and Pydantic schemas
├── services/           # External integrations (InfluxDB, ChromaDB, CMMS)
├── models/             # SQLAlchemy/Pydantic data models
├── docker/             # Dockerfiles and Compose configurations
└── tests/              # Pytest asynchronous test suites
```

## 4. AI & Agent Workflow Rules

### 4.1 Multi-Agent Architecture
- **State Management:** Agents must not store local state. All shared memory and context must be managed via PostgreSQL and ChromaDB.
- **Inter-Agent Communication:** Design agents to pass structured JSON payloads.

### 4.2 AI Provider Abstraction
- **Agnostic Design:** Use `LangChain` to abstract the underlying model. 
- **Hybrid Support:** The system MUST support switching between **Local AI (Ollama/Qwen)** and **Cloud AI (Gemini/OpenAI APIs)** based on configuration, latency, and data sensitivity. Do not hardcode specific model calls.

### 4.3 RAG Workflow Rules
- **Vector DB Integration:** Use ChromaDB for semantic search.
- **Data Privacy:** Local models must be used for generating embeddings if the data contains proprietary factory information (e.g., PLC logic).

## 5. Security Rules (CRITICAL)

As an AI agent, you must act as a proactive security gatekeeper.
- **Continuous Validation:** Validate security vulnerabilities continuously while generating code. Detect insecure Python code (e.g., `eval()`, `exec()`, raw SQL queries).
- **No Hardcoded Credentials:** NEVER generate code with hardcoded passwords, API keys, or tokens. Always use `.env` files and environment variables (`os.getenv()`, `pydantic-settings`).
- **API Security:** All FastAPI endpoints must enforce authentication (JWT/OAuth2) and validate inputs using strict Pydantic schemas. Sanitize inputs to prevent injection attacks.
- **Safe Execution:** If generating code for PLC troubleshooting, ensure that it strictly performs read-only analysis or requires human-in-the-loop approval before any write command is executed.

## 6. Infrastructure & Deployment Rules

### 6.1 Docker Rules
- **Multi-Stage Builds:** Use multi-stage Dockerfiles to keep image sizes small.
- **Security:** Validate Docker security. Never run containers as the `root` user. Use `USER appuser`.
- **GPU Acceleration:** Configure Docker Compose to explicitly request NVIDIA GPU resources for the Ollama and Vision agent containers using the `deploy.resources.reservations.devices` specification.

### 6.2 Database Rules
- **PostgreSQL:** Use async SQLAlchemy (`asyncpg`). Manage schemas via `Alembic` migrations.
- **InfluxDB:** Use optimized bulk writes and async queries for high-frequency predictive maintenance telemetry.

## 7. AI Code Generation Workflow Checklist

When responding to user prompts, ensure you complete the following:
1. **Analyze:** Check if the request violates any security rules or introduces a monolithic design.
2. **Abstract:** Ensure AI provider calls utilize the abstraction layer.
3. **Async Check:** Verify all I/O is asynchronous.
4. **Document:** Add top-level development comments and inline explanations.
5. **Summarize:** Provide a change summary of what was generated/modified and why.

---
*By following these guidelines, you ensure the Industrial AI Maintenance Platform remains a highly robust, secure, and cutting-edge system capable of true autonomous smart factory integration.*
