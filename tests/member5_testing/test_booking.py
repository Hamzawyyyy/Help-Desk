"""Member 5 — tests for room and lab booking."""
from datetime import datetime, timedelta
import pytest
from app import db
from app.models import User
from app.member5_platform import booking as booking_module
from app.member5_platform.booking import Booking, BookingError, Room, book_room, clashes
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)

NOW = datetime(2026, 12, 7, 10, 0)          # a fixed "campus now" for the rule tests
TOMORROW = (NOW + timedelta(days=1)).date().isoformat()


def add_room(app, name="Meeting Room 1", kind="room", active=True):
    with app.app_context():
        room = Room(name=name, building="Building B", kind=kind, capacity=10, active=active)
        db.session.add(room)
        db.session.commit()
        return room.id


def tomorrow(app):
    with app.test_request_context():
        return (booking_module.campus_now() + timedelta(days=1)).date().isoformat()


def book(client, room_id, day, start="10:00", end="11:00", purpose="Project meeting"):
    return post_form(client, "/bookings", {"room_id": str(room_id), "day": day, "start": start,
                                           "end": end, "purpose": purpose})


def bookings_of(app):
    with app.app_context():
        db.session.remove()
        return [(b.room.name, b.user.username, b.start_at.strftime("%H:%M"), b.end_at.strftime("%H:%M"), b.status)
                for b in db.session.scalars(db.select(Booking).order_by(Booking.id))]


def test_user_books_a_room(client, app, users):
    room_id = add_room(app)
    login(client, "owner")
    day = tomorrow(app)
    response = book(client, room_id, day, "09:30", "11:00", "  Study group  ")
    assert bookings_of(app) == [("Meeting Room 1", "owner", "09:30", "11:00", "confirmed")]
    page = client.get(response.location).data
    assert f"Meeting Room 1 booked for {day} 09:30–11:00.".encode() in page
    assert b"Study group" in page and b"booking-confirmed" in page


def test_overlapping_booking_is_refused(client, app, users):
    room_id = add_room(app)
    other_room = add_room(app, "Computer Lab 1", kind="lab")
    day = tomorrow(app)
    login(client, "owner")
    book(client, room_id, day, "10:00", "12:00")
    post_form(client, "/auth/logout")
    login(client, "other")
    for start, end in (("10:00", "12:00"), ("09:00", "10:30"), ("11:30", "13:00"), ("10:30", "11:00"),
                       ("09:00", "13:00")):
        response = book(client, room_id, day, start, end)
        assert b"already booked at that time" in client.get(response.location).data
    book(client, room_id, day, "12:00", "13:00")          # touching is fine
    book(client, room_id, day, "08:00", "10:00")
    book(client, other_room, day, "10:00", "12:00")       # other room is fine
    assert len(bookings_of(app)) == 4


def test_race_between_two_bookings_is_caught(app, users, monkeypatch):
    room_id = add_room(app)
    with app.test_request_context():
        owner, other = db.session.get(User, users["owner"]), db.session.get(User, users["other"])
        book_room(owner, str(room_id), TOMORROW, "10:00", "11:00", "First", now=NOW)
        # The second person's first check ran before the first booking was saved:
        real_clashes = booking_module.clashes
        calls = []

        def stale_first_check(room, start_at, end_at, ignore_id=None):
            calls.append(ignore_id)
            return [] if ignore_id is None else real_clashes(room, start_at, end_at, ignore_id)
        monkeypatch.setattr(booking_module, "clashes", stale_first_check)
        with pytest.raises(BookingError, match="just booked by someone else"):
            book_room(other, str(room_id), TOMORROW, "10:30", "11:30", "Second", now=NOW)
        assert len(calls) == 2
        assert db.session.query(Booking).count() == 1


@pytest.mark.parametrize("day, start, end, message", [
    (TOMORROW, "11:00", "10:00", "end time must be after"),
    (TOMORROW, "10:00", "10:00", "end time must be after"),
    (TOMORROW, "08:00", "12:30", "at most 4 hours"),
    (TOMORROW, "07:00", "08:00", "between 08:00 and 20:00"),
    (TOMORROW, "19:30", "20:30", "between 08:00 and 20:00"),
    ("2026-12-07", "09:00", "09:30", "in the past"),
    ("2027-03-01", "10:00", "11:00", "60 days ahead"),
    (TOMORROW, "10:15", "11:00", "on the hour or half hour"),
    (TOMORROW, "١٠:00", "11:00", "on the hour or half hour"),
    ("2026-02-30", "10:00", "11:00", "valid date and time"),
    ("8/12/2026", "10:00", "11:00", "valid date"),
    ("", "", "", "valid date"),
])
def test_booking_rules(app, users, day, start, end, message):
    room_id = add_room(app)
    with app.test_request_context():
        owner = db.session.get(User, users["owner"])
        with pytest.raises(BookingError, match=message):
            book_room(owner, str(room_id), day, start, end, "Meeting", now=NOW)


@pytest.mark.parametrize("purpose", ["", "  ", "ab", "x" * 201])
def test_purpose_length(app, users, purpose):
    room_id = add_room(app)
    with app.test_request_context():
        owner = db.session.get(User, users["owner"])
        with pytest.raises(BookingError, match="purpose"):
            book_room(owner, str(room_id), TOMORROW, "10:00", "11:00", purpose, now=NOW)


