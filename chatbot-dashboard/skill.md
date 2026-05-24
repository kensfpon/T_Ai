# Industrial AI Maintenance Platform - Skill System Specification

<!-- 
  DEVELOPMENT COMMENT:
  This specification defines the universal, dynamic skill system for the Industrial AI Maintenance Platform.
  Skills are designed as asynchronous, modular functions that can be dynamically loaded and shared across multiple agents.
  This architecture abstracts the underlying AI providers (Local Ollama/Qwen vs. Cloud Gemini API) and enforces strict security and audit logging across all executions.
-->

## 1. Skill Architecture Overview

- **Async & Modular Design:** Every skill is an isolated asynchronous Python module (`async def execute_skill(...)`) managed by a FastAPI skill registry, allowing for non-blocking IO operations.
- **Dynamic Skill Loading:** Agents query the skill registry at runtime to load available skills based on their assigned roles and permissions.
- **AI Provider Abstraction:** LangChain is used to abstract the LLM interface. Skills request generic LLM capabilities, and a routing layer determines whether to route to Cloud (Gemini API) or Local (Ollama/Qwen) based on payload sensitivity and latency requirements.
- **Security & Audit Logging:** The `Security Validation Skill` acts as middleware. All skill inputs and outputs are validated for unsafe code, hardcoded credentials, and API security. Every skill execution is logged in PostgreSQL.

---

## 2. Skill Specifications

### 2.1 RAG Search Skill
- **Skill Name:** `rag_search_skill`
- **Purpose:** Retrieves highly relevant technical manuals, maintenance history, and specifications from the vector database.
- **Input:** Natural language query, metadata filters (e.g., equipment_id).
- **Output:** Ranked list of text chunks with source citations and similarity scores.
- **Internal Workflow:** Generates embedding for query -> Performs similarity search in ChromaDB -> Ranks and formats results.
- **Dependencies:** ChromaDB, LangChain Embeddings.
- **Security Validation:** Sanitizes query to prevent prompt injection or vector poisoning attempts.
- **AI Provider Usage:** Local AI (Qwen/Ollama) to generate embeddings, keeping proprietary data queries on-premise.
- **Error Handling:** Returns an empty list and logs a warning if ChromaDB is unreachable.
- **Logging Rules:** Logs search query, applied filters, and top 3 returned document IDs.
- **Example Usage:** `await rag_search_skill(query="bearing lubrication steps", filters={"machine": "conveyor_belt_A"})`
- **Related Agents:** Maintenance Agent, Documentation Agent.

### 2.2 Troubleshooting Skill
- **Skill Name:** `troubleshooting_skill`
- **Purpose:** Synthesizes symptoms and manuals into step-by-step repair actions.
- **Input:** Machine fault code, symptoms list, retrieved RAG context.
- **Output:** Markdown-formatted step-by-step diagnostic and repair guide.
- **Internal Workflow:** Compiles symptoms and context -> Prompts LLM for logical progression -> Formats output.
- **Dependencies:** RAG Search Skill.
- **Security Validation:** Ensures output does not suggest bypassing physical safety interlocks.
- **AI Provider Usage:** Gemini API for complex synthesis, fallback to Qwen (Local) if internet is down.
- **Error Handling:** Gracefully handles missing RAG context by suggesting general diagnostic steps.
- **Logging Rules:** Logs the generated steps and the provider used.
- **Example Usage:** `await troubleshooting_skill(fault="ERR_OVERTEMP", context=rag_results)`
- **Related Agents:** Maintenance Agent, Supervisor Agent.

### 2.3 Root Cause Analysis Skill
- **Skill Name:** `root_cause_analysis_skill`
- **Purpose:** Correlates disparate events to find the fundamental origin of a failure using the "5 Whys" methodology.
- **Input:** Aggregated incident logs, PLC faults, sensor anomalies.
- **Output:** Structured RCA report with probability scores for different hypotheses.
- **Internal Workflow:** Parses multi-modal inputs -> Constructs chronological timeline -> Applies 5 Whys framework via LLM -> Outputs JSON report.
- **Dependencies:** None.
- **Security Validation:** Redacts employee PII from incident logs before processing.
- **AI Provider Usage:** Gemini API preferred for advanced reasoning capabilities.
- **Error Handling:** If data is insufficient, returns a "Need More Data" flag rather than hallucinating.
- **Logging Rules:** Logs the reasoning trace and final hypotheses.
- **Example Usage:** `await root_cause_analysis_skill(incident_data=aggregated_logs)`
- **Related Agents:** Root Cause Analysis Agent.

