"""Member 4 — database tables for the change history."""
from app import db
from app.models import utc_now


class TicketHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    field = db.Column(db.String(30), nullable=False)   # created, status, assigned_to, title, ...
    old_value = db.Column(db.String(200), nullable=False, default="")
    new_value = db.Column(db.String(200), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ticket = db.relationship("Ticket", backref=db.backref(
        "history", order_by="TicketHistory.id.desc()", cascade="all, delete-orphan"))
    actor = db.relationship("User")

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ticket = db.relationship("Ticket", backref=db.backref(
        "comments", order_by="Comment.id", cascade="all, delete-orphan"))
    author = db.relationship("User")
    __table_args__ = (
        db.CheckConstraint("length(trim(body)) BETWEEN 1 AND 2000", name="comment_body_length"),
    )


class TicketEscalation(db.Model):
    """A ticket that missed its SLA deadline while still unresolved (one row per ticket)."""
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), primary_key=True)
    escalated_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    reason = db.Column(db.String(200), nullable=False, default="")
    ticket = db.relationship("Ticket", backref=db.backref(
        "escalation", uselist=False, cascade="all, delete-orphan"))


class InternalNote(db.Model):
    """A note only support agents and admins can see (never shown to the requester)."""
    id = db.Column(db.Integer, primary_key=True)
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), nullable=False, index=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ticket = db.relationship("Ticket", backref=db.backref(
        "internal_notes", order_by="InternalNote.id", cascade="all, delete-orphan"))
    author = db.relationship("User")
    __table_args__ = (
        db.CheckConstraint("length(trim(body)) BETWEEN 1 AND 2000", name="internal_note_body_length"),
    )


class TicketRating(db.Model):
    """The requester's 1-5 star rating of a resolved request (one per request)."""
    ticket_id = db.Column(db.Integer, db.ForeignKey("ticket.id"), primary_key=True)
    rater_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    stars = db.Column(db.Integer, nullable=False)
    feedback = db.Column(db.String(500), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    ticket = db.relationship("Ticket", backref=db.backref(
        "rating", uselist=False, cascade="all, delete-orphan"))
    rater = db.relationship("User")
    __table_args__ = (
        db.CheckConstraint("stars BETWEEN 1 AND 5", name="rating_stars_range"),
    )