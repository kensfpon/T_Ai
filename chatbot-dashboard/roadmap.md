# Industrial AI Maintenance Platform — Development Roadmap & Folder Structure

<!--
  DEVELOPMENT COMMENT:
  This document defines the official, phased development roadmap and canonical folder structure
  for the Industrial AI Maintenance Platform (IAMP).
  It is the single source of truth for sprint planning, AI agent code generation, and architecture reviews.
  All AI coding agents (Claude, Gemini, Antigravity, GPT) must align generated code to the phases
  and folder structure defined below.
  Technology Stack: FastAPI · LangChain · ChromaDB · PostgreSQL · InfluxDB · Ollama · Gemini API · Docker Compose · NVIDIA GPU
-->

---

## Executive Summary

The Industrial AI Maintenance Platform (IAMP) is a production-grade, multi-agent smart factory system
that enables predictive maintenance, autonomous root cause analysis, PLC troubleshooting,
and AI-powered knowledge retrieval. Development is structured into 5 progressive phases,
each delivering independently valuable, deployable increments while building toward full autonomy.

---

## Full Folder Structure (All Phases)

```
iamp/                                      # Project Root
│
├── .env.example                           # Environment variable template (no real credentials)
├── .gitignore                             # Prevents sensitive files from being committed
├── claude.md                              # AI agent coding guidelines (see claude.md)
├── agent.md                               # Multi-agent architecture specification
├── skill.md                               # Skill system specification
├── roadmap.md                             # This file
│
├── docker/                                # Docker infrastructure
│   ├── docker-compose.base.yml            # Base services (PostgreSQL, ChromaDB, Redis)
│   ├── docker-compose.phase1.yml          # Phase 1: Chatbot + RAG stack
│   ├── docker-compose.phase2.yml          # Phase 2: Predictive Maintenance stack
│   ├── docker-compose.phase3.yml          # Phase 3: Multi-agent + PLC stack
│   ├── docker-compose.phase4.yml          # Phase 4: Vision + full autonomy
│   ├── docker-compose.prod.yml            # Production-grade compose override
│   ├── Dockerfile.api                     # FastAPI application image
│   ├── Dockerfile.worker                  # Background worker/agent image
│   └── Dockerfile.ollama                  # Ollama GPU-enabled image
│
├── core/                                  # Platform-wide shared foundations
│   ├── __init__.py
│   ├── config.py                          # Pydantic-Settings config loader (reads from .env)
│   ├── security.py                        # JWT, OAuth2, credential validation utilities
│   ├── logging.py                         # Structured audit logging configuration
│   ├── exceptions.py                      # Custom exception hierarchy
│   └── dependencies.py                    # FastAPI dependency injection (DB sessions, auth)
│
├── api/                                   # FastAPI routers and schemas
│   ├── __init__.py
│   ├── main.py                            # Application entrypoint, router registration
│   ├── middleware.py                       # CORS, rate limiting, request logging
│   ├── routers/
│   │   ├── chat.py                        # Phase 1: Chat and RAG query endpoints
│   │   ├── documents.py                   # Phase 1: PDF ingestion endpoints
│   │   ├── maintenance.py                 # Phase 2: Maintenance schedule endpoints
│   │   ├── sensors.py                     # Phase 2: Sensor data endpoints
│   │   ├── agents.py                      # Phase 3: Agent task management endpoints
│   │   ├── plc.py                         # Phase 3: PLC analysis endpoints
│   │   ├── vision.py                      # Phase 4: Vision analysis endpoints
│   │   └── admin.py                       # All phases: Admin and audit log endpoints
│   └── schemas/
│       ├── chat.py                        # Request/Response schemas for chat
│       ├── documents.py                   # Schemas for document ingestion
│       ├── maintenance.py                 # Schemas for maintenance records
│       └── agents.py                      # Schemas for agent task payloads
│
├── agents/                                # Multi-agent orchestration layer (Phase 3+)
│   ├── __init__.py
│   ├── base.py                            # Abstract BaseAgent class
│   ├── supervisor.py                      # Supervisor Agent: planning and routing
│   ├── maintenance.py                     # Maintenance Agent
│   ├── plc.py                             # PLC Agent
│   ├── predictive.py                      # Predictive Maintenance Agent
│   ├── vision.py                          # Vision Agent
│   ├── rca.py                             # Root Cause Analysis Agent
│   ├── security_review.py                 # Security Review Agent (gatekeeper)
│   ├── documentation.py                   # Documentation Agent
│   ├── deployment.py                      # Deployment Agent
│   └── ranking.py                         # Ranking Analysis Agent
│
├── skills/                                # Reusable, shared skill modules (Phase 1+)
│   ├── __init__.py
│   ├── registry.py                        # Dynamic skill loader and registry
│   ├── rag_search.py                      # RAG Search Skill (ChromaDB semantic search)
│   ├── troubleshooting.py                 # Troubleshooting Skill
│   ├── root_cause_analysis.py             # RCA Skill
│   ├── predictive_analysis.py             # Predictive Analysis Skill
│   ├── sensor_analysis.py                 # Sensor Analysis Skill
│   ├── plc_analysis.py                    # PLC Analysis Skill
│   ├── ocr.py                             # OCR Skill
│   ├── vision_analysis.py                 # Vision Analysis Skill
│   ├── ranking.py                         # Ranking Skill
│   ├── statistics.py                      # Statistics Skill
│   ├── security_validation.py             # Security Validation Skill (middleware)
│   ├── code_review.py                     # Code Review Skill
│   ├── documentation.py                   # Documentation Skill
│   ├── deployment.py                      # Deployment Skill
│   └── api_validation.py                  # API Validation Skill
│
├── services/                              # External service integration adapters
│   ├── __init__.py
│   ├── ai_provider.py                     # AI provider abstraction (Ollama/Gemini/OpenAI)
│   ├── chroma_service.py                  # ChromaDB async client
│   ├── influx_service.py                  # InfluxDB async client
│   ├── postgres_service.py                # PostgreSQL async client (asyncpg)
│   ├── pdf_ingestion.py                   # PDF parsing and chunking pipeline
│   ├── embedding_service.py               # Embedding generation (Local or Cloud)
│   └── cmms_service.py                    # CMMS (Maximo/SAP) integration adapter
│
├── models/                                # Data models
│   ├── __init__.py
│   ├── database.py                        # Async SQLAlchemy engine setup
│   ├── audit_log.py                       # Immutable audit log ORM model
│   ├── document.py                        # Ingested document ORM model
│   ├── maintenance_record.py              # Maintenance task ORM model
│   ├── agent_task.py                      # Agent task queue ORM model
│   └── sensor_reading.py                  # Sensor snapshot ORM model
│
├── migrations/                            # Alembic database migrations
│   ├── env.py
│   ├── alembic.ini
│   └── versions/
│       └── 001_initial_schema.py          # Initial schema migration
│
├── workers/                               # Background async workers (Celery or ARQ)
│   ├── __init__.py
│   ├── ingestion_worker.py                # PDF ingestion background task
│   └── prediction_worker.py              # Continuous predictive monitoring loop
│
└── tests/                                 # Async test suite (Pytest + HTTPX)
    ├── conftest.py                         # Shared fixtures and test DB setup
    ├── phase1/
    │   ├── test_chat.py
    │   ├── test_rag.py
    │   └── test_ingestion.py
    ├── phase2/
    │   └── test_predictive.py
    ├── phase3/
    │   └── test_agents.py
    └── security/
        └── test_security_validation.py
```

