"""Department-specific request types and their admin page."""
import click
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask.cli import with_appcontext
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from app import db
from app.models import RequestType
from app.member2_auth.models import Department, all_departments, record_audit
from app.member2_auth.permissions import admin_required
from .ticket_options import optional_id

request_types = Blueprint("request_types", __name__, url_prefix="/admin/request-types")


def manage_page(error=None):
    rows = db.session.scalars(db.select(RequestType).join(Department)
                              .order_by(Department.name, RequestType.name)).all()
    return render_template("tickets/request_types.html", request_types=rows,
                           departments=all_departments(), error=error), 400 if error else 200


def valid_name():
    name = " ".join(request.form.get("name", "").split())
    return name if 1 <= len(name) <= 80 else None


@request_types.route("", methods=["GET", "POST"])
@admin_required
def manage():
    if request.method == "GET":
        return manage_page()
    name = valid_name()
    try:
        department_id = optional_id(request.form.get("department_id"))
    except ValueError:
        department_id = None
    department = db.session.get(Department, department_id) if department_id else None
    if name is None:
        return manage_page("A request type name needs 1-80 characters.")
    if department is None:
        return manage_page("Choose a valid department.")
    row = RequestType(name=name, department_id=department_id)
    db.session.add(row)
    record_audit("request_type_created", actor=current_user, details=f"{department.name}: {name}")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return manage_page("That request type already exists in this department.")
    flash("Request type created.", "success")
    return redirect(url_for("request_types.manage"))


@request_types.post("/<int:type_id>")
@admin_required
def update(type_id):
    if type_id > 9223372036854775807:
        abort(404)
    row = db.get_or_404(RequestType, type_id)
    name = valid_name()
    # Moving a type could invalidate the department of existing tickets.
    raw_department = request.form.get("department_id", str(row.department_id))
    if raw_department != str(row.department_id):
        return manage_page("The department cannot be changed. Create a new request type instead.")
    if name is None:
        return manage_page("A request type name needs 1-80 characters.")
    row.name = name
    row.active = request.form.get("active") == "on"
    record_audit("request_type_updated", actor=current_user, details=f"{row.id}: {name}, active={row.active}")
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return manage_page("That request type already exists in this department.")
    flash("Request type updated.", "success")
    return redirect(url_for("request_types.manage"))


DEFAULT_TYPES = {
    "IT Services": ("Wi-Fi issue", "Account access", "Computer or printer issue"),
    "Facilities": ("Repair", "Cleaning"),
    "Library": ("Library account", "Study resources"),
    "Student Affairs": ("ID card", "Certificate request"),
}


@click.command("seed-request-types")
@with_appcontext
def seed_request_types():
    """Add missing defaults to existing campus departments; preserve admin edits."""
    added = 0
    for department in all_departments():
        for name in DEFAULT_TYPES.get(department.name, ()):
            existing = db.session.scalar(db.select(RequestType.id).where(
                RequestType.department_id == department.id, RequestType.name == name))
            if existing is None:
                db.session.add(RequestType(department_id=department.id, name=name))
                added += 1
    db.session.commit()
    click.echo(f"Added {added} request type(s).")
