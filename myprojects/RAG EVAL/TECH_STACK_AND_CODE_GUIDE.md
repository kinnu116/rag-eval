# RAGLens — Complete Tech Stack, Database, JS Functions & Evaluation Engine Guide

This README documents **everything actually implemented in the RAGLens codebase** — frontend & backend tech stack, exact package versions, database schema and connection flow, all important JavaScript functions, API routes, SQLAlchemy queries, and the exact **RAGAS** and **DeepEval** function calls.

> For running the app, see [README.md](README.md). For dashboard walkthroughs, see [PROJECT_OUTPUT_AND_EVALUATION_GUIDE.md](PROJECT_OUTPUT_AND_EVALUATION_GUIDE.md).

---

## 1. High-Level Architecture

```text
React 18 + Vite 6 Frontend (http://127.0.0.1:5173)
        │  fetch() / XMLHttpRequest to /api/* (proxied by Vite)
        ▼
FastAPI + Uvicorn Backend (http://127.0.0.1:8000)
  ├── Static Analyzer (pure AST/regex — never runs user code)
  ├── Safe ZIP Extractor (zip-slip, symlink, bomb defenses)
  ├── Subprocess Process Manager (isolated venv per uploaded RAG)
  ├── SQLAlchemy 2.0 ORM ──► SQLite (./raglens.db)
  └── Background Evaluation Pipeline
        ├── 1. call_rag() via HTTPX (EXACTLY ONCE per test case)
        ├── 2. run_ragas_metrics()    (RAGAS 0.4.3)
        └── 3. run_deepeval_metrics() (DeepEval 4.2.8)
```

---

## 2. Full Tech Stack & Exact Versions

### 2.1 Backend (Python 3.12.10 in root `.\venv`)
| Category | Library / Tool | Version | Role |
| :--- | :--- | :--- | :--- |
| Runtime | Python (root `.\venv`) | `3.12.10` | Backend & evaluation runtime (`.\backend\.venv` is Python 3.14.5 & incomplete — do not use) |
| Web Framework | `fastapi` | `0.115.6` | REST API, dependency injection (`Depends`), `BackgroundTasks`, CORS |
| ASGI Server | `uvicorn` | `0.34.0` | Runs `backend.app.main:app` with hot reload |
| Validation & Config | `pydantic` / `pydantic-settings` | `2.13.5` / `2.15.0` | Request/response schemas & `.env` configuration |
| ORM | `SQLAlchemy` | `2.0.36` | Declarative models, relationships, session management & queries |
| Database | SQLite | Built-in | Local file DB stored at `./raglens.db` |
| File Uploads | `python-multipart` | `0.0.20` | Multipart `.zip` upload handling (`UploadFile`) |
| Env Loading | `python-dotenv` | `1.2.4` | Reads `.env` variables |
| HTTP Client | `httpx` | `0.28.1` | Queries external RAG endpoints & polls health checks |
| Eval Engine 1 | `ragas` | `0.4.3` | RAG faithfulness, relevancy, precision, recall, correctness |
| Eval Engine 2 | `deepeval` | `4.2.8` | Faithfulness, relevancy, hallucination, G-Eval correctness |
| Eval Data Wrapper | `datasets` (HuggingFace) | `5.0.1` | Wraps single sample into `HFDataset.from_dict()` for RAGAS |
| LLM SDKs / LangChain | `openai` | `1.109.1` | Default LLM judge provider (requires `OPENAI_API_KEY`) |
| | `langchain` / `langchain-core` | `1.4.3` / `1.6.7` | Underlying LLM/chain abstractions used by RAGAS |
| | `langchain-community` | `0.3.31` | Community integrations |
| | `langchain-openai` | `1.1.9` | OpenAI wrapper for judge calls |
| | `langchain-text-splitters` | `1.1.3` | Text splitting utilities |
| Data / Token Utilities | `numpy` / `pandas` / `pyarrow` / `tiktoken` | `2.5.3` / `3.0.6` / `23.0.1` / `0.14.0` | DataFrame conversion (`score_result.to_pandas()`), dataset internals, tokenization |
| Testing | `pytest` / `pytest-asyncio` | `9.1.1` / `1.4.0` | Automated tests (`pytest.ini`: `testpaths = tests`) |
| Extra Installed | `google-genai` | `2.28.0` | Installed in venv |

