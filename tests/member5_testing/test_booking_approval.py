"""Member 5 — tests for booking approval and the room calendar."""
from datetime import datetime, timedelta
import pytest
from sqlalchemy import inspect, text
from app import db
from app.models import User
from app.member5_platform import booking as booking_module
from app.member5_platform.booking import Booking, BookingError, Room, book_room, decide, week_start
from app.member5_platform.migrations import upgrade
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)

NOW = datetime(2026, 12, 7, 10, 0)
TOMORROW = "2026-12-08"


def add_room(app, name="Computer Lab 1", needs_approval=True, kind="lab"):
    with app.app_context():
        room = Room(name=name, building="Building C", kind=kind, capacity=30, needs_approval=needs_approval)
        db.session.add(room)
        db.session.commit()
        return room.id


def day_after_tomorrow(app):
    with app.test_request_context():
        return (booking_module.campus_now() + timedelta(days=2)).date().isoformat()


def book(client, room_id, day, start="10:00", end="11:00", purpose="Lab practice"):
    return post_form(client, "/bookings", {"room_id": str(room_id), "day": day, "start": start,
                                           "end": end, "purpose": purpose})


def only_booking(app):
    with app.app_context():
        db.session.remove()
        item = db.session.scalar(db.select(Booking))
        return item.id, item.status, item.decision_note, item.decided_by.username if item.decided_by else None


def test_lab_booking_waits_for_approval_and_holds_the_slot(client, app, users):
    room_id = add_room(app)
    day = day_after_tomorrow(app)
    login(client, "owner")
    response = book(client, room_id, day)
    page = client.get(response.location).data
    assert b"Request sent: Computer Lab 1" in page and b"booking-pending" in page
    assert only_booking(app)[1] == "pending"
    post_form(client, "/auth/logout")
    login(client, "other")
    response = book(client, room_id, day, "10:30", "11:30")
    assert b"already booked at that time" in client.get(response.location).data


def test_staff_approve_with_optional_note(client, app, users):
    room_id = add_room(app)
    login(client, "owner")
    book(client, room_id, day_after_tomorrow(app))
    booking_id = only_booking(app)[0]
    post_form(client, "/auth/logout")
    login(client, "agent")
    page = client.get("/bookings/requests").data
    assert b"Requested by <strong>owner</strong>" in page and b"Lab practice" in page
    assert b'id="waiting-count">1<' in client.get("/bookings").data
    response = post_form(client, f"/bookings/{booking_id}/decision", {"decision": "approve", "note": ""})
    assert b"Booking approved: Computer Lab 1" in client.get(response.location).data
    assert only_booking(app)[1:] == ("confirmed", "", "agent")
    assert b"No booking requests are waiting" in client.get("/bookings/requests").data


def test_reject_needs_a_note_and_frees_the_slot(client, app, users):
    room_id = add_room(app)
    day = day_after_tomorrow(app)
    login(client, "owner")
    book(client, room_id, day)
    booking_id = only_booking(app)[0]
    post_form(client, "/auth/logout")
    login(client, "admin")
    response = post_form(client, f"/bookings/{booking_id}/decision", {"decision": "reject", "note": "no"})
    assert b"Tell the person why" in client.get(response.location).data
    assert only_booking(app)[1] == "pending"
    post_form(client, f"/bookings/{booking_id}/decision", {"decision": "reject", "note": "Lab closed for cleaning"})
    assert only_booking(app)[1:] == ("rejected", "Lab closed for cleaning", "admin")
    post_form(client, "/auth/logout")
    login(client, "owner")
    assert b"Lab closed for cleaning" in client.get("/bookings").data       # the requester sees why
    book(client, room_id, day)                                                # slot is free again
    with app.app_context():
        assert db.session.query(Booking).filter_by(status="pending").count() == 1


def test_nobody_decides_on_their_own_booking(client, app, users):
    room_id = add_room(app)
    login(client, "agent")
    book(client, room_id, day_after_tomorrow(app))
    booking_id = only_booking(app)[0]
    assert b"another staff member has to decide" in client.get("/bookings/requests").data
    response = post_form(client, f"/bookings/{booking_id}/decision", {"decision": "approve"})
    assert b"your own booking" in client.get(response.location).data
    assert only_booking(app)[1] == "pending"


@pytest.mark.parametrize("decision", ["", "maybe", "APPROVE"])
def test_unknown_decision_is_refused(client, app, users, decision):
    room_id = add_room(app)
    login(client, "owner")
    book(client, room_id, day_after_tomorrow(app))
    booking_id = only_booking(app)[0]
    post_form(client, "/auth/logout")
    login(client, "agent")
    response = post_form(client, f"/bookings/{booking_id}/decision", {"decision": decision})
    assert b"Choose approve or reject" in client.get(response.location).data
    assert only_booking(app)[1] == "pending"


def test_decision_rules(app, users):
    room_id = add_room(app)
    open_room = add_room(app, "Meeting Room", needs_approval=False, kind="room")
    with app.test_request_context():
        owner, agent = db.session.get(User, users["owner"]), db.session.get(User, users["agent"])
        pending = book_room(owner, str(room_id), TOMORROW, "10:00", "11:00", "Practice", now=NOW)
        confirmed = book_room(owner, str(open_room), TOMORROW, "10:00", "11:00", "Meeting", now=NOW)
        assert confirmed.status == "confirmed"
        with pytest.raises(PermissionError):
            decide(pending, db.session.get(User, users["other"]), True, now=NOW)
        with pytest.raises(BookingError, match="not waiting"):
            decide(confirmed, agent, True, now=NOW)
        with pytest.raises(BookingError, match="already started"):
            decide(pending, agent, True, now=pending.start_at)
        with pytest.raises(BookingError, match="at most 200"):
            decide(pending, agent, True, "x" * 201, now=NOW)


