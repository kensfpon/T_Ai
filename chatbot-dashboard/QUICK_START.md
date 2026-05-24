# 🚀 Quick Setup Checklist - RAG Chatbot

## ✅ Pre-requisites

- [ ] Python 3.11+
- [ ] PostgreSQL installed
- [ ] Node.js (optional, for modern JS tooling)
- [ ] Git (for version control)

---

## 📦 Installation Steps

### Step 1: PostgreSQL Database (5 min)

```bash
# Create database
createdb rag_chatbot

# Verify connection
psql -d rag_chatbot -c "SELECT version();"
```

### Step 2: Backend Setup (10 min)

```bash
cd backend

# Copy environment template
cp .env.example .env

# Install Python dependencies
pip install -r requirements.txt

# Start FastAPI server
python run.py
```

**Expected output:**
```
INFO:     Uvicorn running on http://0.0.0.0:8000
INFO:     Database schema initialized
```

✅ **Backend ready at**: `http://localhost:8000`

### Step 3: Frontend Integration (2 min)

**Edit `index.html`:**

Find:
```html
<script src="app.js"></script>
```

Replace with:
```html
<script src="rag-service.js"></script>
<script src="app-rag-enhanced.js"></script>
```

### Step 4: Open in Browser (1 min)

```bash
# Open file browser
file:///path/to/chatbot-dashboard/index.html
```

✅ **Frontend ready!**

---

## 🧪 Test RAG System

### 1. Upload a Document

1. Click **"📚 Documents"** button (bottom-right in sidebar)
2. Click **"+ Upload"**
3. Select a PDF or Word file
4. Wait for "✅ Uploaded" message

### 2. Ask a Question

1. Type: `"What is in the document I just uploaded?"`
2. Ensure **"🔍 Enable RAG"** toggle is ON
3. Click **Send**

### 3. Check Retrieved Sources

Look for **"📚 Sources:"** section in AI response showing:
- Document type
- Relevance score
- Retrieved text preview

---

## 🔧 Configuration

### .env Settings

```ini
# Database (REQUIRED)
DATABASE_URL=postgresql://postgres:password@localhost:5432/rag_chatbot

# AI Provider (choose one)
AI_PROVIDER=gemini              # or: ollama
GEMINI_API_KEY=your_key_here
OLLAMA_URL=http://localhost:11434

# File Upload
MAX_FILE_SIZE_MB=100
UPLOAD_DIRECTORY=./uploads

# Vector Store
CHROMA_PERSIST_DIRECTORY=./data/chroma_db
```

### Optional: Use Ollama (Local AI)

```bash
# Install Ollama: https://ollama.ai
ollama pull llama2:7b

# Update .env
AI_PROVIDER=ollama

# In frontend: Model dropdown → Select Ollama option
```

---

## 📊 Monitor System

### Check RAG Health

```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "healthy",
  "database": "connected",
  "vector_db": "connected",
  "ai_provider": "gemini"
}
```

### View Uploaded Documents

```bash
curl http://localhost:8000/documents
```

### Check Database

```bash
psql -d rag_chatbot -c "SELECT * FROM documents;"
```

---

## ⚠️ Common Issues

| Issue | Fix |
|-------|-----|
| "Connection refused" | Start PostgreSQL: `sudo service postgresql start` |
| "ModuleNotFoundError" | Install deps: `pip install -r requirements.txt` |
| RAG disabled in UI | Ensure backend is running on `:8000` |
| Slow uploads | Use smaller files or increase `MAX_FILE_SIZE_MB` |
| "Gemini API error" | Check API key in `.env` and settings |

---

## 📁 File Collections Overview

### Data Sources Supported

```
PDF Manual              → Extracts text + pages
Excel Alarm List       → Reads all sheets + table data
Word SOP              → Extracts paragraphs + tables
Maintenance Log       → Plain text with timestamps
PLC Comment           → Source code documentation
SCADA Alarm History   → Structured alert data
Images                → OCR (text extraction from pictures)
```

---

## 🎯 Next Steps

1. **Upload production documents** (manuals, SOPs, logs)
2. **Test Q&A** on real scenarios
3. **Tune retrieval** (adjust `top_k`, `score_threshold`)
4. **Deploy backend** (Docker or cloud)
5. **Add authentication** (Entra ID, JWT)

---

## 📖 Full Documentation

See: `RAG_DOCUMENTATION.md`

---

**System Ready! Start chatting with your documents. 🚀**
