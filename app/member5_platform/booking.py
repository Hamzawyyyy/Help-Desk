"""Member 5 — room and lab booking.

Anyone logged in can book a lecture room, meeting room or lab for a time slot:

    open hours       08:00 – 20:00 (campus time), in steps of 30 minutes
    length           30 minutes to 4 hours
    how far ahead    today up to 60 days ahead, never in the past
    clashes          a room can never have two active bookings at the same time

Admins add rooms and switch them on/off. People can cancel their own future
bookings; admins can cancel any.
"""
import re
from datetime import datetime, timedelta
import click
from flask import render_template, request, redirect, url_for, flash, abort, current_app
from flask.cli import with_appcontext
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError
from app import db
from app.models import User, utc_now
from . import bp

ROOM_KINDS = ("room", "lab")
ACTIVE_STATUSES = ("confirmed",)
OPEN_HOUR, CLOSE_HOUR = 8, 20
MAX_HOURS = 4
MAX_DAYS_AHEAD = 60
PURPOSE_MIN, PURPOSE_MAX = 3, 200


class Room(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    building = db.Column(db.String(80), nullable=False, default="")
    kind = db.Column(db.String(10), nullable=False, default="room")
    capacity = db.Column(db.Integer, nullable=False, default=1)
    active = db.Column(db.Boolean, nullable=False, default=True)
    __table_args__ = (
        db.CheckConstraint("kind IN ('room', 'lab')", name="room_kind"),
        db.CheckConstraint("capacity BETWEEN 1 AND 500", name="room_capacity"),
    )


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    room_id = db.Column(db.Integer, db.ForeignKey("room.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    start_at = db.Column(db.DateTime, nullable=False, index=True)      # campus time
    end_at = db.Column(db.DateTime, nullable=False)
    purpose = db.Column(db.String(PURPOSE_MAX), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="confirmed")
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    room = db.relationship(Room, backref=db.backref("bookings", cascade="all, delete-orphan"))
    user = db.relationship(User)
    __table_args__ = (db.CheckConstraint("end_at > start_at", name="booking_times"),)


class BookingError(ValueError):
    """A booking that breaks a rule; shown to the user as a message."""


def campus_now():
    """The time on campus (bookings are stored in campus time, not UTC)."""
    return utc_now() + timedelta(hours=current_app.config.get("CAMPUS_UTC_OFFSET_HOURS", 2))


def active_rooms():
    return db.session.scalars(db.select(Room).where(Room.active.is_(True)).order_by(Room.kind, Room.name)).all()


def clashes(room_id, start_at, end_at, ignore_id=None):
    """Active bookings of this room that overlap the time slot."""
    query = db.select(Booking).where(
        Booking.room_id == room_id, Booking.status.in_(ACTIVE_STATUSES),
        Booking.start_at < end_at, Booking.end_at > start_at)
    if ignore_id is not None:
        query = query.where(Booking.id != ignore_id)
    return db.session.scalars(query).all()


def parse_slot(day, start, end):
    """Turn 'YYYY-MM-DD', 'HH:MM', 'HH:MM' into two datetimes, or raise BookingError."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day or ""):
        raise BookingError("Choose a valid date.")
    if not (re.fullmatch(r"[0-9]{2}:(00|30)", start or "") and re.fullmatch(r"[0-9]{2}:(00|30)", end or "")):
        raise BookingError("Times must be on the hour or half hour (for example 09:00 or 14:30).")
    try:
        start_at = datetime.strptime(f"{day} {start}", "%Y-%m-%d %H:%M")
        end_at = datetime.strptime(f"{day} {end}", "%Y-%m-%d %H:%M")
    except ValueError:
        raise BookingError("Choose a valid date and time.") from None
    return start_at, end_at


def check_rules(start_at, end_at, now):
    if end_at <= start_at:
        raise BookingError("The end time must be after the start time.")
    if end_at - start_at > timedelta(hours=MAX_HOURS):
        raise BookingError(f"A booking can be at most {MAX_HOURS} hours.")
    if start_at.hour < OPEN_HOUR or (end_at.hour, end_at.minute) > (CLOSE_HOUR, 0):
        raise BookingError(f"Rooms can be booked between {OPEN_HOUR:02d}:00 and {CLOSE_HOUR:02d}:00.")
    if start_at < now:
        raise BookingError("You cannot book a time in the past.")
    if start_at.date() > (now + timedelta(days=MAX_DAYS_AHEAD)).date():
        raise BookingError(f"You can book at most {MAX_DAYS_AHEAD} days ahead.")


def book_room(user, room_id, day, start, end, purpose, now=None):
    """Create a booking, making sure no other active booking takes the same slot."""
    room = db.session.get(Room, int(room_id)) if re.fullmatch(r"[0-9]{1,9}", room_id or "") else None
    if room is None or not room.active:
        raise BookingError("Choose a room that can be booked.")
    start_at, end_at = parse_slot(day, start, end)
    check_rules(start_at, end_at, now or campus_now())
    purpose = (purpose or "").strip()
    if not PURPOSE_MIN <= len(purpose) <= PURPOSE_MAX:
        raise BookingError(f"Describe the purpose in {PURPOSE_MIN}-{PURPOSE_MAX} characters.")
    if clashes(room.id, start_at, end_at):
        raise BookingError(f"{room.name} is already booked at that time. Choose another time or room.")
    booking = Booking(room=room, user_id=user.id, start_at=start_at, end_at=end_at,
                      purpose=purpose, status="confirmed")
    db.session.add(booking)
    db.session.flush()            # our row is written (and the database is locked for other writers)
    if clashes(room.id, start_at, end_at, ignore_id=booking.id):
        db.session.rollback()     # someone else booked the same slot a moment earlier
        raise BookingError(f"{room.name} was just booked by someone else. Choose another time or room.")
    db.session.commit()
    return booking


def cancel_booking(booking, user, now=None):
    if booking.user_id != user.id and user.role != "admin":
        raise PermissionError("You can only cancel your own bookings.")
    if booking.status not in ACTIVE_STATUSES:
        raise BookingError("This booking is not active any more.")
    if booking.start_at <= (now or campus_now()):
        raise BookingError("Bookings that already started cannot be cancelled.")
    booking.status = "cancelled"
    db.session.commit()


# ---- pages -----------------------------------------------------------------

@bp.get("/bookings")
@login_required
def bookings():
    now = campus_now()
    mine = db.session.scalars(db.select(Booking).where(Booking.user_id == current_user.id)
                              .order_by(Booking.start_at.desc()).limit(30)).all()
    return render_template("booking/index.html", rooms=active_rooms(), mine=mine, now=now,
                           today=now.date().isoformat(), open_hour=OPEN_HOUR, close_hour=CLOSE_HOUR,
                           max_hours=MAX_HOURS, max_days=MAX_DAYS_AHEAD)


@bp.post("/bookings")
@login_required
def create_booking():
    form = request.form
    try:
        booking = book_room(current_user, form.get("room_id"), form.get("day"), form.get("start"),
                            form.get("end"), form.get("purpose"))
    except BookingError as error:
        flash(str(error), "danger")
    else:
        flash(f"{booking.room.name} booked for {booking.start_at:%Y-%m-%d %H:%M}–{booking.end_at:%H:%M}.",
              "success")
    return redirect(url_for("member5_platform.bookings"))


@bp.post("/bookings/<int:booking_id>/cancel")
@login_required
def cancel(booking_id):
    if booking_id > 9223372036854775807:
        abort(404)
    booking = db.get_or_404(Booking, booking_id)
    if booking.user_id != current_user.id and current_user.role != "admin":
        abort(404)                       # do not reveal other people's bookings
    try:
        cancel_booking(booking, current_user)
    except BookingError as error:
        flash(str(error), "danger")
    else:
        flash("Booking cancelled.", "success")
    return redirect(url_for("member5_platform.bookings"))


def require_admin():
    if not current_user.is_authenticated or current_user.role != "admin":
        abort(403)


@bp.get("/admin/rooms")
@login_required
def list_rooms():
    require_admin()
    rooms = db.session.scalars(db.select(Room).order_by(Room.kind, Room.name)).all()
    return render_template("booking/rooms.html", rooms=rooms, kinds=ROOM_KINDS)


@bp.post("/admin/rooms")
@login_required
def add_room():
    require_admin()
    name = " ".join(request.form.get("name", "").split())
    building = " ".join(request.form.get("building", "").split())
    kind = request.form.get("kind", "")
    capacity = request.form.get("capacity", "")
    if not 2 <= len(name) <= 80:
        flash("A room name needs 2-80 characters.", "danger")
    elif len(building) > 80:
        flash("The building name can be at most 80 characters.", "danger")
    elif kind not in ROOM_KINDS:
        flash("Choose room or lab.", "danger")
    elif not re.fullmatch(r"[0-9]{1,3}", capacity) or not 1 <= int(capacity) <= 500:
        flash("Capacity must be a number from 1 to 500.", "danger")
    else:
        db.session.add(Room(name=name, building=building, kind=kind, capacity=int(capacity)))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(f"{name} already exists.", "warning")
        else:
            flash(f"{name} added.", "success")
    return redirect(url_for("member5_platform.list_rooms"))


@bp.post("/admin/rooms/<int:room_id>/toggle")
@login_required
def toggle_room(room_id):
    require_admin()
    if room_id > 9223372036854775807:
        abort(404)
    room = db.get_or_404(Room, room_id)
    room.active = not room.active
    db.session.commit()
    flash(f"{room.name} can {'now' if room.active else 'no longer'} be booked.", "success")
    return redirect(url_for("member5_platform.list_rooms"))


@click.command("seed-rooms")
@with_appcontext
def seed_rooms_command():
    """Add demo rooms and labs (skips the ones that already exist)."""
    demo = [("Lecture Hall A", "Building A", "room", 120), ("Meeting Room 2.14", "Building B", "room", 12),
            ("Computer Lab 1", "Building C", "lab", 30), ("Chemistry Lab", "Science Building", "lab", 24)]
    added = 0
    for name, building, kind, capacity in demo:
        if db.session.scalar(db.select(Room).where(Room.name == name)) is None:
            db.session.add(Room(name=name, building=building, kind=kind, capacity=capacity))
            added += 1
    db.session.commit()
    click.echo(f"{added} room(s) added.")