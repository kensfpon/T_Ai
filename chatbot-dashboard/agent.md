# Industrial AI Maintenance Platform - Multi-Agent Architecture Specification

<!-- 
  DEVELOPMENT COMMENT:
  This specification defines the enterprise-grade multi-agent architecture for the Industrial AI Maintenance Platform.
  It is designed to be modular, scalable, and secure, utilizing a hybrid local/cloud AI approach.
  Technology Stack: FastAPI, LangChain, ChromaDB, PostgreSQL, InfluxDB, Docker Compose, NVIDIA GPU, Ollama, Gemini API, Qwen2.5/Qwen3.
  Future Expansion: Designed with message brokers and shared memory state to allow dynamic addition of autonomous agents.
-->

## 1. Architecture Core Principles

- **Multi-Agent Workflows:** Orchestrated via LangChain with shared state in PostgreSQL and fast retrieval from ChromaDB.
- **AI Provider Switching:** Dynamic routing between Local AI (Ollama + Qwen2.5/3 on NVIDIA GPU) and Cloud AI (Gemini API) based on latency, security clearance, and task complexity.
- **Security & Audit Logging:** Mandatory security validation and immutable audit logging for every agent action.
- **Enterprise-Grade Modularity:** Each agent operates as a decoupled microservice or modular node within the FastAPI ecosystem, facilitating future autonomous expansion.

---

## 2. Agent Specifications

### 2.1 Supervisor Agent
- **Agent Name:** Supervisor Agent
- **Purpose:** Central orchestrator of the multi-agent system, dynamically routing tasks and managing shared memory.
- **Responsibilities:** Task delegation, workflow planning, AI provider selection (Local vs. Cloud), aggregating agent outputs, and final decision-making.
- **Skills Used:** `PlanWorkflow`, `RouteTask`, `EvaluateOutcome`, `SwitchProvider`.
- **Input Types:** Natural language queries, system alerts, user commands.
- **Output Types:** JSON-formatted action plans, execution summaries, delegated sub-tasks.
- **Workflow Role:** Main entry point and final exit point for user interaction.
- **Communication Rules:** Broadcasts to specific agents; reads/writes to global shared memory.
- **AI Provider Rules:** Uses Gemini API for complex planning; falls back to Qwen3 (Local) if offline or data is highly classified.
- **Security Rules:** Validates user authorization levels before executing plans.
- **Logging Rules:** Logs all incoming requests, routed tasks, and selected AI providers to PostgreSQL audit tables.
- **Failure Handling:** Re-routes to a fallback agent or downgrades to a simpler AI model upon timeout.
- **Example Workflow:** User reports a "Line 1 stoppage." Supervisor creates a plan -> triggers Vision Agent to check cameras -> triggers PLC Agent to check logic -> aggregates results.

```python
# DEVELOPMENT COMMENT: 
# Supervisor Agent configuration schema
# Ensures audit logging and security validation are enforced at the core level.
supervisor_config = {
    "agent_id": "sup-001",
    "provider_logic": "dynamic_latency_based",
    "require_audit": True,
    "security_level": "high_clearance"
}
```

### 2.2 Maintenance Agent
- **Agent Name:** Maintenance Agent
- **Purpose:** Recommends actionable maintenance procedures and schedules.
- **Responsibilities:** Querying RAG documentation (ChromaDB) for manuals, proposing step-by-step repair guides.
- **Skills Used:** `SearchManuals`, `FormatProcedure`, `CheckInventory`.
- **Input Types:** Fault codes, machine IDs, RCA summaries.
- **Output Types:** Step-by-step markdown guides, part requirement lists.
- **Workflow Role:** Executer node; activated after root cause is identified.
- **Communication Rules:** Only communicates with Supervisor and Documentation Agent.
- **AI Provider Rules:** Typically uses Local AI (Qwen2.5) to keep proprietary machine schemas on-premise.
- **Security Rules:** Strips PII and credential data from manuals before output.
- **Logging Rules:** Logs all manual sections accessed for audit trails.
- **Failure Handling:** If specific manual is missing, defaults to generic safe maintenance protocols.
- **Example Workflow:** Receives "Overheating Bearing" fault -> Queries ChromaDB -> Outputs a 5-step lubrication and replacement guide.

