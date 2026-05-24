# RAG Chatbot System - Complete Documentation

## 🎯 Overview

This is a **Retrieval-Augmented Generation (RAG)** system that combines AI chat with semantic document search. The AI first retrieves relevant documents before answering questions, ensuring responses are grounded in your data.

### Key Features

✅ **Multi-format Document Support**: PDF, Excel, Word, Images (OCR), TXT, SOP, Maintenance Logs, PLC Comments, SCADA Alarms
✅ **Semantic Search**: Uses ChromaDB for intelligent document retrieval
✅ **RAG-Powered Chat**: AI answers questions with document context
✅ **Modular Architecture**: Separate frontend, backend, and async services
✅ **Security**: No hardcoded credentials, environment-based configuration
✅ **Async Design**: Non-blocking I/O across all components

---

## 📁 Directory Structure

```
chatbot-dashboard/
├── frontend/
│   ├── index.html              # Chat UI
│   ├── app.js                  # Original chat app (keep for reference)
│   ├── app-rag-enhanced.js     # RAG-enabled chat app (USE THIS)
│   ├── rag-service.js          # RAG API client
│   └── style.css               # Styling
│
├── backend/                    # FastAPI RAG Server
│   ├── main.py                 # FastAPI application
│   ├── config.py               # Configuration & environment settings
│   ├── models.py               # SQLAlchemy database models
│   ├── database.py             # Async PostgreSQL connection
│   ├── schemas.py              # Pydantic request/response schemas
│   │
│   ├── services/
│   │   ├── document_processor.py   # Extract text from various formats
│   │   └── rag_retrieval.py        # ChromaDB semantic search
│   │
│   ├── tests/
│   │   └── test_rag.py         # Pytest async tests
│   │
│   ├── requirements.txt         # Python dependencies
│   ├── .env.example            # Environment template
│   ├── .env                    # Actual config (git-ignored)
│   ├── run.py                  # Cross-platform startup script
│   ├── run.sh                  # Linux/Mac startup script
│   │
│   ├── uploads/                # Uploaded documents (git-ignored)
│   └── data/
│       └── chroma_db/          # Vector database (git-ignored)
```

---

## 🚀 Quick Start

### 1. Backend Setup (Python 3.11+)

```bash
cd backend

# Create .env file
cp .env.example .env
```

**Edit `.env` with your settings:**
```ini
DATABASE_URL=postgresql://user:password@localhost:5432/rag_chatbot
AI_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
OLLAMA_URL=http://localhost:11434
```

**Install dependencies:**
```bash
pip install -r requirements.txt
```

**Start backend:**
```bash
# Windows / macOS / Linux (Python)
python run.py

# Or Linux/Mac (Bash)
chmod +x run.sh
./run.sh
```

Backend will start at: `http://localhost:8000`

### 2. Frontend Integration

**In `index.html`, replace:**
```html
<script src="app.js"></script>
```

**With:**
```html
<script src="rag-service.js"></script>
<script src="app-rag-enhanced.js"></script>
```

**Open in browser:**
```
file:///path/to/chatbot-dashboard/index.html
```

---

## 💾 Database Setup

### PostgreSQL (Required)

The system uses PostgreSQL for storing document metadata and chat history.

**Install PostgreSQL:**
- **Windows**: https://www.postgresql.org/download/windows/
- **macOS**: `brew install postgresql`
- **Linux**: `sudo apt-get install postgresql postgresql-contrib`

**Create database:**
```bash
createdb rag_chatbot
# Or via psql:
psql -U postgres
postgres=# CREATE DATABASE rag_chatbot;
```

**Update `.env`:**
```ini
DATABASE_URL=postgresql://postgres:password@localhost:5432/rag_chatbot
```

---

## 📤 Document Upload & Processing

### Supported Formats

| Format | Type | Use Case |
|--------|------|----------|
| `PDF` | `pdf` | Manuals, SOPs, technical docs |
| `Excel` | `excel` | Alarm lists, sensor data, maintenance logs |
| `Word` | `word` | SOPs, guidelines, documentation |
| `Plain Text` | `txt` | Logs, comments, PLC program comments |
| `Images` | `image` | Screenshots, diagrams (OCR enabled) |

### Upload Flow

```
User selects file
    ↓
Frontend validation (format, size)
    ↓
Upload to /documents/upload
    ↓
Store in PostgreSQL: documents table
    ↓
[Background Task] Extract text + Chunk
    ↓
Store chunks in database_chunks table
    ↓
Add embeddings to ChromaDB
    ↓
Update processing_status = "completed"
```

---

## 🔍 RAG Retrieval Flow

### How Semantic Search Works

