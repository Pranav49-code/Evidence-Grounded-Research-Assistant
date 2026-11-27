# Evidence-Grounded AI Research Assistant (ResearchAI)

**Research with evidence. Answers you can verify.**

ResearchAI is a web application for asking questions over a library of research PDFs. It retrieves relevant passages, generates an answer with an LLM, checks generated claims against retrieved evidence, and presents citations with source and page information.

## Project overview

Research across long documents can mean repeatedly searching for passages, checking claims, and keeping source context. ResearchAI provides a document library and a conversational interface that connects answers to retrieved passages. Its retrieval and verification steps are intended to make the evidence trail easier to inspect; they do not guarantee that every answer or verification decision is correct.

## Key features

- Upload, list, inspect, select, and delete PDF documents.
- Extract page-level text and split it into overlapping sentence-aware chunks.
- Search using dense vector retrieval and BM25, combine rankings with reciprocal-rank fusion, and rerank candidates with a cross-encoder.
- Generate answers grounded in retrieved passages, extract claims, verify claims, and abstain when verification does not support presenting an answer as verified.
- Show citations with document and page references, retrieved evidence, claim verdicts, and answer status.
- Register and log in with server-side sessions; isolate document and conversation access by user.
- Keep conversation history and create, rename, pin, and delete conversations.
- View dashboard activity and update profile details and profile photo.
- Switch between light and dark themes; the selected theme is stored in browser local storage.

## Application screenshots

Screenshots have not been added to this repository yet. Add genuine screenshots here when available; no placeholder images are linked.

## Technology stack

| Area | Technologies used |
| --- | --- |
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS, Radix UI, lucide-react |
| Backend | Python, FastAPI, Uvicorn |
| PDF processing | PyMuPDF |
| Retrieval and ML | sentence-transformers, Qdrant local client, rank-bm25, NumPy, scikit-learn |
| LLM providers | Google Gemini (`google-genai`) and Groq (`groq`) integrations |
| Database and authentication | SQLite, SQLAlchemy, Argon2 (`argon2-cffi`) |
| Development and tests | pytest, ESLint, TypeScript |

## System architecture

```mermaid
flowchart LR
  U[User] --> UI[Next.js application]
  UI -->|HTTP API and session cookie| API[FastAPI]
  API --> AUTH[Authentication and user access checks]
  API --> ING[PDF extraction, cleaning, chunking]
  ING --> EMB[Sentence Transformer embeddings]
  EMB --> Q[(Local Qdrant storage)]
  API --> DB[(SQLite users, sessions, conversations)]
  API --> RET[Dense retrieval + BM25]
  Q --> RET
  RET --> FUSE[Reciprocal-rank fusion]
  FUSE --> RERANK[Cross-encoder reranking]
  RERANK --> LLM[Gemini / Groq generation]
  LLM --> VERIFY[Claim extraction and evidence verification]
  VERIFY --> ABSTAIN[Abstention decision]
  ABSTAIN -->|Answer, citations, evidence, status| UI
```

Document upload is authenticated. The API stores uploaded PDF files and registry metadata locally, adds document chunks to Qdrant, and scopes document operations and retrieval selections to the current user. Conversation records are stored in the configured SQL database. Local file and database storage require a deployment plan that provides persistent storage and appropriate backups.

## Project structure

```text
.
├── app/
│   ├── api/             # Document, research, dashboard, and conversation endpoints
│   ├── auth/            # Registration, login, sessions, profile endpoints
│   ├── core/            # Configuration, registry, safe logging
│   ├── db/              # SQLAlchemy models and SQLite setup
│   ├── embeddings/      # Text embedding model
│   ├── generation/      # LLM adapters and RAG pipeline
│   ├── ingestion/       # PDF extraction, cleanup, and chunking
│   ├── retrieval/       # Dense, BM25, hybrid retrieval, reranking
│   └── verification/    # Claim extraction, verification, abstention
├── frontend/            # Next.js pages, components, and API client
├── tests/               # Backend tests
├── Scripts/             # Local startup, indexing, migration, and diagnostics
├── data/                # Local runtime data and sample PDF
├── .env.example         # Backend environment template
└── requirements.txt
```