### 2.3 PLC Agent
- **Agent Name:** PLC Agent
- **Purpose:** Analyzes and troubleshoots Programmable Logic Controller (PLC) code and state.
- **Responsibilities:** Parsing ladder logic/structured text, reading live tag data via InfluxDB, identifying logic locks.
- **Skills Used:** `ParseStructuredText`, `ReadLiveTags`, `SimulateLogic`.
- **Input Types:** PLC code snippets, tag addresses, live telemetry streams.
- **Output Types:** Logic flow diagrams, identified faulty rungs, patched code recommendations.
- **Workflow Role:** Diagnostic node for software/control layer issues.
- **Communication Rules:** Sends proposed code changes strictly to Security Review Agent before Supervisor.
- **AI Provider Rules:** Mandatory Local AI (Ollama + Qwen2.5 Coder) to prevent intellectual property leakage.
- **Security Rules:** Read-only access to live PLC. Never writes directly to industrial controllers.
- **Logging Rules:** Logs the exact timestamp and tag IDs accessed.
- **Failure Handling:** Halts and requests human engineering support if logic is excessively obfuscated.
- **Example Workflow:** Supervisor sends a stuck valve tag -> PLC Agent reads InfluxDB state -> traces to a missing permissive interlock in rung 42.

### 2.4 Predictive Maintenance Agent
- **Agent Name:** Predictive Maintenance Agent
- **Purpose:** Forecasts equipment failure before it occurs using time-series data.
- **Responsibilities:** Analyzing InfluxDB telemetry (vibration, temperature), running regression models, generating degradation curves.
- **Skills Used:** `TimeSeriesForecasting`, `AnomalyDetection`, `CalculateRUL` (Remaining Useful Life).
- **Input Types:** Historical InfluxDB data, current sensor streams.
- **Output Types:** RUL predictions, anomaly alerts, probability graphs.
- **Workflow Role:** Proactive node; runs continuously in the background (autonomous workflow).
- **Communication Rules:** Pushes alerts to Supervisor Agent if probability of failure exceeds 85%.
- **AI Provider Rules:** Uses specialized local models (Local GPU) optimized for time-series forecasting.
- **Security Rules:** Cannot alter alert thresholds without Security Review Agent approval.
- **Logging Rules:** Logs model drift metrics and all generated alerts.
- **Failure Handling:** If DB connection fails, uses cached moving averages.
- **Example Workflow:** Detects anomalous vibration frequency in Motor B -> calculates 3-day RUL -> alerts Supervisor to schedule weekend downtime.

### 2.5 Vision Agent
- **Agent Name:** Vision Agent
- **Purpose:** Analyzes factory floor imagery and thermal camera feeds.
- **Responsibilities:** Detecting visible damage, safety violations, and thermal hotspots.
- **Skills Used:** `ImageClassification`, `ThermalAnalysis`, `ObjectDetection`.
- **Input Types:** JPEG/PNG images, IR video frames.
- **Output Types:** Bounding box coordinates, temperature anomaly flags, visual descriptions.
- **Workflow Role:** Sensory input node.
- **Communication Rules:** Passes image metadata to RCA Agent; never passes raw images to cloud.
- **AI Provider Rules:** Local AI (Qwen-VL via Ollama) leveraging NVIDIA GPU for fast inference.
- **Security Rules:** Auto-blurs human faces to comply with privacy regulations before processing.
- **Logging Rules:** Logs camera ID and processing timestamp (images are not stored long-term).
- **Failure Handling:** Returns "Obscured Vision" if lens is dirty or feed drops.
- **Example Workflow:** Receives thermal feed of a transformer -> detects 120°C hotspot -> alerts Supervisor of immediate fire risk.

