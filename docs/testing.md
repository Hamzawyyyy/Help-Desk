# Testing, CI and local setup

Member 5 — Testing & CI/CD. This page explains how to set up the project,
run the tests, and what GitHub Actions checks on every push.

## 1. Set up the project (Windows, once)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m flask --app run init-db
python -m flask --app run seed-demo
python run.py
```

`seed-demo` asks for one password and creates four local demo accounts:
`admin@demo.test` (admin), `support@demo.test` (support), `user1@demo.test`
and `user2@demo.test` (users). Use them only in your own local database.

To give a real account a role without the Python shell:

```powershell
python -m flask --app run set-role someone@example.com support
```

After pulling changes, update your database with the migrations:

```powershell
python -m flask --app run db-status    # what is applied / pending
python -m flask --app run db-upgrade   # apply what is pending (safe to run again)
```

`db-upgrade` creates missing tables **and** can change existing tables (new
columns, indexes) without losing data, which `init-db` cannot do. To add a
migration, see the instructions at the top of `app/member5_platform/migrations.py`.

## 2. Run the tests

```powershell
python -m pytest                                   # everything
python -m pytest tests/member2_auth                 # one member's tests
python -m pytest --cov=app --cov-report=term-missing   # with a coverage report
```

Every test uses its own temporary SQLite database, so the tests never touch
your demo data.

## 3. Which tests cover which feature

Every member keeps their tests in their own folder inside `tests/`.

| Folder / file | Feature | Owner |
| --- | --- | --- |
| `tests/test_home.py`, `tests/test_auth.py` | Foundation, register, login, logout, CSRF | Foundation |
| `tests/test_tickets.py`, `tests/test_ticket_edit_assign.py` | Create, view, edit and assign tickets | Member 3 |
| `tests/member2_auth/` | Admin users page, role rules, demo-account commands | Member 2 |
| `tests/member4_workflow/` | Status rules, change history, comments | Member 4 |
| `tests/member1_frontend/` | Menu, layout, restyled pages, dashboard | Member 1 |
| `tests/member5_testing/` | All features together (Phase 1 and Phase 2 journeys), migrations, room booking and approval, deploy hook | Member 5 |
| `tests/test_workflow_http.py` | The demo over real HTTP | Integration |

## 4. Continuous integration

`.github/workflows/tests.yml` runs on every push and every pull request.
It installs the requirements and runs the whole suite with a coverage report
on Python 3.12 and 3.13, then builds a fresh database with the migrations,
runs them a second time (must say "Database is up to date.") and checks that
nothing is pending. A pull request is merged only when both checks are green.
A newer push to the same branch cancels the older run.

## 5. Continuous deployment

`.github/workflows/deploy.yml` starts when "Python Tests" finishes **successfully
for a push to main** (that is, after a pull request is merged). It sends a
signed request to the live site's `/ops/deploy` page, which runs
`git pull --ff-only`, the migrations, and touches the WSGI file so
PythonAnywhere reloads the app.

Setup (once, by the owner of the live site):

1. Make a long random secret: `python -c "import secrets; print(secrets.token_urlsafe(32))"`.
2. PythonAnywhere → Web → WSGI configuration file: add
   `os.environ["DEPLOY_SECRET"] = "<the secret>"` and
   `os.environ["DEPLOY_WSGI_FILE"] = "/var/www/<username>_pythonanywhere_com_wsgi.py"`
   next to SECRET_KEY, then Reload.
3. GitHub → Settings → Secrets and variables → Actions → New repository secret:
   `DEPLOY_URL` = `https://<username>.pythonanywhere.com/ops/deploy` and
   `DEPLOY_SECRET` = the same secret.

Without these secrets the workflow only prints a notice, and without
DEPLOY_SECRET on the server `/ops/deploy` does not exist (404). Never put the
secret in the code or in a commit.

## 6. Before opening a pull request

1. `git switch main` and `git pull origin main`, then update your branch.
2. Run `python -m pytest` and make sure everything passes.
3. Add or update tests for the feature you changed.
4. Open the pull request and wait for the green CI check and a review.