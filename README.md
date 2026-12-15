# PAPERWISE — AI-Powered Research Intelligence LLM

> **"Don't Just Read Research. Understand It. Connect It. Discover What's Next."**

PAPERWISE is a full-stack, LLM-powered academic research intelligence platform that transforms unstructured research PDFs into structured, interconnected knowledge—supporting automated paper extraction, multi-paper comparison, collection-scoped research gap identification, editable 11-section literature reviews with DOCX/PDF export, interactive knowledge graphs, and streaming evidence-grounded RAG assistance.

---

## Architecture (6-Layer Modular Design)

1. **Layer 1 — Presentation**: React 18, TypeScript, Tailwind CSS v4 (strict academic light theme), Framer Motion, Lucide React, Recharts.
2. **Layer 2 — Application**: FastAPI REST APIs, JWT authentication, bcrypt password hashing, sliding-window rate limiting, user/workspace document isolation.
3. **Layer 3 — Document Processing**: PyMuPDF (`fitz`) + PDFPlumber table & heading extraction, Tesseract OCR fallback (`pytesseract`), token-aware overlapping chunker with page provenance.
4. **Layer 4 — AI Intelligence**: Provider-independent LLM engine (`Gemini`, `OpenAI`, `Groq`, `Ollama`), specialized system prompts with untrusted-content sandboxing, Pydantic v2 structured output validation & repair, hybrid semantic + lexical RAG reranking.
5. **Layer 5 — Data Storage**: Persistent ChromaDB vector database (`sentence-transformers/all-MiniLM-L6-v2` default), SQLite (WAL mode) / PostgreSQL-compatible SQLAlchemy 2.0 ORM, local PDF vault.
6. **Layer 6 — Research Outputs**: Structured 4-part paper profiles, interactive comparison matrices + numeric charts, explicit vs. AI-inferred gap discovery, editable 11-section literature reviews (DOCX/PDF export), and interactive knowledge graphs.

---

## Prerequisites

- **Python** `3.9+` (tested on `3.9.6`)
- **Node.js** `20+` and `npm`
- **Tesseract OCR** (optional, required only for scanned image-only PDFs):
  - macOS: `brew install tesseract`
  - Ubuntu/Debian: `sudo apt-get install tesseract-ocr`
- **An LLM Provider API Key** (or local Ollama):
  - Default: `LLM_PROVIDER=gemini` (`GEMINI_API_KEY`)
  - Alternatives: `openai` (`OPENAI_API_KEY`), `groq` (`GROQ_API_KEY`), `ollama` (`OLLAMA_BASE_URL=http://localhost:11434`)

---

## Quick Start

### 1. Configure Environment Variables

```bash
cp .env.example .env
```

Edit `.env` and set your active LLM provider and key (for example `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-2.5-flash`, `GEMINI_API_KEY=...`).

### 2. Backend Setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Initialize SQLite database schema
python scripts/init_db.py

# Start FastAPI server
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Running Automated Tests

```bash
cd backend
.venv/bin/pytest -v
```

Test coverage includes:
- Authentication, password hashing, JWT sessions, protected route enforcement (`tests/test_auth.py`)
- Multi-PDF extraction, table parsing, page-preserving chunking, OCR fallback, invalid/empty PDF checks (`tests/test_pdf_and_ocr.py`)
- Multi-PDF upload, preview, deletion, and strict cross-user isolation (`tests/test_documents.py`)
- ChromaDB indexing, user-isolated RAG retrieval, citation mapping, streaming SSE chat, insufficient-evidence handling (`tests/test_rag_and_citations.py`)
- Structured research extraction, section regeneration, multi-paper comparison + export, gap discovery, 11-section literature review + DOCX/PDF export, knowledge graph (`tests/test_research_modules.py`)
- Prompt injection sanitization, missing API key errors, LLM retry/failure handling (`tests/test_security_and_errors.py`)

Frontend production check:

```bash
cd frontend
npm run build
```

---

## Deployment Notes

- **Database**: Switch `DATABASE_URL` in `.env` to a PostgreSQL connection string (e.g., `postgresql+psycopg://user:pass@db:5432/paperwise`) without modifying application code.
- **Containers**: Run `docker compose up --build` (see `docker-compose.yml`) for containerized deployment with persistent volumes for uploads, SQLite/PostgreSQL, and ChromaDB.
- **Security**: Always set a strong random `SECRET_KEY` and restrict `CORS_ORIGINS` to your production domain. Never expose LLM API keys in frontend `VITE_*` variables.
