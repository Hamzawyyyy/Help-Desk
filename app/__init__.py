import secrets
import os
import hmac
import click
from flask import Flask, render_template, session, request, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"


@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(CSRF_ENABLED=True, MAX_CONTENT_LENGTH=1024 * 1024,
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
    if test_config:
        app.config.update(test_config)
    app.config.setdefault("ATTACHMENT_ROOT", os.environ.get("ATTACHMENT_ROOT", os.path.join(app.instance_path, "attachments")))
    app.config.setdefault("ATTACHMENT_MAX_BYTES", 5 * 1024 * 1024)
    app.config.setdefault("ATTACHMENT_MAX_FILES", 20)
    db.init_app(app)
    login_manager.init_app(app)

    @app.context_processor
    def csrf_context():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_hex(32)
        return {"csrf_token": session["csrf_token"]}

    @app.before_request
    def protect_forms():
        if request.endpoint == "ticket_attachments.upload":
            request.max_content_length = app.config["ATTACHMENT_MAX_BYTES"] + 128 * 1024
        if request.endpoint in app.config.get("CSRF_EXEMPT_ENDPOINTS", ()):
            return  # machine-to-machine endpoints with their own signature check (Member 5's deploy hook)
        if app.config["CSRF_ENABLED"] and request.method == "POST":
            expected = session.get("csrf_token", "")
            supplied = request.form.get("csrf_token", "")
            if not expected or not supplied.isascii() or not hmac.compare_digest(expected, supplied):
                abort(400, description="Invalid form token. Reload the page and try again.")

    from app.routes.auth import auth
    app.register_blueprint(auth)
    from app.routes.tickets import tickets
    app.register_blueprint(tickets)
    from app.routes.attachments import attachments
    app.register_blueprint(attachments)
    from app.routes.request_types import request_types, seed_request_types
    app.register_blueprint(request_types)
    app.cli.add_command(seed_request_types)
    from app import member2_auth
    member2_auth.init_app(app)
    from app import member4_workflow
    member4_workflow.init_app(app)
    from app import member1_frontend
    member1_frontend.init_app(app)
    from app import member5_platform
    member5_platform.init_app(app)

    @app.cli.command("init-db")
    def init_db():
        """Create missing tables without deleting existing data."""
        db.create_all()
        click.echo("Database tables created.")

    @app.get("/")
    def home():
        return render_template("index.html")

    return app