---

## Phase 1 — AI Chatbot, RAG & PDF Knowledge Base

<!--
  DEVELOPMENT COMMENT:
  Phase 1 establishes the foundational data layer and conversational AI interface.
  This phase delivers immediate value by enabling technicians to query technical manuals via natural language.
  Key integration: Ollama (local LLM) + ChromaDB (vector store) + FastAPI (API layer).
  No cloud APIs are required for this phase, ensuring air-gapped deployment is possible.
-->

### Phase 1 Goal
Deliver a **fully functional, production-ready AI Chatbot** that allows factory technicians to query technical manuals, maintenance guides, and historical incident reports using natural language. All AI inference runs locally on-premises using Ollama and NVIDIA GPU.

### Phase 1 Deliverables

| # | Deliverable                    | Description                                                   |
|---|-------------------------------|---------------------------------------------------------------|
| 1 | PDF Ingestion Pipeline         | Upload PDFs → Parse → Chunk → Generate Embeddings → Store in ChromaDB |
| 2 | Semantic RAG Search            | Natural language query → ChromaDB → Ranked relevant chunks   |
| 3 | AI Chatbot API                 | Stateful conversational endpoint powered by Ollama (Qwen2.5)  |
| 4 | Local AI Integration (Ollama)  | Qwen2.5 model running locally via Ollama with GPU acceleration |
| 5 | Document Management API        | REST endpoints for PDF upload, status tracking, deletion       |
| 6 | PostgreSQL Audit Logging       | All queries and ingestion events logged immutably              |
| 7 | Docker Compose Stack           | One-command local deployment of all Phase 1 services          |