### 2.4 Predictive Analysis Skill
- **Skill Name:** `predictive_analysis_skill`
- **Purpose:** Forecasts equipment degradation and calculates Remaining Useful Life (RUL).
- **Input:** Time-series arrays (e.g., vibration, temperature).
- **Output:** Forecasted time-series data, RUL in hours, anomaly flags.
- **Internal Workflow:** Normalizes time-series data -> Runs forecasting model -> Checks forecasted values against failure thresholds.
- **Dependencies:** InfluxDB, statistical/ML models.
- **Security Validation:** Validates that time-series arrays do not contain executable payloads or buffer overflow vectors.
- **AI Provider Usage:** Local AI/ML models running on NVIDIA GPUs optimized for time-series.
- **Error Handling:** Returns default moving-average baseline if ML model fails to converge.
- **Logging Rules:** Logs model drift metrics and anomaly generation timestamps.
- **Example Usage:** `await predictive_analysis_skill(telemetry=vibration_data, threshold=5.0)`
- **Related Agents:** Predictive Maintenance Agent.

### 2.5 Sensor Analysis Skill
- **Skill Name:** `sensor_analysis_skill`
- **Purpose:** Real-time stream processing of raw sensor values to detect immediate physical anomalies.
- **Input:** Real-time sensor stream (JSON format).
- **Output:** Categorized status (Normal, Warning, Critical).
- **Internal Workflow:** Applies FFT (Fast Fourier Transform) or threshold gating to live data streams.
- **Dependencies:** InfluxDB stream connectors.
- **Security Validation:** Ensures data types strictly match expected float/int schemas.
- **AI Provider Usage:** Purely deterministic/algorithmic; no LLM needed for raw gating, ensuring ultra-low latency.
- **Error Handling:** Flags sensor as "Offline/Faulty" if null or NaN values exceed a timeframe.
- **Logging Rules:** Logs only state changes (e.g., Normal to Warning) to save database space.
- **Example Usage:** `await sensor_analysis_skill(sensor_id="temp_probe_1", value=104.5)`
- **Related Agents:** Predictive Maintenance Agent, PLC Agent.

### 2.6 PLC Analysis Skill
- **Skill Name:** `plc_analysis_skill`
- **Purpose:** Parses and audits Programmable Logic Controller code for logic locks or faulty states.
- **Input:** PLC code snippet (Structured Text, Ladder logic XML), current tag states.
- **Output:** Logic flow description, identified faulty rungs, suggested patches.
- **Internal Workflow:** Converts ladder/tags to readable format -> LLM identifies state machine locks -> Generates patch.
- **Dependencies:** None.
- **Security Validation:** Validates output does not contain destructive memory write commands or bypass safety relays.
- **AI Provider Usage:** Strictly Local AI (Qwen Coder) to prevent proprietary PLC logic from leaving the facility.
- **Error Handling:** Rejects obfuscated code and requests human intervention.
- **Logging Rules:** Logs the specific PLC tags and rungs accessed.
- **Example Usage:** `await plc_analysis_skill(code=st_snippet, states=current_tags)`
- **Related Agents:** PLC Agent.

### 2.7 OCR Skill
- **Skill Name:** `ocr_skill`
- **Purpose:** Extracts text from images of physical gauges, serial number plates, or legacy paper manuals.
- **Input:** Image payload (Base64 or URL).
- **Output:** Extracted raw text, confidence score.
- **Internal Workflow:** Pre-processes image (contrast, grayscale) -> Runs OCR model -> Post-processes text for clarity.
- **Dependencies:** Local OCR libraries/models.
- **Security Validation:** Scans extracted text for accidentally captured sensitive information (e.g., passwords on sticky notes).
- **AI Provider Usage:** Local AI/Vision models to ensure privacy.
- **Error Handling:** Returns low-confidence flag if image is too blurry.
- **Logging Rules:** Logs extraction timestamp and confidence score.
- **Example Usage:** `await ocr_skill(image_b64=base64_string)`
- **Related Agents:** Vision Agent, Documentation Agent.

