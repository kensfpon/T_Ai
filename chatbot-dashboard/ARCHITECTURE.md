# RAG Chatbot System Architecture

## System Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                          FRONTEND (Browser)                          │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │  index.html + app-rag-enhanced.js + rag-service.js         │   │
│  │  ┌──────────────────┐         ┌────────────────────┐      │   │
│  │  │  Chat Interface  │         │ Document Manager   │      │   │
│  │  │  - Send message  │         │ - Upload files     │      │   │
│  │  │  - View chat     │         │ - List documents   │      │   │
│  │  │  - Settings      │         │ - Delete files     │      │   │
│  │  └──────────────────┘         └────────────────────┘      │   │
│  │           │                            │                   │   │
│  │           └────────┬───────────────────┘                   │   │
│  │                    ▼                                       │   │
│  │          RAG Service (rag-service.js)                      │   │
│  │     Calls HTTP API endpoints                              │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                        │                                             │
│                        ▼                                             │
│    HTTP Requests (JSON) to :8000                                    │
│                        │                                             │
└────────────────────────┼─────────────────────────────────────────────┘
                         │
        ┌────────────────┼────────────────┐
        ▼                ▼                ▼
╔═══════════════════════════════════════════════════════════════════╗
║                    FastAPI Backend (main.py)                      ║
║                       http://localhost:8000                       ║
║                                                                   ║
║  ┌───────────────────────────────────────────────────────────┐  ║
║  │ Routes & Controllers                                      │  ║
║  │  POST  /documents/upload      Upload document            │  ║
║  │  GET   /documents             List documents             │  ║
║  │  DELETE /documents/{id}       Delete document            │  ║
║  │  POST  /retrieve              Semantic search            │  ║
║  │  POST  /retrieve-hybrid       Hybrid search              │  ║
║  │  POST  /chat                  Chat with RAG context      │  ║
║  │  GET   /health                Health check               │  ║
║  └───────────────────────────────────────────────────────────┘  ║
║                                                                   ║
║  ┌─────────────────────────────────────────────────────────┐    ║
║  │ Services (Async)                                        │    ║
║  │  - DocumentProcessor        Extract text from files     │    ║
║  │    (PDF, Excel, Word, OCR images)                       │    ║
║  │                                                         │    ║
║  │  - RAGRetriever              ChromaDB semantic search   │    ║
║  │  - HybridRetriever           Semantic + keyword search  │    ║
║  └─────────────────────────────────────────────────────────┘    ║
║                                                                   ║
║       ┌─────────────┬──────────────┬──────────────┐              ║
║       ▼             ▼              ▼              ▼              ║
║  ┌────────────┐ ┌────────┐   ┌─────────────┐ ┌─────────┐       ║
║  │ PostgreSQL │ │ChromaDB│   │   Uploads   │ │  Config │       ║
║  │ Database   │ │Vector  │   │ (Temporary) │ │ (.env)  │       ║
║  │            │ │   DB   │   │             │ │         │       ║
║  └────────────┘ └────────┘   └─────────────┘ └─────────┘       ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
        │              │                  │              │
        ▼              ▼                  ▼              ▼
   ┌─────────┐  ┌──────────────┐  ┌───────────┐  ┌─────────┐
   │PostgreSQL   │ ChromaDB    │  │ File Sys  │  │ .env    │
   │ Documents   │ Embeddings  │  │ (uploads) │  │ Secrets │
   │ Chunks      │ Collections │  │           │  │         │
   │ Chat log    │             │  │           │  │         │
   └─────────────┘ └────────────┘  └───────────┘  └─────────┘
        │                │
        └────┬───────────┘
             ▼
      ┌─────────────────┐
      │  PostgreSQL     │
      │  Port: 5432     │
      │  Database       │
      │  rag_chatbot    │
      └─────────────────┘

      ┌──────────────────────┐
      │  ChromaDB            │
      │  Persistent Store    │
      │  ./data/chroma_db    │
      └──────────────────────┘
```

---

## Data Flow: Document Upload & RAG Query

### Phase 1: Document Upload

```
User selects file (e.g., motor_manual.pdf)
    │
    ▼
FormData: file + source_type="pdf"
    │
    ▼
POST /documents/upload
    │
    ▼ Validation (size, format)
    │
    ▼
Save file to: ./uploads/pdf_abc123_motor_manual.pdf
    │
    ▼
