"""Member 5 — Platform: database migrations, room and lab booking, automatic deployment.

Everything Member 5 adds to the app lives in this folder. app/__init__.py calls
init_app(app) once to switch the folder on.
"""
import os
from flask import Blueprint

bp = Blueprint("member5_platform", __name__, template_folder="templates")


def init_app(app):
    # Automatic deployment is OFF unless the server sets DEPLOY_SECRET (see deploy.py).
    app.config.setdefault("DEPLOY_SECRET", os.environ.get("DEPLOY_SECRET", ""))
    app.config.setdefault("DEPLOY_WSGI_FILE", os.environ.get("DEPLOY_WSGI_FILE", ""))
    app.config.setdefault("CSRF_EXEMPT_ENDPOINTS", set()).add("member5_platform.deploy")
    from . import migrations, booking, deploy  # noqa: F401  (tables, pages and commands)
    app.register_blueprint(bp)
    app.cli.add_command(migrations.db_upgrade_command)
    app.cli.add_command(migrations.db_status_command)
    app.cli.add_command(booking.seed_rooms_command)