> Note: `backend/requirements.txt` only lists the 9 core Phase 1 packages (`fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `python-multipart`, `python-dotenv`, `pytest`, `httpx`). Evaluation packages (`ragas`, `deepeval`, `datasets`, `openai`, `langchain*`) are already installed in `.\venv`.

### 2.2 Frontend (JavaScript — `frontend/`)
| Category | Library / Tool | Version | Role |
| :--- | :--- | :--- | :--- |
| UI Library | `react` / `react-dom` | `^18.3.1` | Component rendering & hooks (`useState`, `useEffect`, `useCallback`, `useRef`) |
| Build Tool / Dev Server | `vite` | `^6.0.7` | HMR dev server (`127.0.0.1:5173`) & `/api` reverse proxy to `127.0.0.1:8000` |
| React Plugin | `@vitejs/plugin-react` | `^4.3.4` | JSX & Fast Refresh |
| Icons | `lucide-react` | `^0.473.0` | SVG icons across UI & dashboard |
| Styling | Plain CSS Modules (`*.module.css`) | Native | Scoped styles + CSS custom properties in `src/styles/tokens.css` & `base.css` |
| Graphics | HTML5 `<canvas>` + `requestAnimationFrame` | Native | Animated RAG topology background on landing page |
| JS Runtime | Node.js / npm | `v24.16.0` / `11.13.0` | Tooling & scripts (`dev`, `build`, `preview`) |

*(No TypeScript, no TailwindCSS, no React Router, no Redux/Zustand, no Axios — routing is state-based in `App.jsx` and HTTP uses native `fetch` + `XMLHttpRequest`.)*

---

## 3. Database: What It Is & How You Connected It

### 3.1 Database Type & Connection Settings
- **Database:** **SQLite** file database at `./raglens.db` (configured via `DATABASE_URL` in `backend/app/core/config.py`).
- **Config class:** `Settings(BaseSettings)` loads `.env` (UTF-8, ignores extra keys) with default:
  ```python
  DATABASE_URL: str = "sqlite:///./raglens.db"
  ```
- **Engine, Session & Base** (`backend/app/core/database.py`):
  ```python
  from sqlalchemy import create_engine
  from sqlalchemy.orm import declarative_base, sessionmaker
  from backend.app.core.config import settings

  engine = create_engine(
      settings.DATABASE_URL,
      connect_args={"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}
  )

  SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
  Base = declarative_base()

  def get_db():
      db = SessionLocal()
      try:
          yield db
      finally:
          db.close()
  ```
  - **Why `check_same_thread=False`?** SQLite by default rejects sharing a connection across threads; FastAPI serves sync endpoints in a threadpool, so this flag is required.
  - **How routes connect:** Every FastAPI endpoint injects a request-scoped session via `db: Session = Depends(get_db)` and `get_db()` guarantees `db.close()` in `finally`.
  - **How background tasks connect:** Background tasks (`_background_run` in `evaluations.py` and `_run_start_pipeline` in `processes.py`) **cannot reuse the request session** — they open their own isolated session with `with SessionLocal() as db:`.
  - **How tables are created:** On startup, `backend/app/main.py` imports all ORM models and calls:
    ```python
    Base.metadata.create_all(bind=engine)
    ```
    *(No Alembic migrations — SQLAlchemy creates missing tables automatically.)*

### 3.2 All 9 Database Tables & Relationships

| Table (`__tablename__`) | Model (`backend/app/models/`) | Key Columns | Relationships |
| :--- | :--- | :--- | :--- |
| `projects` | `Project` (`project.py`) | `id` (UUID PK), `name`, `description`, `status`, `source_archive_path`, `extracted_path`, `is_archived`, `created_at`, `updated_at` | 1:1 `analysis`, 1:1 `adapter`, 1:1 `rag_process` (`cascade="all, delete-orphan"`) |
| `project_analyses` | `ProjectAnalysis` (`analysis.py`) | `id` (PK), `project_id` (FK unique → `projects.id`), `compatibility`, `language`, `framework`, `entry_point`, `llm_provider`, `embedding_model`, `vector_db`, `chunking_strategy`, `reranker`, `report_json` (JSON), `created_at` | N:1 `project` |
| `datasets` | `Dataset` (`dataset.py`) | `id` (PK), `name`, `description`, `is_archived`, `created_at`, `updated_at` | 1:N `test_cases`, 1:N `versions` |
| `dataset_versions` | `DatasetVersion` (`dataset.py`) | `id` (PK), `dataset_id` (FK → `datasets.id`), `version_number`, `name`, `description`, `is_immutable`, `snapshot_json` (JSON list of frozen test cases), `created_at` | N:1 `dataset` |
| `test_cases` | `TestCase` (`dataset.py`) | `id` (PK), `dataset_id` (FK → `datasets.id`), `question`, `reference_answer`, `category`, `is_active`, `created_at`, `updated_at` | N:1 `dataset` |
| `rag_adapters` | `RagAdapter` (`adapter.py`) | `id` (PK), `project_id` (FK unique → `projects.id`), `adapter_type`, `endpoint`, `http_method`, `request_schema` (JSON), `response_mapping` (JSON), `headers` (JSON), `timeout_seconds`, `is_configured`, `created_at`, `updated_at` | N:1 `project` |
| `rag_processes` | `RagProcess` (`process.py`) | `id` (PK), `project_id` (FK unique → `projects.id`), `state`, `pid`, `port`, `extracted_path`, `venv_path`, `log_path`, `error_message`, `install_log`, `started_at`, `ready_at`, `stopped_at`, `created_at`, `updated_at` | N:1 `project` |
| `eval_runs` | `EvalRun` (`evaluation.py`) | `id` (PK), `project_id` (FK → `projects.id`), `dataset_version_id` (FK SET NULL → `dataset_versions.id`), `state`, `config_snapshot` (JSON), `total_cases`, `completed_cases`, `failed_cases`, `error_message`, `started_at`, `completed_at`, `created_at`, `updated_at` | N:1 `project`, N:1 `dataset_version`, 1:N `case_results` |
| `eval_case_results` | `EvalCaseResult` (`evaluation.py`) | `id` (PK), `run_id` (FK → `eval_runs.id`), `test_case_id`, `question`, `reference_answer`, `category`, `generated_answer`, `retrieved_contexts` (JSON), `rag_call_status`, `rag_error`, `rag_latency_ms`, `ragas_metrics` (JSON), `deepeval_metrics` (JSON), `created_at`, `updated_at` | N:1 `run` |

*(Total: **9 tables** across 6 model files. All primary keys are string UUIDv4 values via `str(uuid.uuid4())`.)*

### 3.3 Main SQLAlchemy Queries Used in the App
All database access uses SQLAlchemy ORM queries (no raw SQL strings):
- **List active projects:**
  ```python
  db.query(Project).filter(Project.is_archived == False).order_by(Project.created_at.desc()).all()
  ```
- **Soft-delete (archive) a project:** sets `project.is_archived = True; project.status = "archived"; db.commit()`
- **Upsert static analysis after ZIP upload:**
  ```python
  existing_analysis = db.query(ProjectAnalysis).filter(ProjectAnalysis.project_id == project_id).first()
  ```
  Updates columns if present, else `db.add(ProjectAnalysis(...))`.
- **Snapshot immutable dataset version:**
  ```python
  existing_count = db.query(DatasetVersion).filter(DatasetVersion.dataset_id == dataset_id).count()
  active_cases = db.query(TestCase).filter(
      TestCase.dataset_id == dataset_id, TestCase.is_active == True
  ).order_by(TestCase.created_at.asc()).all()
  ```
  Freezes `[{id, question, reference_answer, category}, ...]` into `DatasetVersion.snapshot_json`.
- **Dataset counts** (`_build_dataset_response`):
  - `db.query(TestCase).filter(TestCase.dataset_id == ds.id).count()`
  - `db.query(TestCase).filter(TestCase.dataset_id == ds.id, TestCase.is_active == True).count()`
  - `db.query(DatasetVersion).filter(DatasetVersion.dataset_id == ds.id).count()`
- **Upsert adapter config:**
  ```python
  existing = db.query(RagAdapter).filter(RagAdapter.project_id == project_id).first()
  ```
- **List evaluation runs (newest first):**
  ```python
  runs = db.query(EvalRun).order_by(EvalRun.created_at.desc()).all()
  ```
- **Load single run & case results:**
  ```python
  run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
  # Lazy-loads run.case_results ordered by EvalCaseResult.created_at
  ```
- **Retry run:** deletes every row in `list(run.case_results)`, resets counters/timestamps, sets `state = "queued"`, commits, and re-enqueues `_background_run`.
- **Background evaluation persistence:** commits **after each step** (case created → RAG called → RAGAS saved → DeepEval saved & `completed_cases += 1`), so partial progress is never lost on error.

---

## 4. Backend API Endpoints (`prefix="/api"`)

Defined across `backend/app/main.py` and `backend/app/api/`:

| Router File | Method & Path | Purpose |
| :--- | :--- | :--- |
| `main.py` | `GET /api/health` | Returns `{status: "healthy", service: "RAGLens", version: "0.4.0", phase: "4"}` |
| `projects.py` | `POST /api/projects` | Create project |
| | `GET /api/projects` | List non-archived projects |
| | `GET /api/projects/{project_id}` | Get project details |
| | `DELETE /api/projects/{project_id}` | Archive project (soft delete) |
| | `POST /api/projects/{project_id}/upload` | Stream ZIP (50 MB max), `safe_extract_zip()`, `static_analyzer.analyze_project()`, upsert `ProjectAnalysis` |
| `analysis.py` | `GET /api/projects/{project_id}/analysis` | Return saved `ProjectAnalysis` |
| `datasets.py` | `POST /api/datasets`, `GET /api/datasets`, `GET /api/datasets/{id}` | Dataset CRUD |
| | `POST /api/datasets/{id}/versions`, `GET /api/datasets/{id}/versions` | Create/list immutable snapshots |
| | `POST /api/datasets/{id}/test-cases`, `GET /api/datasets/{id}/test-cases` | Add/list test cases |
| | `PUT /api/test-cases/{id}`, `DELETE /api/test-cases/{id}` | Update/toggle/delete test case |
| `adapters.py` | `PUT /api/projects/{id}/adapter`, `GET /api/projects/{id}/adapter` | Save/get RAG HTTP adapter config |
| | `POST /api/projects/{id}/adapter/validate` | Pure-static validation of URL, `answer_path`, `contexts_path`, `question_key` |
| | `GET /api/projects/{id}/readiness` | Project readiness checklist |
| `processes.py` | `POST /api/projects/{id}/process/start` | Background: create venv, allocate free port, launch subprocess, poll health |
| | `GET /api/projects/{id}/process` | Poll subprocess state (`preparing`, `starting`, `ready`, `stopping`, `stopped`, `failed`, `timeout`) |
| | `POST /api/projects/{id}/process/stop` | Stop running subprocess |
| | `GET /api/projects/{id}/process/logs` | Tail last 20 KB of `.raglens_stdout.log` |
| | `GET /api/projects/{id}/process/entrypoint` | Dry-run entrypoint detection |
| `evaluations.py` | `POST /api/eval-runs` | Returns `202 Accepted` with `state="queued"`; launches `_background_run` |
| | `GET /api/eval-runs` | List runs with computed aggregate KPIs |
| | `GET /api/eval-runs/{run_id}` | Full run detail + all `case_results` |
| | `GET /api/eval-runs/{run_id}/case-results` | Only `case_results` for a run |
| | `POST /api/eval-runs/{run_id}/retry` | Reset run, delete old cases, re-queue `_background_run` |

---

## 5. How the Evaluation Pipeline Calls the Target RAG, RAGAS & DeepEval

### 5.1 Orchestrator (`backend/app/services/evaluator.py`)
`run_evaluation()` executes the pipeline for one `EvalRun`:
1. Marks `run.state = "running"`, captures `config_snapshot` via `_build_config_snapshot()` (includes adapter settings *minus headers*, dataset version number, `get_ragas_version()`, `get_deepeval_version()`, requested metric lists, timestamp).
2. Loops through each test case in `dataset_version.snapshot_json`:
   - Creates `EvalCaseResult` row.
   - **Step 1 — Single-Query SUT Invariant:** calls `call_rag(question, adapter_config)` **exactly once**.
   - If `rag_result.status == "failed"`, marks all RAGAS and DeepEval metrics as `status="unavailable"` (never `0.0`), increments `run.failed_cases`, and skips judge calls.
   - **Step 2 — RAGAS:** calls `run_ragas_metrics(...)` with the cached `(question, rag_result.answer, rag_result.contexts, reference_answer)`.
   - **Step 3 — DeepEval:** calls `run_deepeval_metrics(...)` with the **exact same** `(question, rag_result.answer, rag_result.contexts, reference_answer)`.
   - Increments `run.completed_cases` and commits.
3. Final run state:
   - `failed_cases == 0` → `"completed"`
   - `completed_cases == 0` → `"failed"`
   - Otherwise → `"completed_with_errors"`

### 5.2 Target RAG HTTP Client (`backend/app/services/rag_client.py`)
- `call_rag(question, adapter_config) -> RagCallResult`
  - Uses `httpx.Client(timeout=timeout)` with `POST` (`json={question_key: question}`) or `GET` (`params={question_key: question}`).
  - Times latency with `time.monotonic()`.
  - Extracts values using `_extract_nested(data, path)` (supports dotted paths like `"result.text"`).
  - Returns `RagCallResult(status, answer, contexts, latency_ms, error, raw_response)` where `status` is `"success"`, `"failed"`, or `"malformed"`.
  - Coerces single string contexts into `[contexts_raw]`, lists into `[str(c) for c in contexts_raw]`.

### 5.3 RAGAS Main Function Calls (`backend/app/services/ragas_runner.py`)
Every metric runs independently via:
- `run_ragas_metrics(question, generated_answer, retrieved_contexts, reference_answer, requested_metrics=None)`
  - Checks `OPENAI_API_KEY` via `_check_openai_key()`. If missing → `status="unavailable"` (never `0`).
  - Imports `ragas` via `_import_ragas()`.
  - Checks per-metric prerequisites before running `_run_single_ragas_metric()`.
- `_get_ragas_metric(metric_name, ragas_mod)` dynamically imports and instantiates the class via `importlib.import_module(...)`:

| Metric Name | Prerequisites | RAGAS Class Instantiated |
| :--- | :--- | :--- |
| `faithfulness` | `answer` + `contexts` | `ragas.metrics.Faithfulness()` |
| `answer_relevancy` | `question` + `answer` + `contexts` | `ragas.metrics.AnswerRelevancy()` |
| `context_precision` | `question` + `contexts` + `reference_answer` | `ragas.metrics.ContextPrecision()` |
| `context_recall` | `contexts` + `reference_answer` | `ragas.metrics.ContextRecall()` |
| `answer_correctness` | `answer` + `reference_answer` | `ragas.metrics.AnswerCorrectness()` |

- **Main RAGAS execution call** (`_run_single_ragas_metric`):
  ```python
  from datasets import Dataset as HFDataset

  sample = {
      "question": [question],
      "answer": [answer],
      "contexts": [contexts],
  }
  if ground_truth:
      sample["ground_truth"] = [ground_truth]

  dataset = HFDataset.from_dict(sample)
  score_result = ragas_mod.evaluate(dataset, metrics=[metric])
  score = _extract_ragas_score(score_result, metric_name)
  ```
- **Score extraction** (`_extract_ragas_score`):
  1. Tries dict-like access: `score_result[metric_name]` (takes element `[0]` if iterable).
  2. Falls back to pandas: `df = score_result.to_pandas(); df[metric_name].iloc[0]` (ignoring `NaN`).
- **Output dict shape:** `{"metric_name": ..., "status": "success"|"unavailable"|"failed", "value": round(float(score), 4)|None, "reason": ...}`

### 5.4 DeepEval Main Function Calls (`backend/app/services/deepeval_runner.py`)
Every metric runs independently via:
- `run_deepeval_metrics(question, generated_answer, retrieved_contexts, reference_answer, requested_metrics=None)`
  - Imports `deepeval` via `_import_deepeval()`.
  - Checks `OPENAI_API_KEY` via `_check_api_key()`. If missing → `status="unavailable"`.
- `_build_test_case(...)` constructs:
  ```python
  from deepeval.test_case import LLMTestCase

  LLMTestCase(
      input=question,
      actual_output=answer,
      retrieval_context=contexts,      # if provided
      expected_output=reference_answer # if provided
  )
  ```
- `_get_deepeval_metric(...)` dynamically imports and instantiates:

| Metric Name | Prerequisites | DeepEval Class & Params |
| :--- | :--- | :--- |
| `faithfulness` | `answer` + `contexts` | `deepeval.metrics.FaithfulnessMetric()` |
| `answer_relevancy` | `question` + `answer` | `deepeval.metrics.AnswerRelevancyMetric()` |
| `hallucination` | `answer` + `contexts` | `deepeval.metrics.HallucinationMetric()` |
| `answer_correctness` | `answer` + `reference_answer` | `deepeval.metrics.GEval(name="Answer Correctness", evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT, LLMTestCaseParams.EXPECTED_OUTPUT], criteria="Determine whether the actual output is factually correct and semantically equivalent to the expected output.")` |

- **Main DeepEval execution call** (`_run_deepeval_single`):
  ```python
  metric.measure(tc)
  score = getattr(metric, "score", None)
  reason = getattr(metric, "reason", "")
  ```

### 5.5 Score Aggregation & Case Status (`backend/app/api/evaluations.py`)
> **Note:** In the actual implementation, scores use **simple arithmetic means** (not weighted harmonic means), and neither runner hardcodes a specific OpenAI model name — both use RAGAS/DeepEval's default OpenAI judge model when `OPENAI_API_KEY` is set.

- **Per-question status** (`_build_case_response`):
  - Computes `overall_score = round(sum(valid_scores) / len(valid_scores), 4)` across all successful RAGAS + DeepEval metrics.
  - `rag_call_status == "failed"` → `"failed"`
  - `overall_score >= 0.70` → `"passed"`
  - `overall_score >= 0.40` → `"warning"`
  - `overall_score < 0.40` → `"failed"`
  - No valid scores but any metric failed → `"failed"`, else `"unavailable"`.
- **Run-level KPIs** (`_build_run_response`):
  - `overall_score`: arithmetic mean of case `overall_score`s.
  - `avg_faithfulness`: mean of RAGAS + DeepEval `faithfulness` scores.
  - `avg_answer_relevancy`: mean of RAGAS + DeepEval `answer_relevancy` scores.
  - `avg_context_precision`: mean of RAGAS `context_precision`.
  - `avg_context_recall`: mean of RAGAS `context_recall`.
  - `hallucination_rate`: mean of DeepEval `hallucination`.
  - `avg_latency_ms`: integer mean of `rag_latency_ms`.

---

## 6. Important Security & Static Analysis Functions (Backend)

- **`backend/app/services/zip_service.py`:**
  - `is_symlink_member(member)` — checks POSIX `S_IFLNK` (`0o120000`) in `member.external_attr >> 16`.
  - `safe_extract_zip(archive_path, extract_to, max_files=1000, max_uncompressed_bytes=150MB)` — validates ZIP format, file count, symlink rejection, uncompressed size limit, and Zip-Slip path traversal via `dest_path.relative_to(extract_to)`.
- **`backend/app/services/analyzer/static_analyzer.py`:**
  - `static_analyzer.analyze_project(project_dir)` runs 11 pure-static detectors: language, dependencies, framework, entrypoint, LLM provider, embedding model, vector DB, chunking strategy, reranker, routes, env vars — and classifies compatibility as `supported` | `needs_config` | `unsupported`.
- **`backend/app/services/process_manager.py`:**
  - `_find_free_port()` — binds port `0` on `127.0.0.1` to allocate an unused port.
  - `_safe_env()` — forwards only `PATH`, `SystemRoot`, `SYSTEMDRIVE`, `TEMP`, `TMP`, `HOME`, `USERPROFILE`, `TMPDIR` (no host secrets leaked).
  - Enforces `shell=False` for all subprocesses.

---

## 7. Important JavaScript Functions (Frontend)

### 7.1 Centralized API Client — `frontend/src/services/api.js`
Base URL: `const API_BASE = '/api'` (proxied to `http://127.0.0.1:8000` by `vite.config.js`).

| Function | HTTP Call | Purpose |
| :--- | :--- | :--- |
| `_handleResponse(res)` | — | Parses JSON & throws `Error(errorData.detail)` on non-2xx |
| `fetchProjects()`, `fetchProject(id)` | `GET /api/projects`, `GET /api/projects/:id` | List / load projects |
| `createProject({ name, description })` | `POST /api/projects` | Create project record |
| `archiveProject(projectId)` | `DELETE /api/projects/:id` | Soft-delete (archive) project |
| `uploadProjectZip(projectId, file, onProgress)` | `POST /api/projects/:id/upload` | Uses **`XMLHttpRequest`** (not `fetch`) so `xhr.upload.onprogress` can report live upload % |
| `fetchProjectAnalysis(projectId)` | `GET /api/projects/:id/analysis` | Fetch static analysis JSON |
| `fetchProjectReadiness(projectId)` | `GET /api/projects/:id/readiness` | Fetch readiness checklist |
| `fetchAdapter(id)`, `upsertAdapter(id, cfg)`, `validateAdapter(id, cfg)` | `GET` / `PUT` / `POST` `/adapter` | Manage & statically validate adapter |
| `fetchDatasets()`, `createDataset(...)`, `fetchDataset(id)` | `GET` / `POST` `/datasets` | Dataset CRUD |
| `fetchTestCases(dsId)`, `createTestCase(...)`, `updateTestCase(tcId, updates)`, `deleteTestCase(tcId)` | `GET` / `POST` / `PUT` / `DELETE` | Test case CRUD & active toggle |
| `createDatasetVersion(dsId, ...)`, `fetchDatasetVersions(dsId)` | `POST` / `GET` `/versions` | Freeze & list immutable dataset snapshots |
| `fetchProcessState(id)`, `startProcess(id, opts)`, `stopProcess(id)`, `fetchProcessLogs(id)`, `checkEntrypoint(id)` | `/api/projects/:id/process/*` | Subprocess lifecycle & log tailing |

> Note: `EvaluationsPage.jsx` defines its own inline `_get(url)` and `_post(url, body)` fetch wrappers for `/api/eval-runs` instead of putting them in `api.js`.

### 7.2 Root & Navigation — `frontend/src/App.jsx`
- `App()` — holds `showLanding`, `currentRoute` (`projects` | `upload` | `analysis` | `adapter` | `datasets` | `evaluations` | `settings`), and `selectedProjectId`.
- `handleNavigate(route)` & `handleSelectProject(projectId)` — client-side view switching without React Router.

### 7.3 Evaluation Dashboard — `frontend/src/pages/EvaluationsPage.jsx`
- `_post(url, body)` / `_get(url)` — local fetch helpers for `/api/eval-runs`.
- `loadRuns()` / `loadRunDetail(runId)` — memoized `useCallback` loaders that sync list & detail state.
- **Polling `useEffect`** — polls every **2,500 ms** via `setInterval` whenever any run is in `queued`, `pending`, or `running`, and clears on unmount/completion.
- `handleStartNewRun()` — sends `POST /api/eval-runs` with `{ project_id, dataset_version_id, requested_ragas_metrics, requested_deepeval_metrics }`, switches straight to `detail` view.
- `handleRetryRun(runId)` — triggers `POST /api/eval-runs/:id/retry` and refreshes telemetry.
- `toggleMetric(set, setFn, id)` — toggles individual RAGAS or DeepEval metrics using `Set`.
- `inspectRun(runId)` — opens the detail view and fetches case results.
- `filteredCaseResults` — filters cases by `statusFilter` (`ALL` / `PASSED` / `WARNING` / `FAILED` / `UNAVAILABLE`) and substring `searchQuery` across question, generated answer, and reference answer.
- Sub-components: `StateBadge`, `ScorePill` (`>=0.7` high, `>=0.4` mid, `<0.4` low), `QuestionStatusBadge`, `QuestionResultAccordion` (expandable card with `handleCopy()` using `navigator.clipboard.writeText()`).

### 7.4 Upload Page — `frontend/src/pages/UploadPage.jsx`
- `validateAndSetFile(selectedFile)` — enforces `.zip` extension and 50 MB max size, auto-fills project name from filename.
- `handleDragOver`, `handleDragLeave`, `handleDrop`, `handleFileChange` — drag-and-drop and file picker handlers.
- `getStageIndex(currentStage)` — maps stage strings (`uploading` → `extracting` → `analyzing` → `detecting` → `ready`) to step index.
- `handleSubmit(e)` — creates project via `createProject()`, uploads via `uploadProjectZip()` with progress callback, simulates intermediate visual stages after 100% upload, and auto-navigates to `analysis`.

### 7.5 Adapter & Process Control — `frontend/src/pages/AdapterPage.jsx`
- `parseJson(str, fallback)` — safe JSON parser for textarea configs.
- `buildAdapterPayload()` — parses `request_schema`, `response_mapping`, `headers`, and coerces `timeout_seconds` to `Number`.
- `loadAdapter(pid)`, `loadProcess(pid)`, `loadEntrypoint(pid)`, `loadAnalysis(pid)` — parallel project-context loaders.
- **Polling `useEffect`** — polls `fetchProcessState(projectId)` every **2,500 ms** while `state` is `preparing` or `starting`, then fetches logs automatically on exit.
- `handleValidate()`, `handleSave()`, `handleStart()`, `handleStop()`, `handleRefreshLogs()`.

### 7.6 Datasets Page — `frontend/src/pages/DatasetsPage.jsx`
- `loadDatasets()` / `loadDatasetDetail(id)` — uses `Promise.all([fetchDataset(id), fetchDatasetVersions(id)])`.
- `handleCreateDataset()`, `handleAddTestCase()`, `handleDelete(tcId)`, `handleToggleActive(tc)`, `handleSnapshot()` (calls `createDatasetVersion()` to freeze active test cases).

### 7.7 Projects & Analysis Pages
- `ProjectsPage.jsx`: `loadProjects()`, `handleArchive(id, e)` (with `e.stopPropagation()` and `window.confirm()`).
- `AnalysisPage.jsx`: loads `Promise.all([fetchProject(projectId), fetchProjectAnalysis(projectId)])` and passes data into `ArchitectureDiagram`.
- `ArchitectureDiagram.jsx`: renders the 8-node visual flow (`Documents → Chunking → Embeddings → Vector Store → Retriever → Reranker → LLM → Answer`), marking missing values as `"not detected"`.

### 7.8 Landing Canvas Animation — `frontend/src/components/landing/PipelineCanvas.jsx`
- `PipelineCanvas({ className, style })` — zero-React-re-render HTML5 Canvas simulation driven by `requestAnimationFrame`:
  - Respects `window.matchMedia('(prefers-reduced-motion: reduce)')`.
  - `initTopology()` — builds 18 normalized nodes, 19 directed edges, and 72 flowing particles (32 on mobile `< 768px`).
  - `resize()` + `ResizeObserver` — high-DPI scaling (`Math.min(window.devicePixelRatio || 1, 2)`).
  - `handleMouseMove(e)` / `handleMouseLeave()` — tracks cursor in memory for radial spotlight glow & magnetic node repulsion (`dist < 180px`).
  - `render(currentTime)` — computes cubic Bézier curves (`ctx.bezierCurveTo`) and particle positions using the cubic Bézier formula, spawns periodic node pulse rings, and renders nodes/labels.
  - `drawTechnicalGrid(ctx, width, height, mouse)` — draws 56px minor grid lines and major intersection crosshairs.

---

## 8. File Map Quick Reference

```text
RAG EVAL/
├── backend/
│   ├── requirements.txt             # Core Phase 1 deps
│   └── app/
│       ├── main.py                  # FastAPI app, CORS, table creation, router registration
│       ├── core/
│       │   ├── config.py            # Settings (DATABASE_URL, limits, ports)
│       │   └── database.py          # SQLAlchemy engine, SessionLocal, Base, get_db()
│       ├── models/                  # 6 files defining all 9 SQLite tables
│       ├── schemas/                 # Pydantic v2 request/response schemas
│       ├── api/                     # 6 FastAPI router modules
│       └── services/
│           ├── zip_service.py       # Safe ZIP extraction sandbox
│           ├── analyzer/            # Pure-static AST/regex analyzer + 11 detectors
│           ├── process_manager.py   # Isolated venv subprocess manager
│           ├── rag_client.py        # Single-query HTTPX client (call_rag)
│           ├── ragas_runner.py      # RAGAS 0.4.3 metric runner
│           ├── deepeval_runner.py   # DeepEval 4.2.8 metric runner
│           └── evaluator.py         # End-to-end orchestrator (run_evaluation)
├── frontend/
│   ├── package.json                 # React 18, Vite 6, lucide-react
│   ├── vite.config.js               # Port 5173 + /api -> 127.0.0.1:8000 proxy
│   └── src/
│       ├── App.jsx                  # State-based routing shell
│       ├── services/api.js          # Centralized fetch/XHR API client
│       ├── pages/                   # Projects, Upload, Analysis, Adapter, Datasets, Evaluations, Settings
│       ├── components/              # Sidebar, ArchitectureDiagram, UI primitives, landing/
│       └── styles/                  # tokens.css & base.css
└── raglens.db                       # SQLite database file (auto-created)
```