def test_users_cannot_see_or_decide_requests(client, app, users):
    room_id = add_room(app)
    login(client, "owner")
    book(client, room_id, day_after_tomorrow(app))
    booking_id = only_booking(app)[0]
    assert client.get("/bookings/requests").status_code == 403
    assert post_form(client, f"/bookings/{booking_id}/decision", {"decision": "approve"}).status_code == 403
    assert b"Booking requests" not in client.get("/bookings").data


def test_pending_booking_can_be_cancelled(client, app, users):
    room_id = add_room(app)
    login(client, "owner")
    book(client, room_id, day_after_tomorrow(app))
    booking_id = only_booking(app)[0]
    post_form(client, f"/bookings/{booking_id}/cancel")
    assert only_booking(app)[1] == "cancelled"


def test_admin_switches_approval_and_adds_lab(client, app, users):
    room_id = add_room(app, "Seminar Room", needs_approval=False, kind="room")
    login(client, "admin")
    response = post_form(client, f"/admin/rooms/{room_id}/approval")
    assert b"now need approval" in client.get(response.location).data
    post_form(client, "/admin/rooms", {"name": "Physics Lab", "building": "", "kind": "lab",
                                       "capacity": "20", "needs_approval": "on"})
    with app.app_context():
        assert db.session.get(Room, room_id).needs_approval is True
        assert db.session.scalar(db.select(Room).where(Room.name == "Physics Lab")).needs_approval is True
    post_form(client, "/auth/logout")
    login(client, "agent")
    assert post_form(client, f"/admin/rooms/{room_id}/approval").status_code == 403


def test_calendar_shows_the_week(client, app, users):
    room_id = add_room(app, "Meeting Room", needs_approval=False, kind="room")
    lab_id = add_room(app)
    day = day_after_tomorrow(app)
    login(client, "owner")
    book(client, room_id, day, "09:00", "10:30", "Secret project")
    book(client, lab_id, day, "12:00", "13:00", "Chemistry practice")
    page = client.get(f"/bookings/calendar?room={room_id}&week={day}").data
    assert b"09:00\xe2\x80\x9310:30" in page and b"Secret project" in page        # own booking: details
    assert b"Chemistry practice" not in page                                    # other room not shown
    post_form(client, "/auth/logout")
    login(client, "other")
    page = client.get(f"/bookings/calendar?room={room_id}&week={day}").data
    assert b"09:00\xe2\x80\x9310:30" in page and b"Booked" in page
    assert b"Secret project" not in page and b"owner" not in page                # privacy for others
    page = client.get(f"/bookings/calendar?room={lab_id}&week={day}").data
    assert b"Requested" in page and b"booking-pending" in page
    post_form(client, "/auth/logout")
    login(client, "agent")
    assert b"Secret project" in client.get(f"/bookings/calendar?room={room_id}&week={day}").data


@pytest.mark.parametrize("room, week", [("abc", "x"), ("²", "2026-02-30"), ("999", "١٢"), ("", "")])
def test_calendar_handles_bad_values(client, app, users, room, week):
    add_room(app)
    login(client, "owner")
    response = client.get(f"/bookings/calendar?room={room}&week={week}")
    assert response.status_code == 200 and b"Computer Lab 1" in response.data


def test_calendar_without_rooms(client, users):
    login(client, "owner")
    assert b"No rooms can be booked yet." in client.get("/bookings/calendar").data


def test_week_start_is_monday():
    today = datetime(2026, 12, 9).date()                    # a Wednesday
    assert week_start("", today).isoformat() == "2026-12-07"
    assert week_start("2026-12-13", today).isoformat() == "2026-12-07"
    assert week_start("2026-12-14", today).isoformat() == "2026-12-14"
    assert week_start("bad", today).isoformat() == "2026-12-07"


def test_migration_adds_approval_columns_to_an_old_database(app):
    with app.app_context():
        db.metadata.tables["booking"].drop(db.engine)
        db.metadata.tables["room"].drop(db.engine)
        with db.engine.begin() as conn:                     # the tables as they were in Feature 2
            conn.execute(text("CREATE TABLE room (id INTEGER PRIMARY KEY, name VARCHAR(80) NOT NULL UNIQUE, "
                              "building VARCHAR(80) NOT NULL, kind VARCHAR(10) NOT NULL, "
                              "capacity INTEGER NOT NULL, active BOOLEAN NOT NULL)"))
            conn.execute(text("CREATE TABLE booking (id INTEGER PRIMARY KEY, room_id INTEGER NOT NULL, "
                              "user_id INTEGER NOT NULL, start_at DATETIME NOT NULL, end_at DATETIME NOT NULL, "
                              "purpose VARCHAR(200) NOT NULL, status VARCHAR(20) NOT NULL, created_at DATETIME NOT NULL)"))
            conn.execute(text("INSERT INTO room VALUES (1, 'Old Lab', '', 'lab', 20, 1), (2, 'Old Room', '', 'room', 9, 1)"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS schema_migration (id VARCHAR(80) PRIMARY KEY, "
                              "description VARCHAR(200) NOT NULL, applied_at DATETIME NOT NULL)"))
            conn.execute(text("INSERT INTO schema_migration VALUES ('0001_baseline', '', '2026-12-01'), "
                              "('0002_ticket_indexes', '', '2026-12-01')"))
        assert upgrade()[0] == "0003_booking_approval"          # later migrations may follow it
        columns = {c["name"] for c in inspect(db.engine).get_columns("booking")}
        assert {"decided_by_id", "decided_at", "decision_note"} <= columns
        db.session.remove()
        assert db.session.get(Room, 1).needs_approval is True and db.session.get(Room, 2).needs_approval is False