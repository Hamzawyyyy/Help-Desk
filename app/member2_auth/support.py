"""Member 2 — "My assigned tickets" page for support agents and admins."""
from flask import render_template, request
from flask_login import current_user
from app import db
from app.models import Ticket
from . import bp
from .permissions import STAFF_ROLES, role_required

PRIORITY_ORDER = db.case({"High": 0, "Medium": 1, "Low": 2}, value=Ticket.priority, else_=3)


def assigned_tickets(user, show_all=False):
    """Tickets assigned to this user, most urgent first (High → Low, then oldest first)."""
    query = db.select(Ticket).where(Ticket.assigned_to_id == user.id)
    if not show_all:
        query = query.where(Ticket.status != "Resolved")
    query = query.order_by(PRIORITY_ORDER, Ticket.created_at.asc(), Ticket.id.asc())
    return db.session.scalars(query).all()


@bp.get("/support/my-tickets")
@role_required(*STAFF_ROLES)
def my_tickets():
    show_all = request.args.get("show") == "all"
    return render_template("support/my_tickets.html",
                           tickets=assigned_tickets(current_user, show_all), show_all=show_all)