```
User Query: "What is the maintenance schedule?"
    ↓
[RAG Service] Call ChromaDB query()
    ↓
[ChromaDB] Generate query embedding
[ChromaDB] Compare with stored document embeddings
[ChromaDB] Return top-5 most similar chunks
    ↓
[Filter] Score > 0.5 threshold
    ↓
Return ranked results:
  #1: "Maintenance every 48 hours" (Score: 0.92)
  #2: "Check oil levels weekly" (Score: 0.87)
  ...
```

### Retrieval Methods

**1. Semantic Search (Default)**
```python
chunks = await rag_retriever.retrieve(
    query="maintenance schedule",
    collection_name="maintenance_log",
    top_k=5,
    score_threshold=0.5
)
```

**2. Hybrid Search (Semantic + Keywords)**
```python
chunks = await hybrid_retriever.retrieve_hybrid(
    query="maintenance schedule",
    keywords=["maintenance", "hours"],
    top_k=5
)
```

**3. Chat with RAG Context**
```python
response = await ragService.chatWithRAG(
    query="When should I service the pump?",
    useRAG=true,
    collections=["maintenance_log", "sop"],
    topK=5
)
# Response includes retrieved documents + AI answer
```

---

## 🤖 Chat with RAG

### Message Flow

```
User: "What's the PLC alarm code 404?"
    ↓
Frontend calls: chatWithRAG()
    ↓
Backend retrieves from collections:
  - PLC comments
  - SCADA alarm history
  - Other related docs
    ↓
Builds context: "Based on retrieved docs: [chunks]"
    ↓
Sends to AI (Gemini/Ollama) with context
    ↓
AI generates response grounded in documents
    ↓
Frontend displays:
  - AI response
  - Source documents
  - Retrieval score (confidence %)
  - Retrieval time
```

### Sample Response

```
Based on retrieved documents (3 chunks), here's my answer:

PLC Alarm 404 means "Motor Overload". It triggers when:
- Current exceeds 15A for >30 seconds
- Temperature > 80°C
- Check the motor connections and reduce load.

---
📚 Sources:
1. **PLC_COMMENT** (Relevance: 94%)
   [Alarm 404: Motor Overload - thermal protection...

2. **SCADA_ALARM** (Relevance: 87%)
   [2024-03-15: Alarm 404 triggered on Pump #2...

3. **MAINTENANCE_LOG** (Relevance: 79%)
   [Motor winding resistance check: 45Ω...

⏱️ Retrieval: 145ms
```

---

## 🔐 Security Guidelines

### ✅ DO

- ✅ Store API keys in `.env` (git-ignored)
- ✅ Use signed URLs for sensitive operations (future)
- ✅ Validate all file uploads (size, type, content)
- ✅ Log sensitive operations to audit table
- ✅ Use HTTPS in production
- ✅ Implement CORS restrictions

### ❌ DON'T

- ❌ Commit `.env` or hardcode credentials
- ❌ Store plaintext passwords in database
- ❌ Allow arbitrary file uploads without validation
- ❌ Log sensitive data (API keys, PII)
- ❌ Run backend as root user in Docker
- ❌ Trust client-side security validation only

---

## 📦 API Endpoints

### Health & Status

```http
GET /health
Response: { status: "healthy", database: "connected", vector_db: "connected" }
```

### Document Management

```http
POST /documents/upload
Body: multipart/form-data { file, source_type }
Response: { document_id, filename, processing_status }

GET /documents
Response: { documents: [...], total_count }

DELETE /documents/{document_id}
Response: { message: "deleted" }
```

### RAG Retrieval

```http
POST /retrieve
Body: { query, collection_name, top_k, score_threshold }
Response: { query, chunks: [...], retrieval_time_ms }

POST /retrieve-hybrid
Body: { query, keywords, collection_name, top_k }
Response: { query, chunks: [...], retrieval_time_ms }
```

### Chat with RAG

```http
POST /chat
Body: { query, session_id, collection_names, top_k, use_rag }
Response: {
  session_id,
  user_query,
  ai_response,
  retrieved_chunks: [...],
  retrieval_time_ms,
  response_time_ms,
  total_tokens_used
}
```

---

## 🛠️ Development & Testing

### Run Tests

```bash
cd backend
pytest tests/test_rag.py -v
```

### Debug Mode

```bash
# Enable debug logging in config.py
DEBUG=True python run.py
```

### View ChromaDB Data

```python
from services.rag_retrieval import RAGRetriever

retriever = RAGRetriever()
stats = await retriever.get_collection_stats("default")
print(stats)
# Output: { name: "default", document_count: 150, status: "active" }
```

---

## 🐳 Docker Deployment

**Dockerfile (backend)** - [Coming soon]
**Docker Compose** - [Coming soon]

```bash
docker-compose up
```

---

## 📊 Performance Tips

### Chunk Size Tuning
- **Small chunks (256 tokens)**: Better relevance, more embedding calls
- **Large chunks (1024 tokens)**: Fewer calls, less precise
- **Recommended**: 512 tokens with 50-token overlap