### Phase 1 Services (Docker Compose)

```yaml
# docker/docker-compose.phase1.yml
# DEVELOPMENT COMMENT: Phase 1 minimal stack for local, air-gapped deployment.
# GPU passthrough is configured for the Ollama service.
services:
  postgres:
    image: postgres:16-alpine
    env_file: .env
    # USER: postgres — NOTE: Use non-root for production override

  chromadb:
    image: chromadb/chroma:latest
    volumes:
      - chroma_data:/chroma/chroma

  ollama:
    image: ollama/ollama:latest
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
    volumes:
      - ollama_models:/root/.ollama

  api:
    build:
      context: .
      dockerfile: docker/Dockerfile.api
    env_file: .env
    depends_on: [postgres, chromadb, ollama]
    ports:
      - "8000:8000"

  worker:
    build:
      context: .
      dockerfile: docker/Dockerfile.worker
    env_file: .env
    depends_on: [postgres, chromadb, ollama]
```

### Phase 1 Data Flow

```
[Technician PDF Upload]
         │
         ▼
[POST /api/documents/ingest]           ← FastAPI Router
         │
         ▼
[pdf_ingestion.py]                     ← Service: Parse, chunk PDF text
         │
         ▼
[embedding_service.py]                 ← Service: Generate embeddings via Ollama
         │
         ▼
[chroma_service.py]                    ← Service: Store vectors + metadata in ChromaDB
         │
         ▼
[PostgreSQL: documents table]          ← Model: Log ingestion record + audit entry

----------------------------------------------------------------------

[Technician Chat Query]
         │
         ▼
[POST /api/chat/query]                 ← FastAPI Router (JWT validated)
         │
         ▼
[rag_search_skill.py]                  ← Skill: Semantic search against ChromaDB
         │
         ▼
[ai_provider.py → Ollama/Qwen2.5]     ← Service: LLM generates answer with RAG context
         │
         ▼
[POST /api/chat Response]              ← Structured response + citations
         │
         ▼
[PostgreSQL: audit_log table]          ← Model: Immutable audit log entry
```

### Phase 1 File Implementation Guide

#### `core/config.py` — Environment-based Configuration
```python
# DEVELOPMENT COMMENT:
# Central configuration using pydantic-settings.
# All sensitive values (DB URLs, API keys) are loaded from environment variables.
# NEVER hardcode credentials. Use .env files and os.getenv() only.
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_name: str = "Industrial AI Maintenance Platform"
    # Database
    postgres_url: str  # Loaded from POSTGRES_URL env var
    # ChromaDB
    chroma_host: str = "chromadb"
    chroma_port: int = 8001
    # AI Provider (local default for air-gapped security)
    default_ai_provider: str = "ollama"  # "ollama" | "gemini" | "openai"
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "qwen2.5:14b"
    gemini_api_key: str | None = None  # Optional: loaded from GEMINI_API_KEY env var

    class Config:
        env_file = ".env"

settings = Settings()
```

