"""Member 4 — the status-change action and helpers for the ticket panel."""
from flask import redirect, request, url_for, flash, abort
from flask_login import current_user, login_required
from app.routes.tickets import require_ticket_role, visible_ticket
from . import bp
from . import rules


@bp.app_context_processor
def workflow_helpers():
    """Lets the ticket panel template use these rules."""
    return {"allowed_next_statuses": rules.allowed_next_statuses,
            "describe_history": rules.describe,
            "can_reopen": rules.can_reopen}


@bp.post("/tickets/<int:ticket_id>/status")
@login_required
def change_status(ticket_id):
    require_ticket_role()
    ticket = visible_ticket(ticket_id)
    try:
        rules.change_status(ticket, request.form.get("status", ""), current_user)
    except PermissionError:
        abort(403)
    except rules.WorkflowError as error:
        flash(str(error), "danger")
    else:
        flash(f"Status changed to {ticket.status}.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))

@bp.post("/tickets/<int:ticket_id>/comments")
@login_required
def add_comment(ticket_id):
    require_ticket_role()
    ticket = visible_ticket(ticket_id)   # users can only comment on their own tickets
    try:
        rules.add_comment(ticket, current_user, request.form.get("body"))
    except rules.WorkflowError as error:
        flash(str(error), "danger")
    else:
        flash("Comment added.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))


@bp.post("/tickets/<int:ticket_id>/notes")
@login_required
def add_internal_note(ticket_id):
    require_ticket_role()
    if current_user.role not in rules.STAFF_ROLES:
        abort(403)
    ticket = visible_ticket(ticket_id)
    try:
        rules.add_internal_note(ticket, current_user, request.form.get("body"))
    except rules.WorkflowError as error:
        flash(str(error), "danger")
    else:
        flash("Internal note added.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))


@bp.post("/tickets/<int:ticket_id>/reopen")
@login_required
def reopen_ticket(ticket_id):
    require_ticket_role()
    ticket = visible_ticket(ticket_id)
    try:
        rules.reopen_by_requester(ticket, current_user, request.form.get("reason"))
    except PermissionError:
        abort(403)
    except rules.WorkflowError as error:
        flash(str(error), "danger")
    else:
        flash("Request reopened. The support team will look at it again.", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))


@bp.post("/tickets/<int:ticket_id>/rating")
@login_required
def rate_ticket(ticket_id):
    require_ticket_role()
    ticket = visible_ticket(ticket_id)
    try:
        rules.rate_ticket(ticket, current_user, request.form.get("stars"), request.form.get("feedback"))
    except PermissionError:
        abort(403)
    except rules.WorkflowError as error:
        flash(str(error), "danger")
    else:
        flash("Thank you for your feedback!", "success")
    return redirect(url_for("tickets.ticket_detail", ticket_id=ticket.id))