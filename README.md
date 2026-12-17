# PAPERWISE 📚

<img width="1470" height="835" alt="Screenshot 2026-12-15 at 11 28 15 PM" src="https://github.com/user-attachments/assets/b127b517-ad8e-4b39-86d6-28cf86c401d4" />

AI-powered research intelligence for analyzing papers, connecting findings, and exploring what to study next.

PAPERWISE is an academic research platform that transforms research papers into structured, interconnected knowledge. It helps researchers analyze papers, compare studies, explore research gaps, draft literature reviews, and discover relationships between concepts.
Turn research papers into connected knowledge. Turn knowledge into discovery.

# ✨ Features
- 📄 Research Paper Analysis to extract objectives, methods, findings, and limitations
- 🔎 Page-Aware Citations to trace answers back to their source pages
- 📊 Multi-Paper Comparison with structured comparison matrices and interactive charts
- 🧭 Research Gap Exploration across individual papers and document collections
- 📝 Literature Review Drafting with an editable, structured 11-section format
- 💬 Evidence-Grounded Research Assistant powered by retrieval-augmented generation (RAG)
- 🕸️ Interactive Knowledge Graphs to explore relationships between concepts
- 🧠 Document Intelligence for extracting text, headings, tables, and document structure
- 🔍 OCR Support for scanned PDFs when Tesseract is configured
- 📤 DOCX and PDF Export for literature review drafts
- 🔐 Secure Research Workspaces with authentication and user-level document isolation

# 🧠 Research Assistant

<img width="1454" height="794" alt="Screenshot 2026-12-11 at 10 41 33 PM" src="https://github.com/user-attachments/assets/a45db882-add6-44d2-90ca-90345e483913" />

PAPERWISE uses retrieval-augmented generation (RAG) to answer questions using content from uploaded papers.

Uploaded Research Papers
          ↓
Text Extraction and OCR
          ↓
Token-Aware Chunking
          ↓
Semantic and Lexical Retrieval
          ↓
Relevant Evidence and Page References
          ↓
Language Model Response
          ↓
Answer with Page-Aware Citations

The assistant can respond cautiously when the uploaded papers do not contain enough evidence to answer a question.

# 📄 Paper Analysis

<img width="1454" height="794" alt="Screenshot 2026-12-11 at 10 40 34 PM" src="https://github.com/user-attachments/assets/9b502e81-a5c8-4f2e-bb9a-da4aa946ae8e" />

PAPERWISE processes academic PDFs and extracts structured research information, including:
- Research objectives
- Methodologies
- Findings
- Limitations
- Page-level source references
The extracted information can be used to explore individual papers or compare findings across a collection.

# 📊 Multi-Paper Comparison

<img width="1470" height="835" alt="Screenshot 2026-12-17 at 12 01 14 PM" src="https://github.com/user-attachments/assets/a830d03f-eea9-4dc1-a7aa-ed89d10821cd" />

Researchers can compare multiple papers using structured views that help highlight:
- Similarities and differences
- Methods and study approaches
- Findings and conclusions
- Research themes across a document collection
Interactive charts can help visualize selected research dimensions.

# 🧭 Research Gap Exploration

<img width="1470" height="835" alt="Screenshot 2026-12-17 at 12 01 56 PM" src="https://github.com/user-attachments/assets/d355bfab-f154-4ac0-81f6-f895feca6701" />

PAPERWISE helps researchers explore potential gaps in the papers they upload.

The platform can:
- Surface research gaps explicitly mentioned by paper authors.
- Suggest potential opportunities inferred from the available papers.
- Highlight themes and underexplored directions across a collection.
Note: AI-inferred opportunities are suggestions for further investigation, not verified conclusions.

# 📝 Literature Review Drafting

<img width="1470" height="835" alt="Screenshot 2026-12-17 at 12 03 31 PM" src="https://github.com/user-attachments/assets/681681ad-f583-429f-9989-6bae5ce7a1a8" />

