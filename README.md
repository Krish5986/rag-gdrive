# RAG System — Google Drive Q&A

A production-ready RAG (Retrieval Augmented Generation) system
that connects to Google Drive, processes documents, and answers
questions grounded in your actual files.

---

## Architecture

```
POST /sync-drive                         POST /ask
      │                                        │
      ▼                                        ▼
Google Drive → parse → chunk → embed    embed query
                                    │         │
                                    ▼         ▼
                              FAISS index ← search
                              SQLite DB  ← fetch text
                                              │
                                              ▼
                                        Groq LLM
                                              │
                                              ▼
                                   answer + sources
```

---

## Tech Stack

| Layer | Tool | Why |
|---|---|---|
| API | FastAPI | Async, auto-docs, type validation |
| Drive | Google Drive API v3 | OAuth2, supports PDF/Docs/TXT |
| Parsing | PyMuPDF + python-docx | Most robust, handles edge cases |
| Chunking | Custom word-based | 512w / 50 overlap — Goldilocks zone |
| Embedding | all-MiniLM-L6-v2 | Free, fast, 384-dim, CPU-friendly |
| Vector Store | FAISS IndexFlatIP | Zero ops, exact cosine search |
| Metadata | SQLite | No server, persistent, simple |
| LLM | Groq LLaMA3-8b | Free tier, fast inference |
| Container | Docker | Reproducible everywhere |

---

## Setup

### 1. Clone and install
```bash
git clone <your-repo-url>
cd rag-gdrive
pip install -r requirements.txt
```

### 2. Google Cloud setup
- Create project at console.cloud.google.com
- Enable Google Drive API
- Create OAuth 2.0 Desktop credentials
- Download as `credentials.json` → place in project root
- Add your email as a test user in OAuth consent screen

### 3. Environment variables
```bash
# Create .env file
GROQ_API_KEY=your_groq_key_here
```
Get free key at console.groq.com

### 4. Run
```bash
uvicorn api.main:app --reload
```
First run opens browser for Google login — approve access.
`token.json` is saved automatically for future runs.

---

## API Usage

### Sync Google Drive
```bash
curl -X POST http://localhost:8000/sync-drive
```
**Response:**
```json
{
  "synced": [
    {"file": "refund_policy.pdf", "status": "synced", "chunks": 4},
    {"file": "employee_handbook.pdf", "status": "synced", "chunks": 12},
    {"file": "old_policy.pdf", "status": "skipped (already synced)"}
  ]
}
```

### Ask a question
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"query": "What is our refund policy?"}'
```
**Response:**
```json
{
  "answer": "According to the documents, refunds are processed within 7 business days of the return being received. Customers must initiate the return within 30 days of purchase.",
  "sources": ["refund_policy.pdf"]
}
```

---

## Design Decisions

**Chunking strategy — 512 words, 50 overlap**
512 words fits one complete idea without overwhelming the embedding
model. 50-word overlap ensures no sentence is lost at chunk boundaries.
Word-based (not token-based) for simplicity — 1 word ≈ 1.3 tokens,
accurate enough without a tokenizer dependency.

**FAISS over OpenSearch**
OpenSearch requires a running server, Docker, memory configuration,
and health monitoring. FAISS is a single file on disk. For a
single-user RAG prototype, FAISS delivers identical search quality
with zero operational overhead.

**Cosine similarity via normalized dot product**
Cosine measures the angle between vectors — ignoring magnitude,
caring only about direction (meaning). Normalizing embeddings lets
us use FAISS IndexFlatIP (fast dot product) and get cosine
similarity for free.

**Incremental sync**
Files already in SQLite by `doc_id` are skipped on re-sync.
Prevents duplicate embeddings without file hashing overhead.

**LLM grounding**
Prompt explicitly restricts the model to context-only answers
with temperature=0.2. Reduces hallucination without eliminating
the model's ability to form natural sentences.

---

## Docker

```bash
# Build
docker build -t rag-gdrive .

# Run
docker run -p 8000:8000 \
  -v $(pwd)/credentials.json:/app/credentials.json \
  -v $(pwd)/.env:/app/.env \
  -v $(pwd)/data:/app/data \
  rag-gdrive
```

---

## Project Structure

```
rag-gdrive/
├── api/
│   ├── main.py       # FastAPI app entry point
│   └── routes.py     # /sync-drive and /ask endpoints
├── connectors/
│   └── gdrive.py     # OAuth2 + Drive file download
├── processing/
│   ├── parser.py     # PDF/Docx/TXT text extraction
│   └── chunker.py    # Word-based overlap chunking
├── embedding/
│   └── embedder.py   # SentenceTransformer vectors
├── search/
│   └── vector_store.py  # FAISS index management
├── storage/
│   └── db.py         # SQLite metadata store
├── data/             # Auto-created — gitignored
├── Dockerfile
├── requirements.txt
└── .env              # gitignored
```