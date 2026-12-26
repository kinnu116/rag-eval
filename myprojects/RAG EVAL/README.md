# RAGLens — Automated RAG Evaluation Platform

**RAGLens** is an automated RAG (Retrieval-Augmented Generation) evaluation platform. Users upload complete external RAG projects (the *System Under Test*), and RAGLens acts strictly as the **Evaluator/Judge** to inspect architectures, test standardized queries, and evaluate retrieval and generation quality.

---

## 📌 Phase 1: Foundation, Upload, & Static Project Analysis

### Completed Deliverables
- **Core Backend Architecture:**
  - FastAPI app with CORS configured for Vite dev server (`http://localhost:5173`).
  - SQLite database managed via SQLAlchemy (`projects` and `project_analyses` tables).
  - Pydantic v2 validation models and settings management.
  - Safe ZIP extraction sandbox:
    - 50 MB archive file size limit
    - 1,000 files count limit (zip bomb defense)
    - 150 MB uncompressed size limit (decompression bomb defense)
    - Canonical path resolution against extraction root (Zip-Slip defense)
    - Rejection of symbolic links / S_IFLNK members
- **Modular Static Analyzer (`services/analyzer`):**
  - Purely static inspection via AST, regex, and file manifests. Zero arbitrary execution of user code.
  - Dedicated detectors:
    - Primary Language (`language_detector.py`)
    - Web Framework (`framework_detector.py`: FastAPI, Flask, Django, Streamlit, Gradio, Express)
    - Entry Point (`entrypoint_detector.py`: main.py, app.py, `__main__` blocks)
    - Dependency Manifests & Libraries (`dependency_detector.py`: requirements.txt, pyproject.toml, package.json)
    - LLM Provider (`llm_detector.py`: OpenAI, Anthropic, Gemini, Groq, Ollama, Cohere)
    - Embedding Model (`embedding_detector.py`: text-embedding-3-small, ada-002, MiniLM, etc.)
    - Vector Database (`vectordb_detector.py`: Chroma, FAISS, Pinecone, Qdrant, Weaviate, PgVector)
    - Chunking Strategy (`chunking_detector.py`: RecursiveCharacterSplitter, chunk_size hints)
    - Reranker Mechanism (`reranker_detector.py`: Cohere Rerank, FlashRank, CrossEncoder)
    - API Endpoints (`routes_detector.py`: extracted from AST route decorators)
    - Environment Variables (`env_detector.py`: parsed from .env templates and code references)
  - Diagnostic warnings and automated compatibility classification:
    - `supported` | `needs_config` | `unsupported`
- **Frontend (React 18 + Vite + JavaScript + Plain CSS):**
  - Dark-first aesthetic with hairline borders, electric indigo accent, Inter and JetBrains Mono typography.
  - Comprehensive UI components: Button, Card, Badge, StatusIndicator, EmptyState, LoadingSpinner.
  - Interactive Architecture Flow Diagram:
    `Documents → Chunking → Embeddings → Vector Store → Retriever → Reranker → LLM → Answer`
    (with undetected nodes truthfully presented as *"not detected"*).
  - Drag-and-drop ZIP upload with live stage tracking:
    `Uploading → Extracting → Analyzing → Detecting architecture → Ready`
  - Honest evaluation columns: displays *"Not evaluated"* for Phase 1.
- **Automated Tests:**
  - 13 passing tests across analyzer accuracy, zip safety, and API lifecycle.

---

## 🚀 How to Run

### 1. Backend Setup & Start
```bash
# Activate virtual environment
.\venv\Scripts\activate

# Install dependencies (if not already installed)
pip install -r backend/requirements.txt

# Run FastAPI backend
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```
API Documentation will be available at: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 2. Frontend Setup & Start
```bash
cd frontend

# Install dependencies (if not already installed)
npm install

# Start Vite development server
npm run dev
```
Open [http://localhost:5173](http://localhost:5173) in your browser.

### 3. Running Pytest Suite
```bash
.\venv\Scripts\pytest -v
```

---

## 📦 Sample Fixtures
Sample zipped RAG fixtures are available in `sample_data/`:
1. `sample_data/fastapi_chroma_rag.zip` (FastAPI + Chroma + OpenAI)
2. `sample_data/flask_faiss_rag.zip` (Flask + FAISS + Claude)
3. `sample_data/unrecognizable_project.zip` (Generic non-RAG script)
