"""Member 5 — Platform: database migrations (and, later, room booking and deployment).

Everything Member 5 adds to the app lives in this folder. app/__init__.py calls
init_app(app) once to switch the folder on.
"""
from flask import Blueprint

bp = Blueprint("member5_platform", __name__, template_folder="templates")


def init_app(app):
    from . import migrations  # noqa: F401  (tables and commands)
    app.register_blueprint(bp)
    app.cli.add_command(migrations.db_upgrade_command)
    app.cli.add_command(migrations.db_status_command)