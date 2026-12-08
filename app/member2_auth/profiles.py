"""Member 2 — campus profiles: the profile page, change password, departments admin."""
import re
from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError
from app import db
from app.models import Ticket
from . import bp
from .models import (USER_TYPES, DEPARTMENT_ICONS, DEFAULT_ICON, DESCRIPTION_MAX, Department, profile_for,
                     all_departments, record_audit)
from .permissions import admin_required, STAFF_ROLES

UNIVERSITY_ID_PATTERN = r"[A-Za-z0-9-]{0,20}"
PHONE_PATTERN = r"[0-9+ ()-]{0,20}"
TEAM_MANAGED_ROLES = ("support",)       # technicians: their department is set by an admin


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
                           departments=all_departments(), stats=ticket_stats(current_user),
                           team_locked=current_user.role in TEAM_MANAGED_ROLES)


@bp.post("/profile")
@login_required
def update_profile():
    user_profile = profile_for(current_user)
    user_type = request.form.get("user_type", "")
    university_id = request.form.get("university_id", "").strip()
    phone = request.form.get("phone", "").strip()
    department_id = request.form.get("department_id")       # None when the field is not sent
    team_locked = current_user.role in TEAM_MANAGED_ROLES
    if team_locked:
        # Technicians' department is their assignment team: only admins change it (Workload page).
        department = user_profile.department
    else:
        department = None
        if department_id and re.fullmatch(r"[0-9]{1,9}", department_id):   # plain ASCII digits only
            department = db.session.get(Department, int(department_id))
    if team_locked and department_id is not None and department_id != str(user_profile.department_id or ""):
        flash("Your team (department) is managed by an admin on the Workload page.", "danger")
    elif user_type not in USER_TYPES:
        flash("Choose student or staff.", "danger")
    elif not re.fullmatch(UNIVERSITY_ID_PATTERN, university_id):
        flash("University ID can have up to 20 letters, numbers or dashes.", "danger")
    elif not re.fullmatch(PHONE_PATTERN, phone):
        flash("Phone can have up to 20 digits, spaces, +, - or brackets.", "danger")
    elif not team_locked and department_id and department is None:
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
    return render_template("profile/departments.html", departments=all_departments(),
                           icons=DEPARTMENT_ICONS, default_icon=DEFAULT_ICON, description_max=DESCRIPTION_MAX)


def department_details(form):
    """Read and check the description and icon fields. Returns (description, icon, error)."""
    description = " ".join(form.get("description", "").split())
    icon = form.get("icon", DEFAULT_ICON)
    if len(description) > DESCRIPTION_MAX:
        return None, None, f"The description can be at most {DESCRIPTION_MAX} characters."
    if icon not in DEPARTMENT_ICONS:
        return None, None, "Choose one of the icons in the list."
    return description, icon, None


@bp.post("/admin/departments")
@admin_required
def add_department():
    name = " ".join(request.form.get("name", "").split())
    description, icon, error = department_details(request.form)
    if not 2 <= len(name) <= 80:
        flash("A department name needs 2-80 characters.", "danger")
    elif error:
        flash(error, "danger")
    else:
        db.session.add(Department(name=name, description=description, icon=icon))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(f"{name} already exists.", "warning")
        else:
            flash(f"Department {name} added.", "success")
    return redirect(url_for("member2_auth.list_departments"))


@bp.post("/admin/departments/<int:department_id>")
@admin_required
def update_department(department_id):
    if department_id > 9223372036854775807:
        abort(404)
    department = db.get_or_404(Department, department_id)
    description, icon, error = department_details(request.form)
    if error:
        flash(error, "danger")
    else:
        department.description = description
        department.icon = icon
        record_audit("department_updated", actor=current_user, details=department.name)
        db.session.commit()
        flash(f"{department.name} updated.", "success")
    return redirect(url_for("member2_auth.list_departments"))