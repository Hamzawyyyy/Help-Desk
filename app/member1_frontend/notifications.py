"""Member 1 — in-app notifications (the 🔔 in the menu).

People are told when something happens to a request that concerns them:

    who is told                    when
    the requester                  a staff member comments, or the status changes
    the assigned support agent     the request is assigned to them, the requester
                                   comments, a colleague adds an internal note,
                                   it is escalated, or the requester rates it
    every admin                    a request is escalated (SLA missed)

Nobody is told about their own actions. Notifications are created by SQLAlchemy
listeners, so no other member's code has to call anything.
"""
from flask import render_template, redirect, url_for, flash, has_request_context, abort
from flask_login import current_user, login_required
from sqlalchemy import event, inspect
from app import db
from app.models import Ticket, User, utc_now
from . import bp

MESSAGE_MAX = 200
LIST_LIMIT = 50


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), nullable=True, index=True)
    message = db.Column(db.String(MESSAGE_MAX), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    read_at = db.Column(db.DateTime, nullable=True)
    user = db.relationship(User)
    ticket = db.relationship(Ticket, backref=db.backref("notifications", cascade="all, delete-orphan"))


# ---- creating notifications ------------------------------------------------
# We look at what is being saved in "after_flush" (so every other member's
# before_flush listener, e.g. auto-assignment, has already run) and add the
# notifications in "after_flush_postexec"; commit() then saves them too.

PENDING = "member1_pending_notifications"


def _actor_id():
    if has_request_context() and current_user.is_authenticated:
        return current_user.id
    return None


def _ticket_of(session, obj):
    return obj.ticket if obj.ticket is not None else session.get(Ticket, obj.ticket_id)


def _changed(obj, field):
    """(old, new) if the field changed in this flush, else None."""
    history = inspect(obj).attrs[field].history
    if not history.has_changes() or not history.added:
        return None
    old = history.deleted[0] if history.deleted else None
    return None if old == history.added[0] else (old, history.added[0])


@event.listens_for(db.session, "after_flush")
def collect_notifications(session, flush_context):
    from app.member4_workflow.models import Comment, InternalNote, TicketEscalation, TicketRating
    pending = session.info.setdefault(PENDING, [])

    def notify(user_id, ticket, message):
        pending.append((user_id, ticket, message))

    with session.no_autoflush:
        for obj in list(session.new):
            if isinstance(obj, Ticket) and obj.assigned_to_id is not None:
                notify(obj.assigned_to_id, obj, f"New request assigned to you: {obj.title}")
            elif isinstance(obj, Comment):
                ticket = _ticket_of(session, obj)
                if obj.author_id == ticket.creator_id:
                    notify(ticket.assigned_to_id, ticket, "The requester added a comment")
                else:
                    notify(ticket.creator_id, ticket, "New reply from the support team")
            elif isinstance(obj, InternalNote):
                ticket = _ticket_of(session, obj)
                notify(ticket.assigned_to_id, ticket, "A colleague added an internal note")
            elif isinstance(obj, TicketEscalation):
                ticket = _ticket_of(session, obj)
                admins = session.scalars(db.select(User.id).where(User.role == "admin")).all()
                for user_id in sorted({*admins, ticket.assigned_to_id} - {None}):
                    notify(user_id, ticket, f"Escalated — SLA missed: {ticket.title}")
            elif isinstance(obj, TicketRating):
                ticket = _ticket_of(session, obj)
                notify(ticket.assigned_to_id, ticket, f"The requester rated this request {obj.stars}/5")
        for obj in list(session.dirty):
            if not isinstance(obj, Ticket):
                continue
            if _changed(obj, "status"):
                notify(obj.creator_id, obj, f"Status changed to {obj.status}")
            assigned = _changed(obj, "assigned_to_id")
            if assigned and assigned[1] is not None:
                notify(assigned[1], obj, f"Request assigned to you: {obj.title}")


@event.listens_for(db.session, "after_flush_postexec")
def add_notifications(session, flush_context):
    pending = session.info.pop(PENDING, [])
    actor_id = _actor_id()
    for user_id, ticket, message in pending:
        if user_id is None or user_id == actor_id:      # never tell people about their own actions
            continue
        session.add(Notification(user_id=user_id, ticket_id=ticket.id, message=message[:MESSAGE_MAX]))


# ---- pages -----------------------------------------------------------------

def unread_count(user):
    return db.session.scalar(db.select(db.func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)))


@bp.app_context_processor
def notification_helpers():
    def unread_notification_count():
        return unread_count(current_user) if current_user.is_authenticated else 0
    return {"unread_notification_count": unread_notification_count}


@bp.get("/notifications")
@login_required
def notifications():
    items = db.session.scalars(
        db.select(Notification).where(Notification.user_id == current_user.id)
        .order_by(Notification.id.desc()).limit(LIST_LIMIT)).all()
    return render_template("notifications/list.html", items=items)


@bp.post("/notifications/<int:notification_id>/open")
@login_required
def open_notification(notification_id):
    if notification_id > 9223372036854775807:
        abort(404)
    item = db.first_or_404(db.select(Notification).where(
        Notification.id == notification_id, Notification.user_id == current_user.id))
    if item.read_at is None:
        item.read_at = utc_now()
        db.session.commit()
    if item.ticket_id is None:
        return redirect(url_for("member1_frontend.notifications"))
    return redirect(url_for("tickets.ticket_detail", ticket_id=item.ticket_id))


@bp.post("/notifications/read-all")
@login_required
def read_all_notifications():
    count = db.session.execute(
        db.update(Notification)
        .where(Notification.user_id == current_user.id, Notification.read_at.is_(None))
        .values(read_at=utc_now())).rowcount
    db.session.commit()
    flash(f"Marked {count} notification(s) as read." if count else "You have no unread notifications.", "success")
    return redirect(url_for("member1_frontend.notifications"))