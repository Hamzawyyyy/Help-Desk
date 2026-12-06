"""Member 2 — account control: forgot/reset password, deactivate accounts, audit log."""
import hashlib
import secrets
from datetime import timedelta
from flask import current_app, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user, logout_user
from app import db
from app.models import User, utc_now
from . import bp
from .models import (DeactivatedAccount, PasswordResetToken, AuditLog,
                     is_deactivated, record_audit)
from .permissions import admin_required

RESET_LINK_LIFETIME = timedelta(minutes=30)


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_reset_link(user):
    """Make a one-time link; only its hash is stored in the database."""
    token = secrets.token_urlsafe(32)
    db.session.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(token),
                                      expires_at=utc_now() + RESET_LINK_LIFETIME))
    return url_for("member2_auth.reset_password", token=token, _external=True)


def valid_token(token):
    if len(token) > 100:
        return None
    reset = db.session.scalar(db.select(PasswordResetToken)
                              .where(PasswordResetToken.token_hash == hash_token(token)))
    if reset is None or reset.used_at is not None or reset.expires_at < utc_now():
        return None
    if is_deactivated(reset.user_id):
        return None
    return reset


@bp.before_app_request
def block_deactivated_accounts():
    """A deactivated user is logged out on their very next request."""
    if current_user.is_authenticated and is_deactivated(current_user.id):
        logout_user()
        flash("This account has been deactivated. Please contact the IT desk.", "danger")
        return redirect(url_for("auth.login"))
    return None


# ---- forgot / reset password ----------------------------------------------

@bp.route("/auth/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = db.session.scalar(db.select(User).where(User.email == email)) if len(email) <= 254 else None
        if user is not None and not is_deactivated(user.id):
            # Admins see this in the audit log and send the user a reset link privately.
            record_audit("reset_requested", target=user)
            if current_app.config.get("RESET_LINKS_IN_LOG", False):
                # LOCAL DEMO ONLY (off by default): a reset link is a temporary password,
                # so it is written to the server log only when this setting is switched on.
                link = create_reset_link(user)
                current_app.logger.warning("LOCAL DEMO reset link for %s: %s", user.email, link)
            db.session.commit()
        # Same answer whether or not the email exists, so nobody can discover accounts.
        flash("If an account exists for that email, the IT desk has been notified and will "
              "send you a reset link privately.", "info")
        return redirect(url_for("auth.login"))
    return render_template("accounts/forgot.html")


def consume_token(reset_id):
    """Mark the link as used ONLY if it is still unused and not expired.

    This is one conditional UPDATE, so if two requests arrive at the same time,
    the database lets only one of them change the row (rowcount 1); the other gets 0.
    """
    now = utc_now()
    result = db.session.execute(
        db.update(PasswordResetToken)
        .where(PasswordResetToken.id == reset_id,
               PasswordResetToken.used_at.is_(None),
               PasswordResetToken.expires_at >= now)
        .values(used_at=now))
    return result.rowcount == 1


@bp.route("/auth/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    reset = valid_token(token)
    if reset is None:
        flash("This reset link is invalid or has expired. Ask for a new one.", "danger")
        return redirect(url_for("member2_auth.forgot_password"))
    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not 8 <= len(password) <= 128:
            flash("Password must contain 8-128 characters.", "danger")
        elif password != confirm:
            flash("The two passwords do not match.", "danger")
        elif not consume_token(reset.id):
            db.session.rollback()          # someone used this link first: change nothing
            flash("This reset link is invalid or has expired. Ask for a new one.", "danger")
            return redirect(url_for("member2_auth.forgot_password"))
        else:
            # Same transaction as consume_token: the link is used up AND the password
            # changes together in one commit, or neither happens.
            user = db.session.get(User, reset.user_id)
            user.set_password(password)
            record_audit("password_reset", target=user)
            db.session.commit()
            flash("Your password was changed. You can log in now.", "success")
            return redirect(url_for("auth.login"))
        return render_template("accounts/reset.html", token=token), 400
    return render_template("accounts/reset.html", token=token)


# ---- admin: reset links, deactivate / activate, audit log --------------------

def target_user(user_id):
    if user_id > 9223372036854775807:
        abort(404)
    return db.get_or_404(User, user_id)


@bp.post("/admin/users/<int:user_id>/reset-link")
@admin_required
def admin_reset_link(user_id):
    user = target_user(user_id)
    if is_deactivated(user.id):
        flash("Activate the account first.", "warning")
        return redirect(url_for("member2_auth.list_users"))
    link = create_reset_link(user)
    record_audit("reset_link_created", target=user, actor=current_user)
    db.session.commit()
    return render_template("accounts/reset_link.html", user=user, link=link)


@bp.post("/admin/users/<int:user_id>/deactivate")
@admin_required
def deactivate_user(user_id):
    user = target_user(user_id)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "warning")
    elif is_deactivated(user.id):
        flash(f"{user.username} is already deactivated.", "info")
    else:
        db.session.add(DeactivatedAccount(user_id=user.id, deactivated_by_id=current_user.id))
        record_audit("deactivated", target=user, actor=current_user)
        db.session.commit()
        flash(f"{user.username} has been deactivated.", "success")
    return redirect(url_for("member2_auth.list_users"))


@bp.post("/admin/users/<int:user_id>/activate")
@admin_required
def activate_user(user_id):
    user = target_user(user_id)
    row = db.session.get(DeactivatedAccount, user.id)
    if row is None:
        flash(f"{user.username} is already active.", "info")
    else:
        db.session.delete(row)
        record_audit("activated", target=user, actor=current_user)
        db.session.commit()
        flash(f"{user.username} is active again.", "success")
    return redirect(url_for("member2_auth.list_users"))


@bp.get("/admin/audit")
@admin_required
def audit_log():
    entries = db.session.scalars(db.select(AuditLog).order_by(AuditLog.id.desc()).limit(200)).all()
    return render_template("accounts/audit.html", entries=entries)