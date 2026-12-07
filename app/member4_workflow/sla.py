"""Member 4 — SLA deadlines and escalation.

Every request must be resolved within a time that depends on its priority:

    High     8 hours
    Medium   24 hours
    Low      72 hours

The deadline is counted from when the request was created. Unresolved requests
that pass their deadline can be escalated (from the SLA board or with the
command `flask --app run escalate-overdue`); escalation is recorded in the
ticket history and shown to support agents and admins.
"""
from datetime import timedelta
import click
from flask import render_template, redirect, url_for, flash, abort
from flask.cli import with_appcontext
from flask_login import current_user, login_required
from app import db
from app.models import Ticket, utc_now
from . import bp
from .models import TicketEscalation, TicketHistory

SLA_HOURS = {"High": 8, "Medium": 24, "Low": 72}
DUE_SOON_SHARE = 0.25          # "due soon" when less than a quarter of the time is left
STAFF_ROLES = ("support", "admin")

LABELS = {"on_track": ("On track", "bg-success"), "due_soon": ("Due soon", "bg-warning text-dark"),
          "overdue": ("Overdue", "bg-danger"), "met": ("SLA met", "bg-success"),
          "missed": ("SLA missed", "bg-secondary")}


def due_at(ticket):
    return ticket.created_at + timedelta(hours=SLA_HOURS.get(ticket.priority, 72))


def resolved_at(ticket):
    """When the ticket was last moved to Resolved (None while it is not resolved)."""
    if ticket.status != "Resolved":
        return None
    return db.session.scalar(
        db.select(TicketHistory.created_at)
        .where(TicketHistory.ticket_id == ticket.id, TicketHistory.field == "status",
               TicketHistory.new_value == "Resolved")
        .order_by(TicketHistory.id.desc()).limit(1)) or ticket.updated_at


def sla_state(ticket, now=None):
    now = now or utc_now()
    due = due_at(ticket)
    if ticket.status == "Resolved":
        return "met" if resolved_at(ticket) <= due else "missed"
    if now > due:
        return "overdue"
    total = timedelta(hours=SLA_HOURS.get(ticket.priority, 72))
    return "due_soon" if due - now <= total * DUE_SOON_SHARE else "on_track"


def time_text(delta):
    minutes = int(abs(delta).total_seconds() // 60)
    days, minutes = divmod(minutes, 24 * 60)
    hours, minutes = divmod(minutes, 60)
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m"


def sla_info(ticket, now=None):
    """Everything the templates need to show a ticket's SLA."""
    now = now or utc_now()
    state = sla_state(ticket, now)
    label, badge = LABELS[state]
    due = due_at(ticket)
    if state in ("on_track", "due_soon"):
        detail = f"{time_text(due - now)} left"
    elif state == "overdue":
        detail = f"overdue by {time_text(now - due)}"
    else:
        detail = ""
    return {"state": state, "label": label, "badge": badge, "due": due, "detail": detail,
            "hours": SLA_HOURS.get(ticket.priority, 72), "escalation": ticket.escalation}


def escalate_overdue(now=None):
    """Escalate every unresolved ticket past its deadline that is not escalated yet."""
    now = now or utc_now()
    count = 0
    open_tickets = db.session.scalars(db.select(Ticket).where(Ticket.status != "Resolved")).all()
    for ticket in open_tickets:
        if ticket.escalation is None and sla_state(ticket, now) == "overdue":
            reason = f"{ticket.priority} priority, SLA of {SLA_HOURS.get(ticket.priority, 72)}h missed"
            db.session.add(TicketEscalation(ticket=ticket, escalated_at=now, reason=reason))
            db.session.add(TicketHistory(ticket=ticket, actor_id=None, field="escalated",
                                         new_value=reason, created_at=now))
            count += 1
    db.session.commit()
    return count


@bp.app_context_processor
def sla_helpers():
    return {"sla_info": sla_info}


@bp.get("/sla")
@login_required
def sla_board():
    if current_user.role not in STAFF_ROLES:
        abort(403)
    now = utc_now()
    rows = [{"ticket": t, "sla": sla_info(t, now)}
            for t in db.session.scalars(db.select(Ticket).where(Ticket.status != "Resolved")).all()]
    rows.sort(key=lambda row: row["sla"]["due"])
    counts = {state: sum(1 for row in rows if row["sla"]["state"] == state)
              for state in ("overdue", "due_soon", "on_track")}
    since = now - timedelta(days=30)
    resolved = [t for t in db.session.scalars(
        db.select(Ticket).where(Ticket.status == "Resolved", Ticket.updated_at >= since)).all()]
    met = sum(1 for t in resolved if sla_state(t, now) == "met")
    return render_template("workflow/sla.html", rows=rows, counts=counts, sla_hours=SLA_HOURS,
                           resolved_count=len(resolved), met_count=met)


@bp.post("/sla/escalate")
@login_required
def run_escalation():
    if current_user.role != "admin":
        abort(403)
    count = escalate_overdue()
    flash(f"{count} overdue request(s) escalated." if count else "No new overdue requests to escalate.",
          "warning" if count else "info")
    return redirect(url_for("member4_workflow.sla_board"))


@click.command("escalate-overdue")
@with_appcontext
def escalate_overdue_command():
    """Escalate unresolved requests that passed their SLA deadline (safe to run often)."""
    click.echo(f"{escalate_overdue()} request(s) escalated.")


@click.command("age-ticket")
@with_appcontext
@click.argument("ticket_id", type=int)
@click.argument("hours", type=click.IntRange(1, 24 * 365))
def age_ticket_command(ticket_id, hours):
    """Demo helper: pretend a request was created HOURS earlier (to show overdue SLAs)."""
    ticket = db.session.get(Ticket, ticket_id)
    if ticket is None:
        raise click.BadParameter(f"There is no request #{ticket_id}.", param_hint="TICKET_ID")
    ticket.created_at = ticket.created_at - timedelta(hours=hours)
    db.session.commit()
    click.echo(f"Request #{ticket_id} now looks {hours} hour(s) older.")