PAPERWISE can generate a structured, 11-section literature review draft using selected research papers.

Researchers can:
- Edit generated content before exporting it.
- Organize findings across multiple papers.
- Export the review to DOCX or PDF.
Note: Review drafts should be verified against the cited source material before submission or publication.

# 🕸️ Knowledge Graphs

<img width="1470" height="835" alt="Screenshot 2026-12-17 at 12 03 44 PM" src="https://github.com/user-attachments/assets/5ea7afba-fe68-4ba1-acf1-1ced5f0c38e7" />

Interactive knowledge graphs help researchers explore relationships between concepts found in uploaded papers.

They can be used to:
- Visualize connections between research concepts.
- Explore related topics across papers.
- Identify themes that may lead to new research questions.

# 🏗️ System Architecture

┌────────────────────────────────────────┐
│              FRONTEND                  │
│                                        │
│  React · TypeScript · Tailwind CSS     │
│  Research Workspace · Charts · Graphs  │
└────────────────────┬───────────────────┘
                     │
                     ▼
┌────────────────────────────────────────┐
│              FASTAPI API                │
│                                        │
│  REST Endpoints · Authentication       │
│  Document and Research Workflows       │
└────────────────────┬───────────────────┘
                     │
          ┌──────────┴──────────┐
          ▼                     ▼
┌───────────────────┐  ┌──────────────────┐
│ DOCUMENT PROCESSING│  │ AUTHENTICATION   │
│                   │  │                  │
│ PDF Extraction    │  │ JWT · bcrypt     │
│ OCR · Chunking    │  │ Access Control   │
└─────────┬─────────┘  └──────────────────┘
          │
          ▼
┌────────────────────────────────────────┐
│          AI AND RETRIEVAL               │
│                                        │
│  Language Models · Hybrid RAG          │
│  Semantic and Lexical Search           │
└───────────────┬────────────────────────┘
                │
       ┌────────┴────────┐
       ▼                 ▼
┌──────────────┐  ┌──────────────────────┐
│  CHROMADB    │  │   SQL DATABASE       │
│              │  │                      │
│ Vector Index │  │ SQLite / PostgreSQL  │
└──────┬───────┘  └──────────┬───────────┘
       └────────────┬────────┘
                    ▼
┌────────────────────────────────────────┐
│        RESEARCH INTELLIGENCE            │
│                                        │
│ Analysis · Comparison · Gap Exploration│
│ Literature Reviews · Knowledge Graphs  │
└────────────────────────────────────────┘

# 🔄 Document Processing Pipeline

Research Paper PDF
        ↓
Text, Heading, and Table Extraction
        ↓
OCR Fallback for Scanned Pages
        ↓
Overlapping, Token-Aware Chunking
        ↓
Page References and Source Metadata
        ↓
Indexing for Search and RAG

# ⚙️ Tech Stack
Frontend
- React 18
- TypeScript
- Tailwind CSS v4
- Framer Motion
- Lucide React
- Recharts
Backend
- Python
- FastAPI
- REST APIs
- SQLAlchemy 2.0
- Pydantic v2
AI and Retrieval
- Google Gemini API
- OpenAI API
- Groq
- Ollama
- Sentence Transformers
- ChromaDB
- Retrieval-Augmented Generation (RAG)
Document Processing
- PyMuPDF
- PDFPlumber
- Tesseract OCR
- pytesseract
Database and Security
- SQLite with WAL mode
- PostgreSQL-compatible SQLAlchemy ORM
- JWT authentication
- bcrypt password hashing
- Sliding-window rate limiting
Development and Deployment
- Git
- GitHub
- Docker
- Vercel
- Render

# 🚀 Getting Started
Prerequisites
Install the following before running PAPERWISE locally:
- Python 3.9 or later
- Node.js 20 or later
- npm
- Git
- Tesseract OCR, if you need to process scanned image-only PDFs
Install Tesseract OCR:
# macOS
brew install tesseract

