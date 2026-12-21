"""Member 2 - checks for the production (Railway) server settings."""
import json
import runpy
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import create_engine, inspect

import config

ROOT = Path(__file__).resolve().parents[2]


def load_settings(monkeypatch, **env):
    for name in ("PORT", "WEB_CONCURRENCY"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return runpy.run_path(str(ROOT / "gunicorn.conf.py"))


def test_gunicorn_is_a_requirement():
    lines = (ROOT / "requirements.txt").read_text().lower().splitlines()
    assert any(line.startswith("gunicorn") for line in lines)


def test_railway_starts_gunicorn_not_the_debug_server():
    railway = json.loads((ROOT / "railway.json").read_text())
    assert railway["deploy"]["startCommand"] == "gunicorn run:app"
    assert "run.py" not in railway["deploy"]["startCommand"]
    assert railway["deploy"]["healthcheckPath"] == "/"


def test_procfile_uses_the_same_start_command():
    assert (ROOT / "Procfile").read_text().strip() == "web: gunicorn run:app"


def test_server_listens_on_the_port_railway_gives(monkeypatch):
    settings = load_settings(monkeypatch, PORT="5123", WEB_CONCURRENCY="3")
    assert settings["bind"] == "0.0.0.0:5123"
    assert settings["workers"] == 3


def test_server_has_safe_defaults_without_variables(monkeypatch):
    settings = load_settings(monkeypatch)
    assert settings["bind"] == "0.0.0.0:8000"
    assert settings["workers"] == 2
    assert settings["timeout"] >= 60


def test_startup_applies_migrations_to_a_new_database(monkeypatch, tmp_path):
    database = tmp_path / "live.db"
    # On Railway, DATABASE_URL is read when the app starts; here the settings
    # are already loaded, so point them at a temporary database instead.
    monkeypatch.setattr(config.Config, "SQLALCHEMY_DATABASE_URI", "sqlite:///" + str(database))
    settings = load_settings(monkeypatch)
    messages = []
    server = SimpleNamespace(log=SimpleNamespace(info=lambda text, *args: messages.append(text % args)))

    settings["on_starting"](server)
    settings["on_starting"](server)            # a second start must be safe

    tables = inspect(create_engine("sqlite:///" + str(database))).get_table_names()
    assert {"user", "ticket", "schema_migration"} <= set(tables)
    assert "0006_ticket_request_type" in messages[0]
    assert messages[1].endswith("none (up to date)")