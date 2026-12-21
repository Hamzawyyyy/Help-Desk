# Deployment and Backups – CampusHub

**Owner:** Jomana (Member 2), with Hamza (Member 3) who set up and runs the Railway service ·
**Related:** issue #78, SRS sections 2.4, 4.3 and 5.3

**Live application:** https://hearty-recreation-production-4329f668.up.railway.app/

## 1. Hosting choice

The course asks us to use the hosting resources of the GitHub Student Developer Pack.
We tried them first:

| Option | Result |
|---|---|
| Azure for Students (Student Pack) | Rejected: Microsoft does not recognise the `nu.edu.eg` e-mail domain ("Your email domain is not currently registered"), and the GitHub verification route was not offered |
| Heroku (Student Pack) | Needs a credit card, and its disk is erased on every restart, so the SQLite database and attachments would be lost |
| DigitalOcean | No longer part of the Student Pack |
| **Railway** | ✅ Chosen: deploys from GitHub, waits for CI, provides HTTPS and a **persistent volume** for SQLite and attachments |

## 2. How a change reaches the live site

```mermaid
flowchart LR
    Dev["Team member"] -->|"branch + pull request"| GH["GitHub repository"]
    GH -->|"every push and PR"| CI["GitHub Actions: Python Tests<br/>Python 3.12 and 3.13"]
    CI -->|"green check on main"| RW["Railway: Wait for CI"]
    RW -->|"build: pip install -r requirements.txt"| Start["Start command<br/>settings, migrations, seed data"]
    Start --> Gun["gunicorn<br/>1 worker, 2 threads"]
    Gun --> Vol[("Volume /data<br/>helpdesk.db, attachments/, .flask-secret")]
```

1. A member opens a pull request; **GitHub Actions** runs the whole test suite.
2. Hamza reviews and merges into `main`.
3. Railway sees the new commit on `main`, but because **Wait for CI** is on, it only
   deploys after the **Python Tests** check of that commit is green.
4. Railway builds the app (installs `requirements.txt`, which pins `gunicorn>=23,<24`)
   and runs the start command below.
5. If the new version fails to start, the previous version keeps running.

## 3. The start command

The service is started by a custom start command set in the Railway dashboard
(service → Settings → Deploy → Custom Start Command). It is kept there, not in the
repository, and nothing in the repository may override it: a test
(`tests/member2_auth/test_production_server.py`) fails if a `railway.json`,
`railway.toml`, `Procfile`, `nixpacks.toml` or `gunicorn.conf.py` is added.

```sh
set -eu
test "${RAILWAY_VOLUME_MOUNT_PATH:-}" = /data
umask 077

if [ ! -s /data/.flask-secret ]; then
    python -c 'import secrets; print(secrets.token_hex(32))' > /data/.flask-secret
fi

export SECRET_KEY="$(cat /data/.flask-secret)"
export DATABASE_URL=sqlite:////data/helpdesk.db
export ATTACHMENT_ROOT=/data/attachments

python -m flask --app run db-upgrade
python -m flask --app run seed-campus
python -m flask --app run seed-rooms
python -m flask --app run seed-request-types

exec gunicorn --workers 1 --threads 2 --bind "0.0.0.0:$PORT" 'app:create_app({"SESSION_COOKIE_SECURE": True})'
```

| Line | What it does |
|---|---|
| `set -eu` | Stop at the first failing command or undefined variable, so a broken deploy never starts half-configured |
| `test ... = /data` | Refuse to start unless the persistent volume is mounted at `/data` |
| `umask 077` | New files (the secret, the database, attachments) are readable only by the app |
| `if [ ! -s /data/.flask-secret ]` | Create a random 64-character secret key **once**, on the volume. It survives redeploys, so users stay logged in |
| `export SECRET_KEY=...` | Give that secret to Flask (it is never stored in GitHub) |
| `export DATABASE_URL=sqlite:////data/helpdesk.db` | The database lives on the volume (four slashes = absolute path) |
| `export ATTACHMENT_ROOT=/data/attachments` | Uploaded files live on the volume, outside the public `static` folder |
| `flask --app run db-upgrade` | Apply any new migrations (0001–0006); safe to run on every start |
| `seed-campus`, `seed-rooms`, `seed-request-types` | Add the default departments, rooms and request types if they are missing; admin changes are kept |
| `exec gunicorn ...` | Start the production server: 1 worker process with 2 threads (one writer process suits SQLite), listening on Railway's port, with **secure cookies** (sent only over HTTPS) |

## 4. Settings on the live site

| Setting | Value on Railway | Where it comes from |
|---|---|---|
| `SECRET_KEY` | Random 64 hex characters | `/data/.flask-secret`, created once by the start command |
| `DATABASE_URL` | `sqlite:////data/helpdesk.db` | Start command |
| `ATTACHMENT_ROOT` | `/data/attachments` | Start command |
| `SESSION_COOKIE_SECURE` | `True` | gunicorn app factory call |
| `RESET_LINKS_IN_LOG` | **Not set** (reset links are never written to logs) | – |
| `PORT`, `RAILWAY_VOLUME_MOUNT_PATH` | Set by Railway | Railway |

Demo accounts (admin, technician, student and staff) exist on the live site for the
discussion. Their password is shared privately in the team and is **never** written in
the repository.

## 5. Checking a deployment

After every deploy, in Railway → service → **Deployments → View logs**:

- the migrations line from `db-upgrade` (for example `No pending migrations` or the ids applied);
- gunicorn's `Booting worker` line;
- no Python traceback.

Then on the live site: the home page opens over **HTTPS**, the demo admin can log in,
and a test ticket can be created and opened.