#### `services/ai_provider.py` — AI Provider Abstraction Layer
```python
# DEVELOPMENT COMMENT:
# This is the critical abstraction layer that decouples all agent/skill logic
# from the specific LLM provider. Adding a new provider requires only a new
# branch in get_llm(), ensuring all 15+ skills remain unchanged.
# Security: API keys are never logged.
from langchain_ollama import ChatOllama
from langchain_google_genai import ChatGoogleGenerativeAI
from core.config import settings

async def get_llm(provider: str | None = None):
    """Returns a configured LangChain LLM instance based on the active provider."""
    active_provider = provider or settings.default_ai_provider
    if active_provider == "ollama":
        return ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model)
    elif active_provider == "gemini":
        if not settings.gemini_api_key:
            raise EnvironmentError("GEMINI_API_KEY is not set in environment.")
        return ChatGoogleGenerativeAI(model="gemini-2.0-flash", google_api_key=settings.gemini_api_key)
    else:
        raise ValueError(f"Unsupported AI provider: {active_provider}")
```

#### `services/pdf_ingestion.py` — PDF Parsing Pipeline
```python
# DEVELOPMENT COMMENT:
# Handles the complete PDF → Chunks → Embeddings pipeline for RAG.
# Chunking strategy uses RecursiveCharacterTextSplitter for semantic coherence.
# This is a background async task to avoid blocking the API event loop.
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from services.embedding_service import generate_embeddings
from services.chroma_service import add_documents

async def ingest_pdf(file_path: str, document_id: str) -> int:
    """Ingests a PDF: parse → chunk → embed → store. Returns number of chunks stored."""
    loader = PyPDFLoader(file_path)
    pages = await loader.aload()

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)
    chunks = splitter.split_documents(pages)

    embeddings = await generate_embeddings([c.page_content for c in chunks])
    await add_documents(chunks=chunks, embeddings=embeddings, source_id=document_id)
    return len(chunks)
```

### Phase 1 Sprint Plan

| Sprint | Duration | Goals |
|--------|----------|-------|
| Sprint 1.1 | Week 1–2 | Project scaffolding, Docker Compose, PostgreSQL migrations, `.env` setup |
| Sprint 1.2 | Week 3–4 | Ollama integration, AI provider abstraction layer, Qwen2.5 pull + test |
| Sprint 1.3 | Week 5–6 | PDF ingestion service, ChromaDB integration, embedding pipeline |
| Sprint 1.4 | Week 7–8 | RAG Search skill, Chat API endpoint, conversational context |
| Sprint 1.5 | Week 9–10 | Audit logging, security validation, pytest test suite, documentation |

### Phase 1 Success Criteria

- [ ] Technician can upload a PDF and receive a 200 OK with a document ID.
- [ ] Semantic search returns relevant chunks from uploaded manuals within 2 seconds (local GPU).
- [ ] Chatbot provides factually grounded answers with citations to source document pages.
- [ ] All chatbot queries are immutably logged in the PostgreSQL audit table.
- [ ] The entire stack runs with a single `docker compose -f docker/docker-compose.phase1.yml up` command.
- [ ] Zero hardcoded credentials exist in the codebase (validated by CI security scan).

---

## Future Phases Overview

| Phase | Focus | Key Technologies Added |
|-------|-------|------------------------|
| **Phase 2** | Predictive Maintenance + Sensor Analytics | InfluxDB, Qwen time-series models, alerting |
| **Phase 3** | Multi-Agent Workflows + PLC Troubleshooting | LangChain agents, PostgreSQL agent state, PLC parsers |
| **Phase 4** | Vision Analysis + Root Cause Analysis | Qwen-VL, thermal imaging, RCA engine |
| **Phase 5** | Full Autonomy + Gemini Cloud + CMMS Integration | Gemini API, mTLS CMMS, self-optimizing routing |

---

## Cross-Phase Principles

- **Security First:** `security_validation_skill` is injected into all phases from Phase 1.
- **Audit Everything:** PostgreSQL `audit_log` table is populated from Phase 1 onward.
- **Local by Default:** All phases prefer Local AI (Ollama/Qwen on GPU). Cloud AI is additive.
- **No Breaking Changes:** Each phase extends the folder structure without restructuring prior phases.
- **One-Command Deploy:** Each phase maintains its own `docker-compose.phaseN.yml` override.
