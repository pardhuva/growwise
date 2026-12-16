# Setup

For Windows with PowerShell. You need Python 3.11, Node.js 22 and PostgreSQL. The four agents also need Ollama. Everything else works without it.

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

**6. Install the AI model**, for the agents. Install Ollama from https://ollama.com, then download the model (about 1 GB):

```powershell
ollama pull qwen2.5:1.5b
```

Ollama for Windows starts by itself. `ollama list` shows the installed models. Without it, the agents show only facts and the plan, and say that the model is not running.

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

## Adding questions

Questions in this repository are public, and so are their answers. Keep new ones in the folder `private-questions`, which Git ignores. **It exists only on your computer, so back it up yourself.**

1. Write questions in a JSON file there. Each has the status `needs_review`.
2. Read each one: is the answer right, is every other option wrong, and is the wording clear? Then set `status` to `approved` and `reviewed_by` to your name.
3. Back up the database, then add the approved ones:

```powershell
cd backend; .\.venv\Scripts\python -m app.db.import_questions ..\private-questions\batch-02.json
```

```json
{
  "questions": [
    {
      "status": "approved",
      "reviewed_by": "Your name",
      "skill": "docker",
      "topic": "docker-images",
      "difficulty": "beginner",
      "prompt": "...",
      "answer": "...",
      "wrong": ["...", "...", "..."],
      "explanation": "..."
    }
  ],
  "retired": ["The exact wording of a question students should no longer get"]
}
```

- Without `wrong`, the student types the answer. `also_accepted` can then list other correct spellings.
- One mistake in the file means that nothing is saved. Running it again adds nothing twice.
- A question that is already saved never changes. To correct one, retire it and add a new one.
- The command then lists the skills that have fewer than 12 questions.

## Tests

```powershell
cd backend; $env:DATABASE_URL = "sqlite://"; .\.venv\Scripts\python -m pytest -q; Remove-Item Env:DATABASE_URL
```

```powershell
cd frontend; npm run lint; npm test; npm run build
```

With `sqlite://`, the tests that need real row locks are skipped. GitHub Actions runs them on PostgreSQL. To run them yourself, point `DATABASE_URL` at a **separate** database that has been migrated and seeded. Do not use your own one, because those tests write to it.

### Browser test

This drives a real browser through the main workflow. It creates accounts, so use a **separate** database. Build the website and start the server as it runs in production:

```powershell
cd frontend; npm run build
```

```powershell
cd backend; $env:DATABASE_URL = "postgresql+psycopg://postgres:your_password@localhost:5432/growwise_test"; .\.venv\Scripts\python -m uvicorn app.server:server --port 8200
```

Then, in a second terminal:

```powershell
cd frontend; $env:E2E_BASE_URL = "http://localhost:8200"; $env:E2E_BROWSER = "msedge"; npm run test:e2e
```

The test of the four agents needs a real model, so it is skipped unless Ollama is running and you set `$env:E2E_AGENTS = "1"`. It takes about 3 minutes.

**To try the agents yourself:** run the migrations, start Ollama, the backend and the frontend, add a job with requirements, then open **AI Workspace**.

The test of suggested requirements is skipped while they are off. To include it, keep Ollama running and also set `$env:REQUIREMENT_SUGGESTIONS = "rules_and_ai"` before starting the server.

## Settings

Backend settings are read from the environment or `backend/.env`.

| Setting | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | none, required | Database address |
| `JWT_SECRET_KEY` | none, required | Signs login tokens. Changing it signs everyone out |
| `JWT_ALGORITHM` | `HS256` | |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` | How long a token for scripts and `/docs` lasts |
| `APP_ENV` | `development` | `production` requires HTTPS cookies and a strong secret, and hides `/docs` |
| `SESSION_IDLE_MINUTES` | `480` | The website signs out after this long without use |
| `SESSION_MAX_HOURS` | `168` | And after this long in any case |
| `FRONTEND_DIST` | `../frontend/dist` | Folder with the built website, for `app.server` |
| `REQUIREMENT_SUGGESTIONS` | `off` | `rules` or `rules_and_ai` tries out suggested requirements. Both are below the quality bar, so `production` refuses to start unless this is `off` |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | |
| `OLLAMA_MODEL` | `qwen2.5:1.5b` | |
| `OLLAMA_TIMEOUT_SECONDS` | `60` | |
| `OLLAMA_MAX_TOKENS` | `400` | Longest answer |
| `OLLAMA_TEMPERATURE` | `0.3` | |
| `OLLAMA_CONTEXT_TOKENS` | `8192` | Room for the question and answer together. More needs more memory |
| `OLLAMA_MAX_CONTEXT_MESSAGES` | `8` | |
| `LLM_PROVIDER` | `ollama` | Or `openai_compatible` |
| `LLM_ALLOW_FALLBACK_TO_OLLAMA` | `false` | Use the local model when the external one is down |
| `LLM_MAX_CONCURRENT_LOCAL_REQUESTS` | `1` | |
| `LLM_CONCURRENCY_TIMEOUT_SECONDS` | `5` | How long to wait for a turn |
| `OPENAI_COMPAT_BASE_URL` | not set | External provider. Leave unset |
| `OPENAI_COMPAT_API_KEY` | not set | |
| `OPENAI_COMPAT_MODEL` | not set | |
| `OPENAI_COMPAT_TIMEOUT_SECONDS` | `30` | |
| `OPENAI_COMPAT_SUPPORTS_JSON_SCHEMA` | `false` | Turn on if the service accepts a JSON Schema |

The frontend calls `/api` on its own address. In development, Vite passes those calls to `http://127.0.0.1:8000`. Set `GROWWISE_API_URL` before `npm run dev` to use another address.

## Common problems

| Problem | Likely cause |
|---|---|
| `JWT_SECRET_KEY is not configured` | No `backend\.env`, or the command was not run from `backend` |
| Login fails with "Something went wrong" | The backend is not running |
| `relation ... does not exist` | Run the migrations |
| Assessments say no questions are available | Run the seed command |
| Logged out after an update | Expected once after `e5a9c2d7f3b1`. If login itself fails, run the migrations |
| "Too many attempts" | Ten wrong passwords in 15 minutes. Wait, or restart the backend |