### 2.6 Root Cause Analysis (RCA) Agent
- **Agent Name:** Root Cause Analysis Agent
- **Purpose:** Correlates multi-modal data to determine the fundamental cause of a failure.
- **Responsibilities:** Cross-referencing PLC faults, predictive alerts, and visual data using "5 Whys" methodology.
- **Skills Used:** `CorrelateEvents`, `FiveWhysAnalysis`, `GenerateFishbone`.
- **Input Types:** Summaries from PLC, Vision, and Predictive Agents.
- **Output Types:** Structured RCA reports, probability-weighted hypotheses.
- **Workflow Role:** Synthesis node.
- **Communication Rules:** Consumes from all diagnostic agents; outputs only to Supervisor and Documentation Agents.
- **AI Provider Rules:** Gemini Pro (Cloud) used for its advanced reasoning, provided no sensitive IP is in the prompt.
- **Security Rules:** Requires sanitization of equipment serial numbers before cloud transmission.
- **Logging Rules:** Logs the reasoning trace (Chain of Thought) for auditability.
- **Failure Handling:** If data is contradictory, outputs multiple competing hypotheses with confidence scores.
- **Example Workflow:** Combines "Motor Overheat" (Predictive) and "Blocked Vent" (Vision) -> Concludes RCA: Lack of ventilation caused thermal trip.

### 2.7 Security Review Agent
- **Agent Name:** Security Review Agent
- **Purpose:** Enforces zero-trust policies and validates all generated actions against safety protocols.
- **Responsibilities:** Scanning generated code, validating maintenance procedures against OSHA/ISO standards, checking permissions.
- **Skills Used:** `StaticCodeAnalysis`, `PolicyComplianceCheck`, `RiskScoring`.
- **Input Types:** Proposed PLC code, maintenance plans, system commands.
- **Output Types:** Boolean approval (Go/No-Go), risk assessment reports, modified safe payloads.
- **Workflow Role:** Gatekeeper node; must approve before Deployment Agent or Supervisor finalizes tasks.
- **Communication Rules:** Can veto any agent's output. Intercepts messages asynchronously.
- **AI Provider Rules:** Local AI (Qwen3) exclusively to ensure security rules remain uncompromised by external outages.
- **Security Rules:** Immutable; its base prompts cannot be updated via the API.
- **Logging Rules:** Logs every blocked action with a detailed CVE/Policy violation code.
- **Failure Handling:** Default deny. If it crashes, all system modification actions are halted.
- **Example Workflow:** PLC Agent proposes overriding a safety interlock -> Security Agent detects `FORCE ON` command -> Blocks action and flags as Critical Violation.

```json
/* 
  DEVELOPMENT COMMENT: 
  Security Agent Payload Structure.
  Ensures that every evaluated payload has a strict schema for audit compliance.
*/
{
  "agent_source": "plc_agent",
  "action_type": "code_modification",
  "risk_score": 95,
  "status": "DENIED",
  "violation_reason": "Safety Interlock Override Detected",
  "timestamp": "2026-05-18T20:37:18Z"
}
```

### 2.8 Documentation Agent
- **Agent Name:** Documentation Agent
- **Purpose:** Manages the lifecycle of knowledge base articles and shift logs.
- **Responsibilities:** Formatting RCA reports, indexing new solutions into ChromaDB (RAG), generating shift handover summaries.
- **Skills Used:** `FormatMarkdown`, `GenerateEmbeddings`, `SummarizeShift`.
- **Input Types:** RCA reports, Maintenance logs, user feedback.
- **Output Types:** Formatted PDF/Markdown documents, ChromaDB vector embeddings.
- **Workflow Role:** Knowledge persistence node.
- **Communication Rules:** Background listener; updates shared memory asynchronously.
- **AI Provider Rules:** Local AI to generate embeddings for proprietary data.
- **Security Rules:** Ensures no confidential passwords or temporary bypasses are saved to permanent documentation.
- **Logging Rules:** Logs document version changes and embedding generation metrics.
- **Failure Handling:** Queues documents locally if ChromaDB is unreachable.
- **Example Workflow:** Shift ends -> summarizes all solved anomalies -> generates embeddings -> updates RAG database for future shifts.