@pytest.mark.parametrize("room_value", ["", "abc", "²", "999", "99999999999"])
def test_invalid_or_closed_rooms(app, users, room_value):
    with app.test_request_context():
        owner = db.session.get(User, users["owner"])
        with pytest.raises(BookingError, match="Choose a room"):
            book_room(owner, room_value, TOMORROW, "10:00", "11:00", "Meeting", now=NOW)


def test_switched_off_room_cannot_be_booked(app, users):
    room_id = add_room(app, active=False)
    with app.test_request_context():
        owner = db.session.get(User, users["owner"])
        with pytest.raises(BookingError, match="Choose a room"):
            book_room(owner, str(room_id), TOMORROW, "10:00", "11:00", "Meeting", now=NOW)


def test_cancel_own_future_booking_frees_the_slot(client, app, users):
    room_id = add_room(app)
    day = tomorrow(app)
    login(client, "owner")
    book(client, room_id, day)
    with app.app_context():
        booking_id = db.session.scalar(db.select(Booking.id))
    response = post_form(client, f"/bookings/{booking_id}/cancel")
    assert b"Booking cancelled." in client.get(response.location).data
    assert bookings_of(app)[0][-1] == "cancelled"
    book(client, room_id, day)                                  # the slot is free again
    assert bookings_of(app)[-1][-1] == "confirmed"
    response = post_form(client, f"/bookings/{booking_id}/cancel")
    assert b"not active any more" in client.get(response.location).data


def test_others_cannot_cancel_but_admin_can(client, app, users):
    room_id = add_room(app)
    login(client, "owner")
    book(client, room_id, tomorrow(app))
    with app.app_context():
        booking_id = db.session.scalar(db.select(Booking.id))
    post_form(client, "/auth/logout")
    for actor in ("other", "agent"):
        login(client, actor)
        assert post_form(client, f"/bookings/{booking_id}/cancel").status_code == 404
        assert b"Project meeting" not in client.get("/bookings").data
        post_form(client, "/auth/logout")
    login(client, "admin")
    post_form(client, f"/bookings/{booking_id}/cancel")
    assert bookings_of(app)[0][-1] == "cancelled"


def test_started_booking_cannot_be_cancelled(app, users):
    room_id = add_room(app)
    with app.test_request_context():
        owner = db.session.get(User, users["owner"])
        item = book_room(owner, str(room_id), TOMORROW, "10:00", "11:00", "Meeting", now=NOW)
        with pytest.raises(BookingError, match="already started"):
            booking_module.cancel_booking(item, owner, now=item.start_at + timedelta(minutes=5))


def test_admin_manages_rooms(client, app, users):
    login(client, "admin")
    response = post_form(client, "/admin/rooms", {"name": "  Lecture   Hall A ", "building": "Building A",
                                                  "kind": "room", "capacity": "120"})
    assert b"Lecture Hall A added." in client.get(response.location).data
    response = post_form(client, "/admin/rooms", {"name": "Lecture Hall A", "building": "", "kind": "room",
                                                  "capacity": "10"})
    assert b"already exists" in client.get(response.location).data
    for bad, message in (({"name": "A"}, b"2-80 characters"), ({"kind": "garage"}, b"Choose room or lab"),
                         ({"capacity": "0"}, b"from 1 to 500"), ({"capacity": "²"}, b"from 1 to 500"),
                         ({"capacity": "501"}, b"from 1 to 500"), ({"building": "x" * 81}, b"at most 80")):
        form = {"name": "Lab X", "building": "", "kind": "lab", "capacity": "20", **bad}
        assert message in client.get(post_form(client, "/admin/rooms", form).location).data
    with app.app_context():
        room_id = db.session.scalar(db.select(Room.id))
    post_form(client, f"/admin/rooms/{room_id}/toggle")
    with app.app_context():
        assert db.session.get(Room, room_id).active is False
    page = client.get("/bookings").data
    assert b"No rooms can be booked yet" in page


def test_only_admin_manages_rooms(client, users):
    login(client, "agent")
    assert client.get("/admin/rooms").status_code == 403
    assert post_form(client, "/admin/rooms", {"name": "X"}).status_code == 403
    assert post_form(client, "/admin/rooms/1/toggle").status_code == 403


def test_booking_pages_need_login(client):
    for url in ("/bookings", "/admin/rooms"):
        response = client.get(url)
        assert response.status_code == 302 and "/auth/login" in response.location


def test_menu_links(client, users):
    login(client, "owner")
    page = client.get("/bookings").data
    assert b'href="/bookings">Book a room</a>' in page and b'href="/admin/rooms"' not in page
    post_form(client, "/auth/logout")
    login(client, "admin")
    assert b'href="/admin/rooms">Rooms</a>' in client.get("/bookings").data


def test_seed_rooms_command(app):
    runner = app.test_cli_runner()
    assert "4 room(s) added." in runner.invoke(args=["seed-rooms"]).output
    assert "0 room(s) added." in runner.invoke(args=["seed-rooms"]).output


def test_clash_helper(app, users):
    room_id = add_room(app)
    with app.test_request_context():
        owner = db.session.get(User, users["owner"])
        item = book_room(owner, str(room_id), TOMORROW, "10:00", "11:00", "Meeting", now=NOW)
        assert clashes(room_id, item.start_at, item.end_at) == [item]
        assert clashes(room_id, item.start_at, item.end_at, ignore_id=item.id) == []
        assert clashes(room_id, item.end_at, item.end_at + timedelta(hours=1)) == []