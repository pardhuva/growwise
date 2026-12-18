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

**6. Install the AI models**, for the agents. Install Ollama from https://ollama.com, then download the language model (about 1 GB) and the one that finds the tutor's notes (45 MB):

```powershell
ollama pull qwen2.5:1.5b
ollama pull all-minilm
```

Ollama for Windows starts by itself. `ollama list` shows the installed models. Without the first one, the agents show only facts and the plan, and say that the model is not running. Without the second one, notes are found by shared words.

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
cd backend; .\.venv\Scripts\python -m pytest -q
```

```powershell
cd frontend; npm run lint; npm test; npm run build
```

The backend tests use SQLite in memory. They never use `DATABASE_URL` or the address in `.env`. The 6 tests that need real row locks are skipped, and GitHub Actions runs them on PostgreSQL.

### PostgreSQL tests

These write to the database, so they need their own database and a login that can open nothing else. Another password is not enough: by default, PostgreSQL lets every login connect to every database. Set this up once, **in this order**, so that the login never has more access than it should.

**1. Back up the connection rules and add five.** Paste this as one block. It changes nothing if the rules or the backup already exist. Change the paths if yours are different. If you add the rules by hand instead, copy the file to the backup path first, because undoing this needs it.

```powershell
& {
  $ErrorActionPreference = 'Stop'
  $file = 'C:\Program Files\PostgreSQL\19\data\pg_hba.conf'
  $backup = "$HOME\pg_hba-before-growwise_test.conf"
  $text = [IO.File]::ReadAllText($file)
  $first = 'local   all             all  '
  if ((Test-Path $backup) -or $text.Contains('growwise_test') -or ($text -split $first).Count -ne 2) { throw 'Stopped: nothing was changed.' }
  Copy-Item $file $backup
  $rules = @(
    '# Growwise tests: this login may open only its own database.'
    'local   growwise_test   growwise_test                           scram-sha-256'
    'host    growwise_test   growwise_test   127.0.0.1/32            scram-sha-256'
    'host    growwise_test   growwise_test   ::1/128                 scram-sha-256'
    'local   all             growwise_test                           reject'
    'host    all             growwise_test   all                     reject'
    ''
  ) -join "`r`n"
  [IO.File]::WriteAllText($file, $text.Replace($first, "$rules`r`n$first"))
  'Rules added.'
}
```

PostgreSQL uses the first rule that matches, so these must stay above the others. They name only `growwise_test`, so no other login is affected.

**2. Check the file before PostgreSQL uses it.** The five rules must come first, and `error` must be empty in every row. If it is not, do not continue: restore the backup.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -X -U postgres -d postgres -c "SELECT line_number, type, database, user_name, address, auth_method, error FROM pg_hba_file_rules ORDER BY line_number;"
```

**3. Load the rules.** It must show `t`.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -X -U postgres -d postgres -c "SELECT pg_reload_conf();"
```

**4. Remove the default access to `growwise`.** This changes a permission, not data, and is a second lock that the tests check themselves. The owner and administrators such as `postgres` can still connect. Any other login that you use for `growwise` would need its own `GRANT CONNECT`.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -X -U postgres -d postgres -c "REVOKE CONNECT ON DATABASE growwise FROM PUBLIC;"
```

**5. Create the login.** The first password it asks for, twice, is the new one. Use only letters and digits, because it becomes part of an address.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\createuser.exe" -U postgres --no-superuser --no-createdb --no-createrole -P growwise_test
```

**6. Create the database.**

```powershell
& "C:\Program Files\PostgreSQL\19\bin\createdb.exe" -U postgres -O growwise_test growwise_test
```

**7. Check the result.**

Permissions: `growwise` must show `f`, and `growwise_test` must show `t`. Others can show `t`, because this does not include the rules from step 1.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -X -U postgres -d postgres -c "SELECT datname, has_database_privilege('growwise_test', oid, 'CONNECT') AS can_connect FROM pg_database ORDER BY datname;"
```

Denied: this tries every other database as `growwise_test`. Every line must say `pg_hba.conf rejects connection`. It asks for the `postgres` password once, to list the databases, and sends none for `growwise_test`, so it cannot get in even if a rule is wrong. `no password supplied` means that a rule is not working.

```powershell
$psql = "C:\Program Files\PostgreSQL\19\bin\psql.exe"; $names = & $psql -X -A -t -U postgres -d postgres -c "SELECT datname FROM pg_database WHERE datallowconn AND datname <> 'growwise_test' ORDER BY datname;"; foreach ($address in '127.0.0.1', '::1') { foreach ($name in $names) { & $psql -X -w -h $address -U growwise_test -d $name -c "SELECT 1" } }
```

Allowed: this asks for the new password and must show `growwise_test`.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -X -h localhost -U growwise_test -d growwise_test -c "SELECT current_database();"
```

**Run all tests**, including the 6. They create the tables themselves.

```powershell
cd backend; $env:TEST_DATABASE_URL = "postgresql+psycopg://growwise_test:your_test_password@localhost:5432/growwise_test"; .\.venv\Scripts\python -m pytest -q; Remove-Item Env:TEST_DATABASE_URL
```

No test runs if the address is not on this computer, if the database name does not end in `_test`, or if it is the one in `.env`. The PostgreSQL tests also stop if the login has permission to connect to the database in `.env`, or to another one whose name starts with `growwise` and does not end in `_test`, such as a restored backup. They cannot see the rules in `pg_hba.conf`, so repeat step 7 after changing or upgrading PostgreSQL. A new version needs step 1 again, and a recreated `growwise` needs step 4 again.

**To undo all of this**, remove the login before its rules. `dropdb` deletes the test database for good.

```powershell
& "C:\Program Files\PostgreSQL\19\bin\dropdb.exe" -U postgres -i growwise_test
```

```powershell
& "C:\Program Files\PostgreSQL\19\bin\dropuser.exe" -U postgres -i growwise_test
```

Put the old rules back. This replaces the whole file, so if you have changed anything else in it since, or the backup is missing, delete the five rules and their comment by hand instead.

```powershell
Copy-Item "$HOME\pg_hba-before-growwise_test.conf" 'C:\Program Files\PostgreSQL\19\data\pg_hba.conf'
```

Repeat step 3, then give back the default access:

```powershell
& "C:\Program Files\PostgreSQL\19\bin\psql.exe" -X -U postgres -d postgres -c "GRANT CONNECT ON DATABASE growwise TO PUBLIC;"
```

### Browser test

This drives a real browser through the main workflow. It creates accounts, so use the **separate** database from above, after running the PostgreSQL tests once. It does not start without `E2E_BASE_URL`. Build the website and start the server as it runs in production:

```powershell
cd frontend; npm run build
```

```powershell
cd backend; $env:DATABASE_URL = "postgresql+psycopg://growwise_test:your_test_password@localhost:5432/growwise_test"; .\.venv\Scripts\python -m uvicorn app.server:server --port 8200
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
| `TRUSTED_PROXY_IPS` | empty | Comma-separated proxy IPs/CIDRs trusted to forward client IPs (never `*`) |
| `CLIENT_IP_HEADER` | empty | Optional edge-verified single-IP header name (e.g. `True-Client-IP` on Render) |
| `REQUIREMENT_SUGGESTIONS` | `off` | `rules` or `rules_and_ai` tries out suggested requirements. Both are below the quality bar, so `production` refuses to start unless this is `off` |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | |
| `OLLAMA_MODEL` | `qwen2.5:1.5b` | |
| `OLLAMA_EMBEDDING_MODEL` | `all-minilm` | Finds the tutor's notes by meaning (45 MB). Empty or not installed: by shared words |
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