## Installation and local setup

### Prerequisites

- Python 3.10 or newer (use a version supported by the installed ML packages).
- Node.js and npm.
- A Gemini API key for the configured default LLM provider. The repository also includes a Groq adapter; provider selection and configuration should be checked in `app/generation/llm_manager.py` before changing deployment settings.
- Model files may need to be downloaded the first time the embedding and reranking models are initialized.

### Clone and configure

```bash
git clone <your-repository-url>
cd Evidence-Grounded-Research-Assistant
```

Create a backend virtual environment and install the Python dependencies:

```bash
python -m venv .venv
```

Activate it in PowerShell and install requirements:

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

For macOS/Linux, activate with `source .venv/bin/activate` instead.

Create a local backend environment file from the template, then set a valid provider key and any deployment-specific values. Do not commit the resulting `.env` file:

```powershell
Copy-Item .env.example .env
```

Install frontend dependencies and create its local environment file:

```powershell
cd frontend
npm ci
Copy-Item .env.local.example .env.local
cd ..
```

For macOS/Linux, use `cp .env.example .env` and `cp frontend/.env.local.example frontend/.env.local`.

### Run backend and frontend

Run each service in its own terminal from the repository root (after activating `.venv` in the backend terminal):

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

```powershell
cd frontend
npm run dev
```

Open <http://localhost:3000>. The API health route is `GET http://127.0.0.1:8000/health`; FastAPI also provides its interactive API documentation at `/docs` while running.

### Windows launcher

`ResearchAI.bat` is a **local development launcher**. It expects the project at the path configured inside that batch file, an existing `.venv`, installed frontend dependencies, and free ports 8000 and 3000. It launches the backend and Next.js development server in separate PowerShell windows, waits for their health checks, and opens the frontend. Adjust the hard-coded project path if the repository is elsewhere. It is not a production deployment script.

## Environment variables

Backend values are loaded from `.env` by `python-dotenv`. `.env.example` contains safe placeholders. Frontend local configuration is documented in `frontend/.env.local.example`.

| Variable | Required | Purpose / default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Yes for default Gemini setup | Credential used by the Gemini integration. Keep it private. |
| `GEMINI_MODEL` | No | Gemini model name; code default is `gemini-4-hydrogen`. Confirm that this model is available to your account/provider configuration. |
| `GROQ_API_KEY` | Conditional | Credential for the Groq adapter when that provider is selected/configured. |
| `AUTH_DB_PATH` | No | SQLite database path; default `data/auth/auth.db`. |
| `SESSION_LIFETIME_SECONDS` | No | Session lifetime in seconds; default 604800 (7 days). |
| `SESSION_COOKIE_NAME` | No | Session cookie name; default `researchai_session`. |
| `SESSION_COOKIE_SECURE` | No | Set to `true` in HTTPS deployments so cookies use the Secure attribute; default `false` for local development. |
| `SESSION_COOKIE_SAMESITE` | No | Cookie `SameSite` value; default `lax`. |
| `FRONTEND_ORIGIN` | No | Expected frontend origin for origin/CSRF checks; default `http://localhost:3000`. Set to the deployed frontend origin. |
| `NEXT_PUBLIC_API_BASE_URL` | No | Frontend backend origin used by the Next.js rewrite; example `http://localhost:8000`. |
| `BACKEND_ORIGIN` | No | Optional Next.js rewrite destination; when set, it takes precedence over `NEXT_PUBLIC_API_BASE_URL`. Defaults to localhost:8000 if neither is set. |

Example local values (replace credentials locally; do not put real values in this README):

```dotenv
GEMINI_API_KEY=your_gemini_api_key_here
GROQ_API_KEY=your_groq_api_key_here
AUTH_DB_PATH=data/auth/auth.db
SESSION_LIFETIME_SECONDS=604800
SESSION_COOKIE_NAME=researchai_session
SESSION_COOKIE_SECURE=false
SESSION_COOKIE_SAMESITE=lax
FRONTEND_ORIGIN=http://localhost:3000
```

## API overview