### 2.8 Vision Analysis Skill
- **Skill Name:** `vision_analysis_skill`
- **Purpose:** Analyzes thermal and RGB images to detect physical defects or safety hazards.
- **Input:** Image frames (Thermal or RGB).
- **Output:** Bounding boxes, defect classification, temperature hotspots.
- **Internal Workflow:** Normalizes image -> Passes through specialized Vision-Language Model (VLM) -> Outputs structured JSON annotations.
- **Dependencies:** NVIDIA GPU.
- **Security Validation:** Auto-blurs human faces in the frame before processing.
- **AI Provider Usage:** Local AI (Qwen-VL via Ollama) for low-latency, secure on-prem processing.
- **Error Handling:** Skips frame and logs warning if GPU runs out of VRAM.
- **Logging Rules:** Logs camera source, defect type, and bounding box coordinates (does not log the image itself).
- **Example Usage:** `await vision_analysis_skill(frame=thermal_image)`
- **Related Agents:** Vision Agent.

### 2.9 Ranking Skill
- **Skill Name:** `ranking_skill`
- **Purpose:** Evaluates multiple hypotheses or RAG documents and ranks them by probability or relevance.
- **Input:** List of items (hypotheses, documents), scoring criteria.
- **Output:** Sorted list with assigned confidence scores.
- **Internal Workflow:** Applies multi-criteria decision analysis using LLM reasoning to score each item.
- **Dependencies:** None.
- **Security Validation:** Prevents manipulation of scoring weights by unauthorized agents.
- **AI Provider Usage:** Gemini API for superior logical comparison capabilities.
- **Error Handling:** Returns original list with equal scores if reasoning fails.
- **Logging Rules:** Logs the items ranked and the final distribution of scores.
- **Example Usage:** `await ranking_skill(items=hypotheses, criteria="most likely physical cause")`
- **Related Agents:** RCA Agent, Ranking Analysis Agent.

### 2.10 Statistics Skill
- **Skill Name:** `statistics_skill`
- **Purpose:** Calculates baseline metrics, variances, and correlations across system logs and sensor data.
- **Input:** Datasets (JSON/CSV format).
- **Output:** Statistical summaries (mean, variance, correlation coefficients).
- **Internal Workflow:** Uses Python statistical libraries to compute metrics on the provided datasets.
- **Dependencies:** NumPy/Pandas.
- **Security Validation:** Guards against division by zero and memory overflow from massive datasets.
- **AI Provider Usage:** None (Deterministic execution).
- **Error Handling:** Drops invalid data points and calculates on remaining data, logging a data-quality warning.
- **Logging Rules:** Logs execution time and dataset size.
- **Example Usage:** `await statistics_skill(dataset=monthly_vibration_logs)`
- **Related Agents:** Ranking Analysis Agent, Predictive Maintenance Agent.

### 2.11 Security Validation Skill
- **Skill Name:** `security_validation_skill`
- **Purpose:** Core middleware that validates all outputs for unsafe code, policy violations, and credentials.
- **Input:** Any generated string or code payload.
- **Output:** Boolean (Safe/Unsafe), list of identified violations.
- **Internal Workflow:** Scans for regex patterns (IPs, credentials) -> Uses LLM to identify logical safety violations (e.g., overriding interlocks).
- **Dependencies:** Local Policy database.
- **Security Validation:** *This is the security validation layer.* Fails closed (blocks) if uncertainty exists. Detects hardcoded credentials (e.g., `password=1234`).
- **AI Provider Usage:** Strictly Local AI (Qwen) to ensure the security check itself cannot be compromised or go offline.
- **Error Handling:** If skill crashes, it defaults to blocking the payload (Fail-Safe).
- **Logging Rules:** Logs every blocked payload with strict violation categorization to PostgreSQL.
- **Example Usage:** `await security_validation_skill(payload=generated_plc_script)`
- **Related Agents:** Security Review Agent (and injected into all agent outputs).

```python
# DEVELOPMENT COMMENT: Example of Security Validation Async Wrapper
async def validate_and_execute(payload: str):
    is_safe, violations = await security_validation_skill(payload)
    if not is_safe:
        raise SecurityException(f"Payload blocked: {violations}")
    return payload
```