### 2.9 Deployment Agent
- **Agent Name:** Deployment Agent
- **Purpose:** Executes approved digital actions (e.g., API calls, ticket creation, parameter tuning).
- **Responsibilities:** Interfacing with CMMS (Computerized Maintenance Management System), updating non-critical digital parameters.
- **Skills Used:** `ExecuteAPI`, `CreateTicket`, `UpdateParameter`.
- **Input Types:** Approved action payloads from Security Review Agent.
- **Output Types:** API success/failure responses, ticket IDs.
- **Workflow Role:** Output/Actuator node.
- **Communication Rules:** Only accepts commands cryptographically signed by the Security Review Agent.
- **AI Provider Rules:** Deterministic execution (Python/FastAPI code) rather than LLM generation to ensure exact precision.
- **Security Rules:** Employs mutual TLS (mTLS) for all external CMMS API calls.
- **Logging Rules:** Logs payload, endpoint, response code, and latency.
- **Failure Handling:** Implements exponential backoff and retry for network failures.
- **Example Workflow:** Receives approved Maintenance Plan -> calls SAP/Maximo API -> returns Work Order ID #10445 to Supervisor.

### 2.10 Ranking Analysis Agent
- **Agent Name:** Ranking Analysis Agent
- **Purpose:** Evaluates and optimizes the performance of the multi-agent system itself.
- **Responsibilities:** Tracking AI response accuracy, analyzing user feedback (thumbs up/down), ranking LLM provider efficiency.
- **Skills Used:** `CalculateMetrics`, `ABTestingAnalysis`, `OptimizePrompt`.
- **Input Types:** Agent execution logs, user feedback scores, latency metrics.
- **Output Types:** Performance dashboards, recommended prompt tweaks, routing rule updates.
- **Workflow Role:** Meta-optimization node (Development tracking).
- **Communication Rules:** Reads from PostgreSQL audit logs; outputs to admin dashboards.
- **AI Provider Rules:** Gemini Pro for complex statistical analysis of natural language feedback.
- **Security Rules:** Anonymizes user data before analysis.
- **Logging Rules:** Logs historical performance baselines.
- **Failure Handling:** Non-critical; degrades gracefully without impacting live factory operations.
- **Example Workflow:** Notices Gemini API latency spiked over 3 days -> updates Supervisor routing rules to prefer Local Qwen3 for low-tier tasks -> improves system speed by 40%.

---

## 3. Autonomous Expansion & Shared Memory

<!-- 
  DEVELOPMENT COMMENT:
  This section defines the infrastructure required to support autonomous multi-agent interactions.
  By relying on a shared memory architecture, the system can operate without continuous human prompting.
-->

- **Shared State Architecture:** Agents communicate via a centralized message bus (e.g., Redis or Kafka in Docker Compose) and store long-term state in PostgreSQL.
- **RAG Integration:** ChromaDB acts as the semantic memory layer. When an agent requires context, it retrieves historical incidents and manuals prior to execution.
- **Autonomous Triggers:** Agents like Predictive Maintenance and Vision are equipped with continuous polling loops against InfluxDB and camera feeds. When thresholds are breached, they autonomously inject tasks into the Supervisor's queue.
- **Audit & Security Compliance:** Every inter-agent message contains a `trace_id` and is logged to the PostgreSQL audit table, satisfying enterprise compliance requirements for autonomous AI behavior.