### RAG Configuration

```python
# In config.py
chroma_persist_directory = "./data/chroma_db"  # Local SSD for speed
max_file_size_mb = 100  # Prevent huge uploads
top_k = 5  # Balance between context and token usage
```

### Optimize Queries

```python
# Good: Specific queries
"What is the maintenance schedule for Pump A?"

# Bad: Vague queries
"pump"

# Use keywords to narrow down
await hybrid_retriever.retrieve_hybrid(
    query="temperature sensor calibration",
    keywords=["calibration", "procedure"]
)
```

---

## 🔄 AI Provider Switching

### Gemini (Cloud)
```python
# .env
AI_PROVIDER=gemini
GEMINI_API_KEY=your_key

# Usage: Automatic via API calls
```

### Ollama (Local)
```python
# .env
AI_PROVIDER=ollama
OLLAMA_URL=http://localhost:11434

# Start Ollama first:
ollama run llama2:13b
```

### Switching Between Providers

**Frontend** (`rag-service.js` + `app-rag-enhanced.js`):
- Model dropdown automatically adapts

**Backend** (`main.py`):
```python
if settings.ai_provider == "gemini":
    response = await gemini_client.generate(...)
elif settings.ai_provider == "ollama":
    response = await ollama_client.generate(...)
```

---

## 📝 Data Models

### Database Schema

**documents** table
```sql
id (pk)                    -- "pdf_a1b2c3d4"
filename                   -- "motor_manual.pdf"
source_type                -- "pdf" | "excel" | "word" | etc
file_path                  -- "/uploads/..."
processing_status          -- "pending" | "processing" | "completed" | "failed"
chunk_count                -- 45
created_at                 -- timestamp
```

**document_chunks** table
```sql
id (pk)                    -- "pdf_a1b2c3d4_chunk_0"
document_id (fk)           -- "pdf_a1b2c3d4"
content                    -- text: "Motor specifications..."
embedding_id               -- ChromaDB ID (for cross-referencing)
chunk_index                -- 0, 1, 2, ...
created_at                 -- timestamp
```

**conversation_contexts** table
```sql
id (pk)                    -- "conv_..."
session_id                 -- "session_..."
user_query                 -- "What is the motor temperature?"
ai_response                -- AI-generated answer
retrieved_chunk_ids        -- JSON: ["chunk_0", "chunk_5", ...]
retrieval_scores           -- JSON: {chunk_0: 0.92, chunk_5: 0.87}
retrieval_time_ms          -- 145
response_time_ms           -- 2340
created_at                 -- timestamp
```

---

## 🆘 Troubleshooting

### Backend Won't Start

```bash
# Error: "Connection refused"
# Fix: PostgreSQL not running
sudo service postgresql start  # Linux
brew services start postgresql # macOS

# Error: "ModuleNotFoundError"
# Fix: Dependencies not installed
pip install -r requirements.txt
```

### RAG Disabled in Frontend

```bash
# Error: "RAG Backend may not be available"
# Fix: Backend not running
python backend/run.py

# Check health:
curl http://localhost:8000/health
```

### Documents Not Appearing

```bash
# Check database:
psql rag_chatbot
SELECT * FROM documents;

# Check ChromaDB:
python
from services.rag_retrieval import RAGRetriever
retriever = RAGRetriever()
stats = await retriever.get_collection_stats("default")
```

### Slow Retrieval

```bash
# Optimize:
1. Reduce top_k (currently 5)
2. Increase score_threshold (currently 0.5)
3. Check database indices
4. Monitor CPU/RAM usage

SELECT * FROM documents WHERE processing_status = 'completed';
```

---

## 📚 References

- **ChromaDB Docs**: https://docs.trychroma.com/
- **FastAPI Docs**: https://fastapi.tiangolo.com/
- **SQLAlchemy Async**: https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html
- **Langchain**: https://python.langchain.com/

---

## 🎓 Learning Resources

### Understanding RAG

1. **What is RAG?**
   - Retrieves relevant documents first
   - Passes them as context to AI
   - AI generates grounded, factual responses

2. **Why RAG?**
   - Reduces AI hallucinations
   - Uses your proprietary data
   - More accurate than bare LLM

3. **How to implement?**
   - Extract text from documents
   - Break into chunks (for accuracy)
   - Create embeddings (semantic vectors)
   - Store in vector DB (ChromaDB)
   - Retrieve on query → Pass to AI

---

## 📞 Support & Contributing

- **Issues**: Create ticket in GitHub
- **Questions**: Check documentation first
- **Contributing**: Follow code guidelines in `claude.md`

---

**Happy RAG chatting! 🚀**

*Last updated: March 2024*
*Version: 1.0.0*
