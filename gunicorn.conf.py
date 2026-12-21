# Production server settings (Member 2 - deployment).
# Railway starts the site with:  gunicorn run:app
# Gunicorn reads this file automatically because it is in the project folder.
import os

# Railway tells the app which port to use in the PORT variable.
bind = "0.0.0.0:" + os.environ.get("PORT", "8000")
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
timeout = 120          # attachment uploads and PDF checks can take a few seconds
accesslog = "-"        # show every request in the Railway logs
errorlog = "-"


def on_starting(server):
    """Apply database migrations once, before the workers start."""
    from app import create_app
    from app.member5_platform.migrations import upgrade

    application = create_app()
    with application.app_context():
        applied = upgrade()
    server.log.info("Database migrations applied: %s", ", ".join(applied) or "none (up to date)")