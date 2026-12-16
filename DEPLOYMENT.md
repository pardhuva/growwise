# Deployment

How to run Growwise on one Linux server. **It has not been deployed yet**, because that needs a hosting account and a domain.

## What has been tested

| Part | Tested |
|---|---|
| Server with production settings, login and the full workflow | Yes, in a real browser on Windows |
| Backup and restore | Yes. All 22 tables were identical after a restore on PostgreSQL 19 |
| Dockerfile and `deploy/compose.yml` | **Not yet.** Docker is not installed on the development computer. GitHub Actions builds and tests them on the next push |
| HTTPS and the public site | Not yet |

## How it fits together

```text
Visitor --HTTPS--> proxy on the server --> app (port 8000, this server only) --> PostgreSQL
                                                                                    |
                                                              daily backup files <--+
```

One container serves both the website and the API, under `/api`. The database is never reachable from outside.

## What you need to provide

1. **A server** with Docker and at least 1 GB of memory. AI features are off, so no more is needed.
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
- Logging out removes the cookie from the browser. A copied cookie would keep working until it expires. Changing `JWT_SECRET_KEY` signs everyone out.
- There is no password reset or email verification yet. Both need an email service.
- Updating stops the site for a few seconds.
