"""Member 2 — campus profiles: the profile page, change password, departments admin."""
import re
from flask import render_template, request, redirect, url_for, flash
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError
from app import db
from app.models import Ticket
from . import bp
from .models import USER_TYPES, Department, profile_for, all_departments, record_audit
from .permissions import admin_required, STAFF_ROLES

UNIVERSITY_ID_PATTERN = r"[A-Za-z0-9-]{0,20}"
PHONE_PATTERN = r"[0-9+ ()-]{0,20}"


def ticket_stats(user):
    created = db.select(db.func.count()).select_from(Ticket).where(Ticket.creator_id == user.id)
    stats = {
        "created": db.session.scalar(created),
        "created_resolved": db.session.scalar(created.where(Ticket.status == "Resolved")),
    }
    if user.role in STAFF_ROLES:
        assigned = db.select(db.func.count()).select_from(Ticket).where(Ticket.assigned_to_id == user.id)
        stats["assigned_open"] = db.session.scalar(assigned.where(Ticket.status != "Resolved"))
        stats["assigned_resolved"] = db.session.scalar(assigned.where(Ticket.status == "Resolved"))
    return stats


@bp.get("/profile")
@login_required
def profile():
    user_profile = profile_for(current_user)
    db.session.commit()
    return render_template("profile/profile.html", profile=user_profile, user_types=USER_TYPES,
                           departments=all_departments(), stats=ticket_stats(current_user))


@bp.post("/profile")
@login_required
def update_profile():
    user_profile = profile_for(current_user)
    user_type = request.form.get("user_type", "")
    university_id = request.form.get("university_id", "").strip()
    phone = request.form.get("phone", "").strip()
    department_id = request.form.get("department_id", "")
    department = None
    if re.fullmatch(r"[0-9]{1,9}", department_id):        # plain ASCII digits only
        department = db.session.get(Department, int(department_id))
    if user_type not in USER_TYPES:
        flash("Choose student or staff.", "danger")
    elif not re.fullmatch(UNIVERSITY_ID_PATTERN, university_id):
        flash("University ID can have up to 20 letters, numbers or dashes.", "danger")
    elif not re.fullmatch(PHONE_PATTERN, phone):
        flash("Phone can have up to 20 digits, spaces, +, - or brackets.", "danger")
    elif department_id and department is None:
        flash("Choose a valid department.", "danger")
    else:
        user_profile.user_type = user_type
        user_profile.university_id = university_id
        user_profile.phone = phone
        user_profile.department = department
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("member2_auth.profile"))
    db.session.rollback()
    return redirect(url_for("member2_auth.profile"))


@bp.post("/profile/password")
@login_required
def change_password():
    current = request.form.get("current_password", "")
    new = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")
    if len(current) > 128 or not current_user.check_password(current):
        flash("Your current password is not correct.", "danger")
    elif not 8 <= len(new) <= 128:
        flash("The new password must contain 8-128 characters.", "danger")
    elif new != confirm:
        flash("The two new passwords do not match.", "danger")
    elif new == current:
        flash("The new password must be different from the current one.", "warning")
    else:
        current_user.set_password(new)
        record_audit("password_changed", target=current_user, actor=current_user)
        db.session.commit()
        flash("Password changed.", "success")
    return redirect(url_for("member2_auth.profile"))


@bp.get("/admin/departments")
@admin_required
def list_departments():
    return render_template("profile/departments.html", departments=all_departments())


@bp.post("/admin/departments")
@admin_required
def add_department():
    name = " ".join(request.form.get("name", "").split())
    if not 2 <= len(name) <= 80:
        flash("A department name needs 2-80 characters.", "danger")
    else:
        db.session.add(Department(name=name))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(f"{name} already exists.", "warning")
        else:
            flash(f"Department {name} added.", "success")
    return redirect(url_for("member2_auth.list_departments"))