### 2.12 Code Review Skill
- **Skill Name:** `code_review_skill`
- **Purpose:** Reviews proposed system updates or PLC scripts for efficiency and syntax correctness.
- **Input:** Code snippet, target language/environment.
- **Output:** Approved code, or list of required changes and optimizations.
- **Internal Workflow:** Parses syntax -> Checks against best practices -> Suggests refactoring.
- **Dependencies:** None.
- **Security Validation:** Identifies infinite loops or highly inefficient O(n^2) routines (Denial of Service vectors).
- **AI Provider Usage:** Gemini API or Qwen Coder, depending on data sensitivity.
- **Error Handling:** Returns default syntax error message if code is entirely unreadable.
- **Logging Rules:** Logs before-and-after code metrics.
- **Example Usage:** `await code_review_skill(code=python_script, language="python")`
- **Related Agents:** PLC Agent, Security Review Agent.

### 2.13 Documentation Skill
- **Skill Name:** `documentation_skill`
- **Purpose:** Formats raw logs and RCA outcomes into standardized, readable enterprise reports.
- **Input:** Raw JSON logs, RCA findings, resolution notes.
- **Output:** Formatted Markdown or PDF document.
- **Internal Workflow:** Maps data to enterprise templates -> Generates human-readable summaries -> Applies formatting.
- **Dependencies:** None.
- **Security Validation:** Strips any system credentials or temporary access tokens before finalizing the document.
- **AI Provider Usage:** Local AI to ensure fast, consistent formatting without sending reports to the cloud.
- **Error Handling:** Returns raw text if markdown formatting engine fails.
- **Logging Rules:** Logs document title and timestamp of generation.
- **Example Usage:** `await documentation_skill(data=shift_data, format="markdown")`
- **Related Agents:** Documentation Agent.

### 2.14 Deployment Skill
- **Skill Name:** `deployment_skill`
- **Purpose:** Safely pushes approved parameters or tickets to external systems (CMMS, SCADA).
- **Input:** Approved payload, target system API endpoint.
- **Output:** Execution status, transaction ID.
- **Internal Workflow:** Authenticates via mTLS -> Sends payload -> Awaits confirmation -> Returns status.
- **Dependencies:** Secure credential vault.
- **Security Validation:** **Must** receive cryptographically signed approval from Security Validation Skill before executing.
- **AI Provider Usage:** None (Deterministic execution).
- **Error Handling:** Implements exponential backoff and retry. Alerts Supervisor if permanent failure occurs.
- **Logging Rules:** Logs exact payload sent, target endpoint, and received HTTP status code.
- **Example Usage:** `await deployment_skill(payload=work_order_json, system="maximo_cmms")`
- **Related Agents:** Deployment Agent.

### 2.15 API Validation Skill
- **Skill Name:** `api_validation_skill`
- **Purpose:** Validates the schema and security of incoming and outgoing API requests within the multi-agent system.
- **Input:** API request object (Headers, Body, Auth Token).
- **Output:** Boolean (Valid/Invalid), sanitized payload.
- **Internal Workflow:** Validates JWT/Auth -> Checks body against OpenAPI schema -> Sanitizes SQL/NoSQL injection attempts.
- **Dependencies:** FastAPI routing layer.
- **Security Validation:** Strictly drops requests containing malformed JSON or invalid authorization scopes.
- **AI Provider Usage:** None (Deterministic Pydantic validation).
- **Error Handling:** Returns HTTP 422 or 401 directly to the caller.
- **Logging Rules:** Logs invalid API attempts with IP address and timestamp for intrusion detection.
- **Example Usage:** `await api_validation_skill(request=incoming_fastapi_request)`
- **Related Agents:** Supervisor Agent, Security Review Agent.

---

## 3. Implementation Guidelines

- **Asynchronous Execution:** All skills must use `async/await` to ensure the FastAPI event loop is not blocked during intensive DB queries or LLM generations.
- **Shared Memory Injection:** Skills should read from and write to the PostgreSQL shared memory layer using transaction-safe ORM queries.
- **Modular Autonomy:** Skills are designed to be "pluggable." As the system evolves into broader autonomous workflows, new skills can be registered into the database without requiring a restart of the core orchestrator.
