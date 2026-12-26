# RAGLens — System Architecture & Specification

## 1. Project Overview & Philosophy
**RAGLens** is an automated RAG evaluation platform. Users upload complete RAG projects (the *System Under Test*), and RAGLens acts strictly as the **Evaluator/Judge**.
- **Evaluator, Not SUT:** RAGLens never rewrites, runs arbitrary code during static analysis, or replaces the uploaded RAG.
- **Normalized Interface:** Evaluator communicates with any RAG through a normalized interface: `ask(question) -> {answer: str, contexts: list[str]}`.
- **Truthful & Reproducible:** Never fabricate or default missing scores to 0. Store explicit statuses (`completed`, `failed`, `unavailable`) with diagnostic evidence.

---

## 2. Technology Stack
- **Backend:** Python 3.12, FastAPI, SQLAlchemy ORM, SQLite database, Pydantic v2.
- **Frontend:** React 18 / Vite, JavaScript (ES modules, NO TypeScript), Vanilla CSS with CSS Variables and CSS Modules, `lucide-react` icons.
- **Evaluation (Phases 2+):** RAGAS + DeepEval (API-based judges, no local model weights).
- **Testing:** pytest, FastAPI TestClient.

---

## 3. Database Schema

### Table: `projects`
Stores high-level metadata of an uploaded RAG project.
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | VARCHAR(36) | Primary Key (UUID4) |
| `name` | VARCHAR(255) | Project display name |
| `description` | TEXT | Optional description |
| `status` | VARCHAR(50) | `created`, `uploading`, `uploaded`, `analyzing`, `ready`, `failed`, `archived` |
| `source_archive_path` | VARCHAR(500) | Storage location of the uploaded `.zip` archive |
| `extracted_path` | VARCHAR(500) | Root directory of the securely unpacked project files |
| `created_at` | DATETIME | Timestamp (UTC) |
| `updated_at` | DATETIME | Timestamp (UTC) |
| `is_archived` | BOOLEAN | Default FALSE, soft-delete flag |

### Table: `project_analyses`
Stores static architecture analysis results for a project.
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | VARCHAR(36) | Primary Key (UUID4) |
| `project_id` | VARCHAR(36) | Foreign Key -> `projects.id` (ON DELETE CASCADE) |
| `compatibility` | VARCHAR(50) | `supported`, `needs_config`, `unsupported` |
| `language` | VARCHAR(50) | `python`, `javascript`, `typescript`, `unknown` |
| `framework` | VARCHAR(50) | `fastapi`, `flask`, `django`, `streamlit`, `gradio`, `express`, `unknown` |
| `entry_point` | VARCHAR(500) | Relative path to detected entrypoint file or `null` |
| `llm_provider` | VARCHAR(100) | `openai`, `anthropic`, `gemini`, `groq`, `ollama`, `unknown` |
| `embedding_model` | VARCHAR(100) | Model name if detected or `not detected` |
| `vector_db` | VARCHAR(100) | `chroma`, `faiss`, `pinecone`, `qdrant`, `weaviate`, `pgvector`, `milvus`, etc. |
| `chunking_strategy` | VARCHAR(100) | Detected chunking hints or `not detected` |
| `reranker` | VARCHAR(100) | Detected reranker hints or `not detected` |
| `report_json` | JSON / TEXT | Structured JSON with confidence, evidence, routes, env vars, warnings |
| `created_at` | DATETIME | Timestamp (UTC) |

---

### Table: `datasets`
Stores test dataset containers for evaluation suites.
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | VARCHAR(36) | Primary Key (UUID4) |
| `name` | VARCHAR(255) | Dataset display name |
| `description` | TEXT | Optional description |
| `is_archived` | BOOLEAN | Default FALSE |
| `created_at` | DATETIME | Timestamp (UTC) |
| `updated_at` | DATETIME | Timestamp (UTC) |

### Table: `dataset_versions`
Immutable snapshots of datasets used to guarantee evaluation reproducibility.
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | VARCHAR(36) | Primary Key (UUID4) |
| `dataset_id` | VARCHAR(36) | Foreign Key -> `datasets.id` |
| `version_number` | INTEGER | Incremental version number (1, 2, ...) |
| `name` | VARCHAR(255) | Optional version label (e.g. 'v1 - Smoke Test') |
| `description` | TEXT | Optional version description |
| `is_immutable` | BOOLEAN | Default TRUE |
| `snapshot_json` | JSON | Complete JSON snapshot of active test cases at creation |
| `created_at` | DATETIME | Timestamp (UTC) |

