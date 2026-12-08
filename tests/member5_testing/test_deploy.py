"""Member 5 — tests for the automatic deployment hook."""
import json
import os
import subprocess
import time
import pytest
from app import create_app, db
from app.member5_platform import deploy as deploy_module
from app.member5_platform.deploy import sign

SECRET = "test-deploy-secret"


@pytest.fixture
def deploy_app(tmp_path, monkeypatch):
    wsgi = tmp_path / "site_wsgi.py"
    wsgi.write_text("# wsgi")
    os.utime(wsgi, (1, 1))
    application = create_app({"TESTING": True, "SECRET_KEY": "x", "DEPLOY_SECRET": SECRET,
                              "DEPLOY_WSGI_FILE": str(wsgi),
                              "SQLALCHEMY_DATABASE_URI": "sqlite:///" + str(tmp_path / "deploy.db")})
    with application.app_context():
        db.create_all()
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs["cwd"]))
        return subprocess.CompletedProcess(args, 0, stdout="Updating abc..def\nFast-forward", stderr="")
    monkeypatch.setattr(deploy_module.subprocess, "run", fake_run)
    application.deploy_calls = calls
    application.wsgi_file = wsgi
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


def post(client, body=None, secret=SECRET, timestamp=None, signature=None):
    raw = json.dumps(body if body is not None else {"ref": "refs/heads/main", "sha": "abc123"}).encode()
    timestamp = str(int(time.time())) if timestamp is None else timestamp
    headers = {"X-Deploy-Timestamp": timestamp,
               "X-Deploy-Signature": signature if signature is not None else sign(secret, timestamp, raw)}
    return client.post("/ops/deploy", data=raw, headers=headers, content_type="application/json")


def test_signed_request_deploys(deploy_app):
    response = post(deploy_app.test_client())
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "deployed" and data["reloaded"] is True and "Fast-forward" in data["pulled"]
    assert deploy_app.deploy_calls[0][0] == ["git", "pull", "--ff-only"]
    assert deploy_app.deploy_calls[0][1] == os.path.dirname(deploy_app.root_path)
    assert os.path.getmtime(deploy_app.wsgi_file) > 1                    # touched → PythonAnywhere reloads


@pytest.mark.parametrize("kwargs", [
    {"secret": "wrong-secret"},
    {"signature": "sha256=" + "0" * 64},
    {"signature": ""},
    {"signature": "sha256=é"},
    {"age": 600},                                       # too old: a replayed request
    {"age": -600},                                      # from the future
    {"timestamp": "abc"},
    {"timestamp": "١٢٣"},
])
def test_bad_signatures_are_refused(deploy_app, kwargs):
    kwargs = dict(kwargs)
    if "age" in kwargs:                                 # work out the time when the test runs, not when it is collected
        kwargs["timestamp"] = str(int(time.time()) - kwargs.pop("age"))
    assert post(deploy_app.test_client(), **kwargs).status_code == 403
    assert deploy_app.deploy_calls == []


def test_other_branches_are_ignored(deploy_app):
    response = post(deploy_app.test_client(), {"ref": "refs/heads/feature/x"})
    assert response.status_code == 202 and response.get_json()["status"] == "ignored"
    assert deploy_app.deploy_calls == []


def test_failed_pull_stops_the_deploy(deploy_app, monkeypatch):
    monkeypatch.setattr(deploy_module.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(
        args, 1, stdout="", stderr="fatal: Not possible to fast-forward"))
    response = post(deploy_app.test_client())
    assert response.status_code == 500 and response.get_json()["step"] == "git pull"
    assert os.path.getmtime(deploy_app.wsgi_file) == 1                   # not reloaded


def test_deploy_runs_migrations(deploy_app):
    data = post(deploy_app.test_client()).get_json()
    assert "0001_baseline" in data["migrations"]
    assert post(deploy_app.test_client()).get_json()["migrations"] == []


def test_hook_is_off_without_a_secret(client):
    assert post(client).status_code == 404


def test_hook_needs_no_csrf_token_but_other_posts_still_do(deploy_app):
    client = deploy_app.test_client()
    assert post(client).status_code == 200
    assert client.post("/auth/logout").status_code == 400                # CSRF still protects normal forms


def test_workflows_exist_and_use_the_secret():
    root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    with open(os.path.join(root, ".github", "workflows", "deploy.yml"), encoding="utf-8") as file:
        deploy_yml = file.read()
    assert "workflow_run" in deploy_yml and "secrets.DEPLOY_SECRET" in deploy_yml
    assert "X-Deploy-Signature" in deploy_yml and "conclusion == 'success'" in deploy_yml
    with open(os.path.join(root, ".github", "workflows", "tests.yml"), encoding="utf-8") as file:
        assert "db-upgrade" in file.read()