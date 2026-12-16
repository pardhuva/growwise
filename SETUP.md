# Setup

For Windows with PowerShell. You need Python 3.11, Node.js 22 and PostgreSQL. Ollama is optional, as no student feature uses it yet.

## First time

**1. Create the database.**

```powershell
& "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -U postgres growwise
```

**2. Install the backend**, starting in the project folder.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

**3. Edit `backend\.env`.** Set the password in `DATABASE_URL`, and a random `JWT_SECRET_KEY`, which you can make with:

```powershell
.\.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Never commit `.env`. Git already ignores it.

**4. Create the tables and fill the catalog.**

```powershell
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.db.seed_assessment_catalog
```

**5. Install the frontend.**

```powershell
cd ..\frontend
npm ci
```

## Running

Use two terminals.

```powershell
cd backend; .\.venv\Scripts\python -m uvicorn app.main:app --reload
```

```powershell
cd frontend; npm run dev
```

Open http://localhost:5173. The API is at http://127.0.0.1:8000, with its documentation at `/docs`.

## After getting new code

```powershell
cd backend
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m alembic upgrade head
.\.venv\Scripts\python -m app.db.seed_assessment_catalog
```

The seed command only adds what is missing. It never changes students' data. Back up first if the data matters:

```powershell
& "C:\Program Files\PostgreSQL\19\bin\pg_dump.exe" -U postgres -Fc -f growwise-backup.dump growwise
```

## Tests

```powershell
cd backend; $env:DATABASE_URL = "sqlite://"; .\.venv\Scripts\python -m pytest -q; Remove-Item Env:DATABASE_URL
```

```powershell
cd frontend; npm run lint; npm test; npm run build
```

With `sqlite://`, the tests that need real row locks are skipped. GitHub Actions runs them on PostgreSQL. To run them yourself, point `DATABASE_URL` at a **separate** database that has been migrated and seeded. Do not use your own one, because those tests write to it.

## Settings

Backend settings are read from the environment or `backend/.env`.

| Setting | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | none, required | Database address |
| `JWT_SECRET_KEY` | none, required | Signs login tokens. Changing it signs everyone out |
| `JWT_ALGORITHM` | `HS256` | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | How long a login lasts |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | |
| `OLLAMA_MODEL` | `qwen2.5:1.5b` | |
| `OLLAMA_TIMEOUT_SECONDS` | `60` | |
| `OLLAMA_MAX_TOKENS` | `400` | Longest answer |
| `OLLAMA_TEMPERATURE` | `0.3` | |
| `OLLAMA_MAX_CONTEXT_MESSAGES` | `8` | |
| `LLM_PROVIDER` | `ollama` | Or `openai_compatible` |
| `LLM_ALLOW_FALLBACK_TO_OLLAMA` | `false` | Use the local model when the external one is down |
| `LLM_MAX_CONCURRENT_LOCAL_REQUESTS` | `1` | |
| `LLM_CONCURRENCY_TIMEOUT_SECONDS` | `5` | How long to wait for a turn |
| `OPENAI_COMPAT_BASE_URL` | not set | External provider. Leave unset |
| `OPENAI_COMPAT_API_KEY` | not set | |
| `OPENAI_COMPAT_MODEL` | not set | |
| `OPENAI_COMPAT_TIMEOUT_SECONDS` | `30` | |

The frontend reads `VITE_API_BASE_URL` when it starts or builds. Without it, it uses `http://127.0.0.1:8000`.

## Common problems

| Problem | Likely cause |
|---|---|
| `JWT_SECRET_KEY is not configured` | No `backend\.env`, or the command was not run from `backend` |
| "Cannot connect" on every page | The backend is not running, or the page is not open at `localhost:5173`, the only address it accepts |
| `relation ... does not exist` | Run the migrations |
| Assessments say no questions are available | Run the seed command |
| Signed out while working | Logins last 30 minutes. This will be improved in Phase 6 |
