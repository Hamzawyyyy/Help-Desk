"""Member 5 — Platform: database migrations, room and lab booking (and, later, deployment).

Everything Member 5 adds to the app lives in this folder. app/__init__.py calls
init_app(app) once to switch the folder on.
"""
from flask import Blueprint

bp = Blueprint("member5_platform", __name__, template_folder="templates")


def init_app(app):
    from . import migrations, booking  # noqa: F401  (tables, pages and commands)
    app.register_blueprint(bp)
    app.cli.add_command(migrations.db_upgrade_command)
    app.cli.add_command(migrations.db_status_command)
    app.cli.add_command(booking.seed_rooms_command)