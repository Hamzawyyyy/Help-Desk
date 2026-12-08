"""Member 5 — automatic deployment of the live site.

After every merge into main, GitHub Actions runs the tests. When they pass,
.github/workflows/deploy.yml sends a signed request to

    POST /ops/deploy

and the live site updates itself: `git pull --ff-only`, the database
migrations (`db-upgrade`), then it touches the WSGI file so PythonAnywhere
reloads the app.

Security:
  * The page does not exist (404) unless the server sets DEPLOY_SECRET.
  * The request must be signed: X-Deploy-Signature = "sha256=" + HMAC-SHA256 of
    "<timestamp>.<body>" with DEPLOY_SECRET, and the timestamp must be less
    than 5 minutes old, so a copied request cannot be replayed later.
  * It uses no cookies, so the form CSRF token is replaced by the signature.
  * Only pushes to main are deployed; the commands are fixed (no user input).
"""
import hashlib
import hmac
import os
import re
import subprocess
import time
from flask import abort, current_app, jsonify, request
from . import bp
from .migrations import upgrade

MAX_AGE_SECONDS = 300
MAIN_REF = "refs/heads/main"


def sign(secret, timestamp, body):
    """The signature GitHub Actions sends (also used by the tests)."""
    message = f"{timestamp}.".encode() + body
    return "sha256=" + hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()


def repo_dir():
    return os.path.dirname(current_app.root_path)          # the folder that contains app/


def verified(secret):
    timestamp = request.headers.get("X-Deploy-Timestamp", "")
    signature = request.headers.get("X-Deploy-Signature", "")
    if not re.fullmatch(r"[0-9]{1,12}", timestamp) or not signature.isascii():
        return False
    if abs(time.time() - int(timestamp)) > MAX_AGE_SECONDS:
        return False
    return hmac.compare_digest(sign(secret, timestamp, request.get_data()), signature)


@bp.post("/ops/deploy")
def deploy():
    secret = current_app.config.get("DEPLOY_SECRET", "")
    if not secret:
        abort(404)
    if not verified(secret):
        abort(403)
    payload = request.get_json(silent=True) or {}
    if payload.get("ref") != MAIN_REF:
        return jsonify(status="ignored", reason="only main is deployed"), 202
    pull = subprocess.run(["git", "pull", "--ff-only"], cwd=repo_dir(), capture_output=True,
                          text=True, timeout=120)
    if pull.returncode != 0:
        current_app.logger.error("Deploy: git pull failed: %s", pull.stderr[-500:])
        return jsonify(status="failed", step="git pull", output=pull.stderr[-500:]), 500
    applied = upgrade()
    wsgi_file = current_app.config.get("DEPLOY_WSGI_FILE", "")
    reloaded = bool(wsgi_file) and os.path.isfile(wsgi_file)
    if reloaded:
        os.utime(wsgi_file)                                   # PythonAnywhere reloads when this file changes
    current_app.logger.warning("Deploy: updated to %s, migrations %s", payload.get("sha", "?"), applied)
    return jsonify(status="deployed", pulled=pull.stdout.strip()[-200:], migrations=applied, reloaded=reloaded)