All routes below are implemented by the FastAPI application. Most document, research, dashboard, conversation, and profile routes require an authenticated session.

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/api/auth/register` | Register an account |
| `POST` | `/api/auth/login` | Authenticate and set a session cookie |
| `POST` | `/api/auth/logout` | Revoke the current session and clear its cookie |
| `GET` | `/api/auth/me` | Get the current profile |
| `PATCH` | `/api/auth/me` | Update profile details |
| `POST` | `/api/auth/me/photo` | Upload a profile photo |
| `GET` | `/api/auth/me/photo` | Retrieve the current user's profile photo |
| `DELETE` | `/api/auth/me/photo` | Delete the current user's profile photo |
| `POST` | `/api/documents/upload` | Upload and ingest a PDF |
| `GET` | `/api/documents` | List accessible documents |
| `GET` | `/api/documents/{document_id}` | Get document details |
| `DELETE` | `/api/documents/{document_id}` | Delete an accessible document |
| `POST` | `/api/ask` | Ask a research question, optionally scoped to selected document IDs |
| `GET` | `/api/dashboard/stats` | Get dashboard statistics |
| `GET` | `/api/conversations` | List conversations |
| `POST` | `/api/conversations` | Create a conversation |
| `GET` | `/api/conversations/{conversation_id}` | Read a conversation and its messages |
| `PATCH` | `/api/conversations/{conversation_id}` | Rename or pin/unpin a conversation |
| `DELETE` | `/api/conversations/{conversation_id}` | Delete a conversation |

Request and response schemas are defined in `app/api/schemas.py` and `app/auth/schemas.py`; the OpenAPI schema at `/docs` is the best source for exact payloads on a running instance.

## How to use

1. Register and log in.
2. Upload one or more research PDFs from the Documents area.
3. Ask a question in Research. Optionally select documents to constrain the search.
4. Review the answer status, citations, page references, retrieved evidence, and claim verification results.
5. Revisit, rename, pin, or delete conversations from conversation history; manage documents and profile settings in their respective pages.

## Testing and checks

Run backend tests from the repository root with the project virtual environment active:

```powershell
python -m pytest
```

Run frontend checks from `frontend/`:

```bash
npm run lint
npx tsc --noEmit
npm run build
```

The backend tests cover API behavior, authentication, data isolation, document selection and deletion, retrieval, Qdrant persistence, claim verification, and related pipeline behavior. The presence of tests does not imply that every feature has been exhaustively tested. Run the commands in your environment to verify the current checkout; no test result is claimed here.

## Security and privacy

- Passwords are hashed with Argon2. Session tokens are generated securely, stored as hashes in the database, and delivered in HttpOnly cookies.
- Authenticated routes scope document and conversation operations to the current user; the code includes user-isolation tests.
- Origin validation is applied to authentication/profile state-changing requests. Configure `FRONTEND_ORIGIN` correctly for your deployment.
- Keep provider keys in environment variables or your hosting provider's secret store. Never commit `.env`, `.env.local`, API credentials, user databases, uploaded documents, document registries, or local Qdrant data.
- The default auth database, uploaded PDFs, registry, and Qdrant are local filesystem storage. Confirm persistent disk behavior, backups, access controls, and data retention before deploying. The repository does not itself establish a managed production database or object-storage setup.
- In production, use HTTPS and set `SESSION_COOKIE_SECURE=true`; ensure the frontend origin and backend rewrite target match the deployed services.

## Current limitations

- The implementation uses local SQLite and local Qdrant/file storage by default; deployment durability depends on the hosting configuration.
- Embedding and reranking models run locally and may require CPU/memory resources and an initial model download.
- Generated text and automated claim verification can be wrong or incomplete. Citations and verification output should be reviewed against the underlying documents.
- A PDF without extractable text may not produce useful searchable content; this codebase does not document an OCR pipeline.
- Provider availability, model names, rate limits, and credentials depend on external services and account configuration.

## Future improvements

Possible future work (not currently claimed as implemented): configurable managed storage, background ingestion for large libraries, OCR for scanned PDFs, and broader deployment/operational monitoring.

## Author and acknowledgements

**Author:** Add author or maintainer details here.

ResearchAI uses open-source libraries listed in `requirements.txt` and `frontend/package.json`. See those manifests and their upstream licenses for dependency acknowledgements.
