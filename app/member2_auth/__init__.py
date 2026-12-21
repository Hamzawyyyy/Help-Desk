"""Member 2 — Authentication & Roles.

Everything Member 2 adds lives in this folder. app/__init__.py calls
init_app(app) once to switch the folder on.
"""
import os
from flask import Blueprint

bp = Blueprint("member2_auth", __name__, template_folder="templates")


def init_app(app):
    # Local demo only: write forgot-password links to the server log. OFF unless you set
    # the environment variable RESET_LINKS_IN_LOG=1 on your own computer. Never on the live site.
    app.config.setdefault("RESET_LINKS_IN_LOG", os.environ.get("RESET_LINKS_IN_LOG") == "1")
    from . import models, routes, support, profiles, accounts, teams  # noqa: F401  (tables and pages)
    app.register_blueprint(bp)
    from .commands import seed_demo, set_role, seed_campus
    app.cli.add_command(seed_demo)
    app.cli.add_command(set_role)
    app.cli.add_command(seed_campus)
    from .backup import db_backup_command, db_verify_backup_command
    app.cli.add_command(db_backup_command)
    app.cli.add_command(db_verify_backup_command)