"""Member 2 - checks for the production server setup on Railway.

The live site is started by the custom start command in the Railway dashboard
(it exports the settings and runs gunicorn). These tests make sure the repository
supports that setup and never overrides it.
"""
from pathlib import Path

from flask import Flask

ROOT = Path(__file__).resolve().parents[2]


def requirement_lines():
    return [line.strip().lower() for line in (ROOT / "requirements.txt").read_text().splitlines()]


def test_gunicorn_is_installed_from_requirements():
    assert any(line.startswith("gunicorn") for line in requirement_lines())


def test_gunicorn_version_matches_production():
    line = next(line for line in requirement_lines() if line.startswith("gunicorn"))
    assert ">=23" in line and "<24" in line        # production runs gunicorn 23.0.0


def test_gunicorn_entry_point_builds_the_app_with_secure_cookies():
    # Railway runs: gunicorn 'app:create_app({"SESSION_COOKIE_SECURE": True})'
    from app import create_app
    app = create_app({"SESSION_COOKIE_SECURE": True})
    assert isinstance(app, Flask)
    assert app.config["SESSION_COOKIE_SECURE"] is True


def test_local_entry_point_is_a_flask_app():
    import run                                      # flask --app run ... and python run.py
    assert isinstance(run.app, Flask)


def test_no_file_overrides_the_railway_start_command():
    # railway.json, railway.toml or a Procfile would replace the dashboard start command
    # that exports SECRET_KEY, DATABASE_URL and ATTACHMENT_ROOT for the live site.
    for name in ("railway.json", "railway.toml", "Procfile", "nixpacks.toml"):
        assert not (ROOT / name).exists(), f"{name} would override the Railway start command"


def test_no_gunicorn_config_file_changes_production_settings():
    # gunicorn reads ./gunicorn.conf.py automatically, which would change the live settings.
    assert not (ROOT / "gunicorn.conf.py").exists()