## 6. Backups

All data is in the `/data` volume: `helpdesk.db` (accounts, tickets, bookings…),
`attachments/` (uploaded files) and `.flask-secret`.

### 6.1 Railway volume backups

Railway can back up the whole volume: service → **Backups** tab → **Create backup**
(manual), or choose a backup schedule. A backup is a snapshot of the whole volume, so the
database, attachments and secret are captured together. Availability depends on the Railway plan. The service's Backups tab currently requires a Pro upgrade to create native backups or schedules. The team can instead use the verified database backup command below and retain a private off-volume copy.

### 6.2 Verified database backup (`db-backup`)

The app has its own backup command (Member 2, `app/member2_auth/backup.py`):

```sh
flask --app run db-backup               # backup into backups/ next to the database
flask --app run db-backup --keep 14     # keep the newest 14 backups (default 7)
flask --app run db-verify-backup FILE   # check any backup file, e.g. a downloaded copy
```

It copies the database with SQLite's **online backup API** (safe while the site is
running), opens the copy read-only, runs `PRAGMA integrity_check`, prints the number of
accounts, tickets and bookings, and deletes the oldest backups beyond `--keep`.
It is covered by `tests/member2_auth/test_backup.py`.

**On the live site, using Railway → service → Console** (working directory `/app`):

```sh
cd /app && umask 077 && test -f /data/helpdesk.db && DATABASE_URL=sqlite:////data/helpdesk.db ATTACHMENT_ROOT=/data/attachments /app/.venv/bin/python -m flask --app run db-backup
```

The resulting file is on the same persistent volume. This verifies a consistent database copy, not protection against loss of the entire volume. Download a private copy using the authenticated Railway Files panel or CLI for independent storage. Avoid exporting the user database into GitHub or other public/shared locations.

**Using the Railway CLI** (`railway login` and `railway link`):

```sh
# 1. Make a verified backup inside the running container (written to /data/backups/)
railway ssh -s <service> -- sh -c 'cd /app && umask 077 && test -f /data/helpdesk.db && DATABASE_URL=sqlite:////data/helpdesk.db ATTACHMENT_ROOT=/data/attachments /app/.venv/bin/python -m flask --app run db-backup'

# 2. Download it (volume paths start at the mount point, so /backups/... = /data/backups/...)
railway volume files list /backups
railway volume files download /backups/helpdesk-YYYYMMDD-HHMMSS.db ./helpdesk-backup.db

# 3. Check the downloaded copy on your own computer
python -m flask --app run db-verify-backup helpdesk-backup.db
```

If the container says it cannot find `run`, start the command with `cd /app && `
(the project folder inside the container; check it once with `railway ssh -s <service> -- pwd`).

To back up the attachments too:

```sh
railway ssh -s <service> -- sh -c 'umask 077; tar -czf /data/backups/attachments-$(date -u +%Y%m%d-%H%M%S).tar.gz -C /data attachments'
railway volume files download /backups/attachments-YYYYMMDD-HHMMSS.tar.gz ./attachments.tar.gz
```

> Backups contain everyone's data (including password hashes): keep them private, never
> commit them to GitHub, and delete downloaded copies after use.

### 6.3 Restoring

1. Plan a maintenance window; make verified backups of the current database and attachments before making any changes.
2. Stage the backup in a separate private location. Verify it with `db-verify-backup` and test restoring into a disposable database first.
3. Stop all application processes that can write to SQLite before replacing a live database. Never move or overwrite the database underneath a running Gunicorn worker. Preserve a rollback copy and handle any SQLite journal/WAL files using SQLite's documented recovery procedures.
4. Restore the matching attachment snapshot and database while the service is stopped, then start the service with the normal Railway command so migrations run.
5. Verify login, tickets, bookings and attachment access. No live restore is performed merely to verify a backup.

### 6.4 Backup verification record

| Date | Done by | Backup | Integrity check | Rows (user / ticket / booking) | Restore tested |
|---|---|---|---|---|---|
| 2026-12-21 22:04 UTC (Dec 22 Cairo) | Hamza | `/data/backups/predeploy-20261221-220434.db` (SQLite online backup) | `ok` | 4 / 2 / 0 | Not performed on production |
| 2026-12-21 22:37 UTC (Dec 22 Cairo) | Hamza | `/data/backups/helpdesk-20261221-223720.db` (Flask `db-backup`; off-volume copy verified) | `ok` on Railway and downloaded copy | 4 / 2 / 0 | Not performed |

The first record is a live pre-deployment backup made directly with SQLite's online backup API, before the new Flask command was deployed. The matching attachment archive `/data/backups/attachments-20261221-220540.tar.gz` passed `gzip -t` and contained 2 archive members. Both original copies are on the Railway volume. The second database backup was downloaded to a local PC and independently checked read-only using Python's SQLite module (`PRAGMA integrity_check` and matching row counts). No restore or off-volume attachment verification was performed.

Fill in one row each time a backup is made and verified.

## 7. Troubleshooting

| Problem | Likely cause and fix |
|---|---|
| Deploy does not start, log shows `test` failed | The volume is not mounted at `/data`: check service → Settings → Volumes |
| Everyone was logged out after a deploy | `/data/.flask-secret` was deleted or the volume changed |
| Attachments disappear after a deploy | `ATTACHMENT_ROOT` does not point inside `/data` |
| "Internal Server Error" after a merge | Open the deploy logs; a failed migration stops the start command (`set -eu`) and Railway keeps the previous version |
| Deploy waits forever | The Python Tests check on `main` is red or still running (Wait for CI) |