"""Member 2 — technician teams, workload page and automatic assignment of new requests."""
import re
from flask import render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from sqlalchemy import event
from app import db
from app.models import Ticket, User
from . import bp
from .models import (Department, DeactivatedAccount, Setting, UserProfile, all_departments,
                     get_setting, set_setting, profile_for, record_audit)
from .permissions import admin_required

AUTO_ASSIGN = "auto_assign"


def technicians(session, department_id=None):
    """Active technicians (support role), optionally only from one department."""
    query = (db.select(User).where(User.role == "support")
             .where(User.id.not_in(db.select(DeactivatedAccount.user_id))))
    if department_id is not None:
        query = query.join(UserProfile, UserProfile.user_id == User.id).where(
            UserProfile.department_id == department_id)
    return session.scalars(query.order_by(User.username)).all()


def open_count(session, user_id):
    return session.scalar(db.select(db.func.count()).select_from(Ticket)
                          .where(Ticket.assigned_to_id == user_id, Ticket.status != "Resolved"))


def pick_technician(session, department_id=None):
    """The technician with the fewest unresolved requests (department first, then anyone)."""
    candidates = technicians(session, department_id) if department_id is not None else []
    if not candidates:
        candidates = technicians(session)
    if not candidates:
        return None
    return min(candidates, key=lambda tech: (open_count(session, tech.id), tech.username))


@event.listens_for(db.session, "before_flush")
def auto_assign_new_tickets(session, flush_context, instances):
    new_tickets = [obj for obj in session.new if isinstance(obj, Ticket) and obj.assigned_to_id is None]
    if not new_tickets:
        return
    with session.no_autoflush:
        setting = session.get(Setting, AUTO_ASSIGN)
        if setting is None or setting.value != "on":
            return
        for ticket in new_tickets:
            # Requests get a department in Member 3's Phase 2 work; until then, anyone can be picked.
            technician = pick_technician(session, getattr(ticket, "department_id", None))
            if technician is not None:
                ticket.assigned_to_id = technician.id


@bp.get("/admin/workload")
@admin_required
def workload():
    rows = []
    for tech in technicians(db.session):
        counts = {status: db.session.scalar(
            db.select(db.func.count()).select_from(Ticket)
            .where(Ticket.assigned_to_id == tech.id, Ticket.status == status))
            for status in ("Open", "In Progress", "Resolved")}
        rows.append({"user": tech, "profile": profile_for(tech), "counts": counts,
                     "open_total": counts["Open"] + counts["In Progress"]})
    db.session.commit()
    rows.sort(key=lambda row: (-row["open_total"], row["user"].username))
    return render_template("teams/workload.html", rows=rows, departments=all_departments(),
                           auto_assign=get_setting(AUTO_ASSIGN) == "on")


@bp.post("/admin/workload/auto-assign")
@admin_required
def toggle_auto_assign():
    value = "on" if request.form.get("enabled") == "on" else "off"
    set_setting(AUTO_ASSIGN, value)
    record_audit(f"auto_assign_{value}", actor=current_user)
    db.session.commit()
    flash(f"Automatic assignment is now {value}.", "success")
    return redirect(url_for("member2_auth.workload"))


@bp.post("/admin/workload/<int:user_id>/department")
@admin_required
def set_technician_department(user_id):
    if user_id > 9223372036854775807:
        abort(404)
    tech = db.get_or_404(User, user_id)
    if tech.role != "support":
        abort(404)
    raw = request.form.get("department_id", "")
    department = None
    if raw:
        department = db.session.get(Department, int(raw)) if re.fullmatch(r"[0-9]{1,9}", raw) else None
        if department is None:
            flash("Choose a valid department.", "danger")
            return redirect(url_for("member2_auth.workload"))
    profile = profile_for(tech)
    profile.department = department
    record_audit("team_changed", target=tech, actor=current_user,
                 details=department.name if department else "no department")
    db.session.commit()
    flash(f"{tech.username} now works for {department.name if department else 'no department'}.", "success")
    return redirect(url_for("member2_auth.workload"))