### Table: `test_cases`
Individual question/reference pairs in a dataset.
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | VARCHAR(36) | Primary Key (UUID4) |
| `dataset_id` | VARCHAR(36) | Foreign Key -> `datasets.id` |
| `question` | TEXT | Test query (non-empty) |
| `reference_answer` | TEXT | Ground-truth reference answer (optional) |
| `category` | VARCHAR(50) | `factual`, `contextual`, `multi-hop`, `negative`, `out-of-domain`, `custom` |
| `is_active` | BOOLEAN | Default TRUE |
| `created_at` | DATETIME | Timestamp (UTC) |
| `updated_at` | DATETIME | Timestamp (UTC) |

### Table: `rag_adapters`
Normalized adapter configuration for connecting the evaluator to an uploaded RAG.
| Column | Type | Constraints / Description |
|---|---|---|
| `id` | VARCHAR(36) | Primary Key (UUID4) |
| `project_id` | VARCHAR(36) | Foreign Key -> `projects.id` (UNIQUE) |
| `adapter_type` | VARCHAR(50) | `http_post`, `http_get`, `python_script` |
| `endpoint` | VARCHAR(500) | Query URL or script target (e.g. `http://127.0.0.1:8001/query`) |
| `http_method` | VARCHAR(10) | `POST`, `GET` |
| `request_schema` | JSON | Request payload mapping (e.g. `{"question_key": "question"}`) |
| `response_mapping` | JSON | JSON paths for answer and contexts (`{"answer_path": "answer", "contexts_path": "contexts"}`) |
| `headers` | JSON | Header dictionary (secrets masked in API responses) |
| `timeout_seconds` | INTEGER | Default 30 |
| `is_configured` | BOOLEAN | Default TRUE when valid |
| `created_at` | DATETIME | Timestamp (UTC) |
| `updated_at` | DATETIME | Timestamp (UTC) |

---

## 4. API Endpoints

### Phase 1: Projects & Static Analysis
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/health` | Health check endpoint |
| `POST` | `/api/projects` | Create a new project record |
| `GET` | `/api/projects` | List all non-archived projects |
| `GET` | `/api/projects/{id}` | Get project details |
| `DELETE` | `/api/projects/{id}` | Soft-delete / archive a project |
| `POST` | `/api/projects/{id}/upload` | Upload ZIP archive, unpack securely, run static analyzer |
| `GET` | `/api/projects/{id}/analysis` | Retrieve static analysis report for a project |

### Phase 2: Datasets, Test Cases & Adapters
| Method | Path | Description |
|---|---|---|
| `POST` | `/api/datasets` | Create a new evaluation dataset |
| `GET` | `/api/datasets` | List all active datasets with test-case counts |
| `GET` | `/api/datasets/{id}` | Get dataset details with test cases |
| `POST` | `/api/datasets/{id}/versions` | Create immutable dataset version snapshot |
| `GET` | `/api/datasets/{id}/versions` | List versions for a dataset |
| `POST` | `/api/datasets/{id}/test-cases` | Create a new test case |
| `PUT` | `/api/test-cases/{id}` | Update test case question, reference, category, or status |
| `DELETE` | `/api/test-cases/{id}` | Archive / delete a test case |
| `GET` | `/api/datasets/{id}/test-cases` | List test cases in a dataset |
| `GET` | `/api/projects/{id}/adapter` | Get project adapter configuration (secrets masked) |
| `PUT` | `/api/projects/{id}/adapter` | Create or update adapter configuration |
| `POST` | `/api/projects/{id}/adapter/validate` | Validate adapter configuration without executing code |
| `GET` | `/api/projects/{id}/readiness` | Get evaluation readiness checklist for project |

---

## 5. Security & Isolation Rules (ZIP & Analyzer)
1. **Uncompressed Size Limit:** Maximum 150 MB.
2. **File Count Limit:** Maximum 1,000 files.
3. **Archive File Size Limit:** Maximum 50 MB.
4. **Zip-Slip Protection:** Canonical destination path verification; any entry containing `..` or escaping extraction root is rejected.
5. **Symlink Rejection:** Any archive containing symbolic links or hardlinks is aborted.
6. **Pure Static Analysis:** The analyzer operates only via AST parsing, regex, and file inspection. Zero arbitrary execution of user code.

---

## 6. Design System Tokens (Dark First)
- **Backgrounds:** Deep canvas (`#0b0f17`), Elevated cards (`#111827`), Subtle hover (`#1f2937`).
- **Borders:** Hairline border (`1px solid #1e293b`).
- **Accent:** Primary electric indigo (`#6366f1` / `#818cf8`).
- **Typography:** Primary `Inter`, Monospace `JetBrains Mono`.
- **States:** Comprehensive loading spinners, empty states, and error alerts.
