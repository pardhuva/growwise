# Deployment

How to run Growwise on one Linux server. **It has not been deployed yet**, because that needs a hosting account and a domain.

## What has been tested

| Part | Tested |
|---|---|
| Server with production settings, login and the full workflow | Yes, in a real browser on Windows |
| Backup and restore | Yes. All tables were identical after a restore on PostgreSQL 19 |
| Dockerfile and `deploy/compose.yml` | Yes, by GitHub Actions on 2026-12-16: it built them, ran the browser test against them and restored a backup. Docker is not installed on the development computer, so later changes are tested there on their next push |
| HTTPS and the public site | Not yet |

## How it fits together

```text
Visitor --HTTPS--> proxy on the server --> app (port 8000, this server only) --> PostgreSQL
                                                                                    |
                                                              daily backup files <--+
```

One container serves both the website and the API, under `/api`. The database is never reachable from outside.

## Before you open it to students

These are not done. The site should stay private until they are decided.

| Open item | Why it matters |
|---|---|
| **The answers to 150 questions are public.** They are in this repository and its history | Anyone can look them up, so a level would prove little. Deleting the file does not help, because the history keeps it |
| No password reset or email verification | A student who forgets the password loses the account, and anyone can register with another person's address. Both need an email service |
| No account deletion, data download or privacy notice | Students' results are personal data |
| No way to change a password or sign out everywhere | A student cannot react to a stolen password |
| Registration says when an email is taken | It shows who has an account. Fixing it needs email too |

**What to do about the answers.** Making the repository private stops new readers, but not copies already made. The lasting fix is to assess with questions that were never public:

1. Write new questions in a private file. See "Adding questions" in [SETUP](SETUP.md).
2. Once a skill has enough of them, list its public questions under `retired` in that file. Students keep their results, but no longer get those questions.

A student can always learn answers by taking assessments, for example with a second account. Retiring old questions now and then limits that.

## What you need to provide

1. **A server** with Docker and at least 1 GB of memory. The four agents need more: this setup contains no Ollama, so on a server they show facts and the plan, but no AI text. Running them there has not been tried.
2. **A domain name**, or an address from the host.
3. **HTTPS.** Either the host provides it, or you run a small proxy such as Caddy on the server. Login does not work over plain HTTP, because browsers hold back the secure cookie.
4. **A second place for backups**, outside the server.

## First deployment

On the server, in the project folder:

```bash
cp deploy/.env.example deploy/.env
```

Fill in both values in `deploy/.env`, then:

```bash
docker compose -f deploy/compose.yml up --build --detach
```

This starts PostgreSQL, updates the database, fills the catalog, and starts the app only if all of that worked. Check it:

```bash
curl http://127.0.0.1:8000/api/health/ready
```

Then point the HTTPS proxy at `127.0.0.1:8000`. The proxy must send `X-Forwarded-For`, because login limits are counted per visitor address.

## Updating

```bash
docker compose -f deploy/compose.yml exec backup sh /backup.sh
git pull
docker compose -f deploy/compose.yml up --build --detach
```

If a migration fails, the new version does not start. Read the reason with `docker compose -f deploy/compose.yml logs migrate`.

## Backups

The `backup` service saves the database every day to `deploy/backups`, or `BACKUP_PATH`, and keeps 14 days. A backup gets its final name only after it has been read back, and old ones are deleted only after a new one succeeds.

**Copy these files somewhere else as well.** Backups on the same server are lost with it. They contain students' data, so keep them private.

### Restoring

A restore always goes into a new database, so it cannot damage the current one:

```bash
docker compose -f deploy/compose.yml exec backup sh /restore.sh /backups/growwise-20261216T051700Z.dump growwise_restored
```

Check the result. To use it, change the database name at the end of `DATABASE_URL` and in `PGDATABASE` in `deploy/compose.yml`, and start again. Practise this once after the first deployment.

## Watching the service

- **Uptime:** have any uptime service call `https://your-domain/api/health/ready`. It fails when the app or the database is down. This needs an account with one.
- **Logs:** `docker compose -f deploy/compose.yml logs app` shows one JSON line per request. They hold no passwords, emails or request contents.
- **Errors:** students see a reference code. Search the logs for it to find the full error:

```bash
docker compose -f deploy/compose.yml logs app | grep 3f9c1a2b7d4e
```

Nothing sends you a message when an error happens. An error service can be added if reading logs stops being enough.

## Known limits

- Run **one** app process. Login limits are counted in its memory and start again after a restart.
- Logging out ends that login everywhere, including copies of its cookie. Other browsers stay signed in. Changing `JWT_SECRET_KEY` signs everyone out.
- A token from `POST /auth/login`, meant for scripts, cannot be cancelled. It lasts 30 minutes.
- Updating stops the site for a few seconds.

## Free demo deployment on Render + Neon PostgreSQL (without Ollama)

Use this setup **only for synthetic demo accounts and test data** while the open items above remain unresolved.

- **Database (Neon):** Create a free PostgreSQL database on [Neon](https://neon.tech) (do not use Render's free PostgreSQL, which expires after 30 days). Copy both the pooled connection string (`DATABASE_URL`) and the direct non-pooler connection string (`DIRECT_DATABASE_URL`, used for Alembic migrations). `backend/app/db/session.py` automatically normalizes `postgresql://` / `postgres://` URLs to `postgresql+psycopg://` while preserving `sslmode=require` and `pool_pre_ping=True`.
- **Web service (`render.yaml`):** Connect this repository in Render using the included [render.yaml](render.yaml) Blueprint (Free plan, Docker runtime, `healthCheckPath: /api/health/ready`). Render generates `JWT_SECRET_KEY` automatically; paste your Neon connection strings when prompted. `render.yaml` sets `TRUSTED_PROXY_IPS=""` and `CLIENT_IP_HEADER=""` so rate limiting uses the TCP peer IP, because Render does not publish an authoritative inbound load-balancer CIDR allowlist or edge header sanitization guarantee. Self-managed deployments ([deploy/compose.yml](deploy/compose.yml)) where you control the reverse proxy keep `TRUSTED_PROXY_IPS` enabled with right-to-left `X-Forwarded-For` extraction.
- **No Ollama / No paid LLM:** `render.yaml` sets `OLLAMA_EMBEDDING_MODEL=""` and runs without an Ollama container. Assessments, skill intelligence, readiness reports, and preparation plans work deterministically; AI-dependent panels degrade cleanly to unavailable/partial states without crashing.
- **512 MB RAM & cold-start notes:** Render's free instance enforces a 512 MB RAM ceiling and spins down after 15 minutes of inactivity (~1 minute cold start). Measured locally in production mode (`APP_ENV=production` serving `frontend/dist`, offline Ollama, single Uvicorn worker): ~85.6 MiB RSS at startup (141.6 MiB peak) and ~95.2 MiB RSS (150.3 MiB peak) after registration/Argon2 hashing, assessment grading, and offline agent requests. Memory stays safely under 512 MB only because Ollama is excluded and a single worker process is used.