Create Document record in PostgreSQL
    │
    │ (Async background task starts)
    │
    ├─→ DocumentProcessor.extract_pdf()
    │   - Extract text from PDF
    │   - Get pages, fonts, layout
    │   - Return: full_text + metadata
    │
    ├─→ DocumentProcessor.chunk_text()
    │   - Break into 512-token chunks
    │   - 50-token overlap between chunks
    │   - Return: [chunk1, chunk2, chunk3...]
    │
    ├─→ Create DocumentChunk records
    │   - Store each chunk in PostgreSQL
    │   - Compute SHA256 hash (deduplication)
    │
    └─→ RAGRetriever.add_documents()
        - Add to ChromaDB collection
        - Generate embeddings
        - Store similarity vectors
        
Update document.processing_status = "completed"
```

### Phase 2: RAG Query (Semantic Search)

```
User query: "What is the maintenance schedule?"
    │
    ▼
POST /retrieve { query: "...", top_k: 5, score_threshold: 0.5 }
    │
    ▼
RAGRetriever.retrieve()
    │
    ├─→ ChromaDB.query(text) with embedding
    │   - Generate query embedding (ALL-MiniLM embedding model)
    │   - Compute cosine similarity with stored embeddings
    │   - Find top-5 most similar chunks
    │
    └─→ Post-process results
        - Filter by score_threshold
        - Return with: content, metadata, score, distance
        
Return top results:
  #1: "Maintenance every 48 hours" (Score: 0.92)
  #2: "Check oil weekly" (Score: 0.87)
  #3: "Annual inspection required" (Score: 0.79)
```

### Phase 3: Chat with RAG Context

```
User query: "When should I service the motor?"
    │
    ▼
POST /chat { query: "...", use_rag: true, collection_names: [...] }
    │
    ├─→ RAGRetriever.retrieve() for each collection
    │   - Search "maintenance_log" collection
    │   - Search "sop" collection
    │   - Search "pdf" collection
    │   - Merge results, sort by score
    │
    ├─→ Build context:
    │   context = """
    │   Based on retrieved documents:
    │   
    │   [Chunk #1] "Maintenance every 48 hours..."
    │   [Chunk #2] "Check oil levels weekly..."
    │   [Chunk #3] "Temperature normal if < 80°C..."
    │   """
    │
    ├─→ Send to AI (Gemini or Ollama):
    │   prompt = f"""
    │   {context}
    │   
    │   Question: {user_query}
    │   Answer:
    │   """
    │       
    │   response = AI.generate(prompt)
    │
    ├─→ Store conversation in PostgreSQL
    │   - user_query
    │   - ai_response
    │   - retrieved_chunk_ids
    │   - retrieval_scores
    │   - session_id
    │
    └─→ Return ChatWithRAGResponse
        - ai_response: "Motor should be serviced every 48 hours..."
        - retrieved_chunks: [...]
        - retrieval_time_ms: 145
        - response_time_ms: 2340
```

---

## Database Schema

### documents table
```
id (PK)                varchar  - "pdf_abc123"
filename               varchar  - "motor_manual.pdf"
source_type            varchar  - "pdf", "excel", "word", etc
file_path              varchar  - "/uploads/..."
file_size              integer  - bytes
page_count             integer  - for PDFs
row_count              integer  - for Excel/CSV
collection_id          varchar  - ChromaDB collection name
chunk_count            integer  - number of chunks created
processing_status      varchar  - "pending|processing|completed|failed"
processing_error       text     - error message (if any)
metadata_json          json     - flexible metadata
created_at             timestamp
updated_at             timestamp
```

### document_chunks table
```
id (PK)                varchar  - "pdf_abc123_chunk_0"
document_id (FK)       varchar  - links to documents
chunk_index            integer  - 0, 1, 2, ...
content                text     - actual chunk text
content_hash           varchar  - SHA256 hash (dedup)
embedding_id           varchar  - ChromaDB embedding ID
source_page            integer  - page number
confidence_score       float    - OCR confidence (0-1)
created_at             timestamp
```

### conversation_contexts table
```
id (PK)                varchar  - "conv_xyz123"
session_id             varchar  - "session_..."
user_query             text     - user's question
ai_response            text     - AI's answer
retrieved_chunk_ids    json     - ["chunk_1", "chunk_5"]
retrieval_scores       json     - {chunk_1: 0.92, chunk_5: 0.87}
retrieval_method       varchar  - "semantic", "hybrid", "none"
status                 varchar  - "completed", "failed"
retrieval_time_ms      integer  - milliseconds
response_time_ms       integer  - milliseconds
created_at             timestamp
```

---

## Technology Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Frontend** | HTML5 + JavaScript (Vanilla) | Chat UI, document upload |
| **Frontend SDK** | Chrome-like fetch API | REST calls to backend |
| **Backend** | FastAPI (Python 3.11+) | REST API, async endpoints |
| **Database** | PostgreSQL 15 + asyncpg | Document metadata, chat history |
| **Vector Store** | ChromaDB 0.4+ | Semantic search, embeddings |
| **Embeddings** | HuggingFace/OpenAI/ChromaDB | Text → vectors (512-dim) |
| **Text Processing** | PyPDF2, python-docx, openpyxl, Pillow, pytesseract | Extract text from files |
| **AI Provider** | Gemini 1.5 Flash or Ollama (local) | Generate responses |
| **Async** | asyncio, SQLAlchemy AsyncIO | Non-blocking operations |
| **Containerization** | Docker + Docker Compose | Deployment (optional) |

---

## Configuration Flow

```
.env (environment variables)
    │
    ├─→ config.py
    │   └─→ Pydantic Settings object
    │       - DATABASE_URL
    │       - API_HOST, API_PORT
    │       - GEMINI_API_KEY
    │       - CHROMA_PERSIST_DIRECTORY
    │       - FILE UPLOAD SETTINGS
    │
    ├─→ database.py
    │   └─→ SQLAlchemy engine + session factory
    │
    ├─→ services/rag_retrieval.py
    │   └─→ ChromaDB client
    │
    └─→ main.py (FastAPI app)
        └─→ Configure all endpoints with settings