# Ubuntu or Debian
sudo apt-get install tesseract-ocr

1. Clone the Repository
git clone https://github.com/Arjunsrivatsa13/PaperWise.git
cd PaperWise

2. Configure Environment Variables
Create a local environment file:
cp .env.example .env

Configure your preferred LLM provider and credentials in .env.
Example:
LLM_PROVIDER=gemini
LLM_MODEL=gemini-2.5-flash
GEMINI_API_KEY=your_api_key_here

PAPERWISE supports the following provider environment variables:
| Provider | Environment variable |
|---|---|
| Google Gemini | `GEMINI_API_KEY` |
| OpenAI | `OPENAI_API_KEY` |
| Groq | `GROQ_API_KEY` |
| Ollama | `OLLAMA_BASE_URL` |

The default provider is gemini. Use a model name supported by your provider.
Security: Never commit real API keys or secrets to GitHub.

3. Install and Start the Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/init_db.py
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

the backend runs at:
http://127.0.0.1:8000

4. Install and Start the Frontend
Open a second terminal from the repository root:
cd frontend
npm install
npm run dev

The frontend runs at:
http://localhost:5173

# 🧪 Testing and Build
Run the backend tests:
cd backend
.venv/bin/pytest -v
The project’s listed test areas include:
- Authentication and protected routes
- PDF extraction and OCR
- Document upload, preview, deletion, and user isolation
- RAG retrieval, citations, and streaming
- Research analysis, comparison, and gap exploration
- Literature review generation
- Security and error handling
Build the frontend for production:
cd frontend
npm run build

# 🌐 Deployment
PAPERWISE uses separate hosting for its frontend and backend.
Component	Platform
Frontend	Vercel
Backend	Render
Source code	GitHub
- Live application: paper-wise-seven.vercel.app
- Backend API: paperwise-api.onrender.com
- GitHub repository: Arjunsrivatsa13/PaperWise

Configure the environment variables required by the application in each hosting platform.

Backend Environment Variables
Examples include:
GEMINI_API_KEY
SECRET_KEY
CORS_ORIGINS

Add any other provider and database settings required by your deployment.

Frontend Environment Variables
VITE_API_BASE_URL
Keep API keys and private credentials on the backend. For production, configure persistent storage for uploaded PDFs and the ChromaDB index, and use a persistent database suitable for the deployment.

# 🔐 Security Considerations
- Store API keys and credentials in environment variables or a secrets manager.
- Use a strong, randomly generated application secret.
- Restrict CORS to trusted frontend origins.
- Require authentication for protected routes.
- Enforce user-level document and workspace isolation.
- Treat uploaded files and their contents as untrusted input.
- Avoid committing .env files or sensitive credentials.

# 🎯 Project Goals
PAPERWISE was built to explore:
- AI-assisted academic research workflows
- Retrieval-augmented generation for research papers
- Evidence-grounded question answering
- Document processing and OCR
- Cross-paper comparison and research gap exploration
- Literature review drafting
- Knowledge graph exploration
- Secure, full-stack application development

# 🔮 Future Improvements
Potential future development includes:
- Broader cross-domain research discovery
- Stronger citation verification and evidence traceability
- Collaborative research workspaces
- Research trend identification
- Additional embedding and retrieval strategies
- Improved support for large research collections
- More LLM providers and model configuration options

# 📄 Project Information
Field	Details
Project name	PAPERWISE
Category	Artificial intelligence, NLP, full-stack development, and RAG
Project type	Academic research intelligence platform
Repository	Arjunsrivatsa13/PaperWise

# ⭐ Why PAPERWISE?
Academic research involves more than reading papers one at a time. Researchers need to compare methods, connect findings, assess evidence, and identify questions that deserve further study.

PAPERWISE brings these workflows into one platform and helps make research collections easier to search, understand, and explore.
Turn research papers into connected knowledge. Turn knowledge into discovery.