```

---

## Security Architecture

```
┌─────────────────────────────────────────┐
│  Request → FastAPI Endpoint             │
├─────────────────────────────────────────┤
│  1. Pydantic Validation (Input sanitize)│
│     - Type checking                     │
│     - Length limits                     │
│     - Regex patterns                    │
│                                         │
│  2. Authorization (Optional)            │
│     - API Key (future)                  │
│     - JWT/OAuth2 (future)               │
│                                         │
│  3. Rate Limiting (Future)              │
│     - Max uploads/min                   │
│     - Max queries/min                   │
│                                         │
│  4. File Validation                     │
│     - Check extension                   │
│     - Verify file size                  │
│     - Scan content (optional)           │
│                                         │
│  5. Database Access                     │
│     - Async session (no SQL injection)  │
│     - Parameterized queries (SQLAlchemy)│
│                                         │
│  6. Audit Logging                       │
│     - Store all operations              │
│     - Track who accessed what           │
├─────────────────────────────────────────┤
│  Response → Client                      │
│     - No sensitive data exposed         │
└─────────────────────────────────────────┘
```

---

## Deployment Options

### Option 1: Local Development
```
Python + PostgreSQL running locally
Start: python backend/run.py
Access: http://localhost:8000
```

### Option 2: Docker Compose (Local)
```
docker-compose up
Starts: FastAPI + PostgreSQL + optional Ollama
Access: http://localhost:8000
```

### Option 3: Cloud Deployment (Azure)
```
- Azure Container Registry (ACR): Store Docker image
- Azure Container Instances (ACI): Run backend
- Azure Database for PostgreSQL: Managed DB
- Azure Blob Storage: .env secrets
```

### Option 4: Kubernetes (Enterprise)
```
- AKS cluster
- PostgreSQL Cloud SQL
- Persistent volumes for ChromaDB
- Ingress for load balancing
```

---

## Performance Considerations

### Embedding Model
- **ALL-MiniLM-L6-v2**: ~22M params, 384-dim vectors, 60fps on CPU
- **text-davinci-003**: Cloud-based, expensive but highest quality
- **Custom local model**: Fine-tuned on domain (future)

### Chunk Size Trade-offs
- **Small (256 tokens)**: More precise, more embeddings
- **Medium (512 tokens)**: Balanced (RECOMMENDED)
- **Large (1024 tokens)**: Fewer calls, less precise

### Query Optimization
- Top-k = 5 (balance between context size and relevance)
- Score threshold = 0.5 (filter low-relevance results)
- Hybrid search: Combine semantic + keyword filtering

---

## Monitoring & Metrics

```python
# Track in conversation_contexts table:
- retrieval_time_ms       # ChromaDB query latency
- response_time_ms        # Total response latency
- total_tokens_used       # Token consumption

# Session analytics:
- Total queries per user
- Most-searched documents
- Average retrieval score
- Response accuracy (future: user feedback)
```

---

**Architecture v1.0 | Last updated: March 2024**
