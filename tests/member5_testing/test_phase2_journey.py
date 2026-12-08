"""Member 5 — Phase 2 integration test: CampusHub features of all members working together.

One story through the website, using the real demo commands:
campus profiles and auto-assignment (Member 2), SLA, internal notes and
ratings (Member 4), notifications, portal and reports (Member 1), and room
booking with approval (Member 5), on a database built by the migrations.
"""
import re
from datetime import timedelta
from app import db
from app.models import Ticket, User
from app.member1_frontend.notifications import Notification
from app.member5_platform import booking as booking_module
from app.member5_platform.migrations import MIGRATIONS, SchemaMigration
from conftest import post_form

PASSWORD = "phase2-journey-pass"


def setup_campus(app):
    runner = app.test_cli_runner()
    for args in (["db-upgrade"], ["seed-demo", "--password", PASSWORD], ["seed-campus"], ["seed-rooms"]):
        result = runner.invoke(args=args)
        assert result.exit_code == 0, (args, result.output)
    with app.app_context():
        return {u.username: u.id for u in db.session.scalars(db.select(User)).all()}


def log_in_as(client, name):
    post_form(client, "/auth/logout")
    response = post_form(client, "/auth/login", {"email": f"{name}@demo.test", "password": PASSWORD})
    assert response.status_code == 302, "login failed for " + name


def inbox(app, user_id):
    with app.app_context():
        db.session.remove()
        return [n.message for n in db.session.scalars(
            db.select(Notification).where(Notification.user_id == user_id).order_by(Notification.id))]


def test_campus_request_from_report_to_rating(client, app):
    ids = setup_campus(app)
    with app.app_context():
        assert db.session.query(SchemaMigration).count() == len(MIGRATIONS)

    # The admin switches on automatic assignment.
    log_in_as(client, "admin")
    post_form(client, "/admin/workload/auto-assign", {"enabled": "on"})

    # A student opens the portal and reports a problem; it goes straight to the technician.
    log_in_as(client, "user1")
    home = client.get("/").data
    assert b"IT Services" in home and b"You have no open requests." in home
    response = post_form(client, "/tickets/new", {"title": "Projector broken in Hall A",
                                                  "description": "No picture.", "category": "Technical",
                                                  "priority": "High"})
    ticket_id = int(re.search(r"/tickets/(\d+)", response.location).group(1))
    with app.app_context():
        assert db.session.get(Ticket, ticket_id).assigned_to_id == ids["support"]
    assert inbox(app, ids["support"]) == ["New request assigned to you: Projector broken in Hall A"]
    assert b"Service level (SLA)" in client.get(f"/tickets/{ticket_id}").data

    # The technician works on it: a private note for colleagues and a reply to the student.
    log_in_as(client, "support")
    post_form(client, f"/tickets/{ticket_id}/notes", {"body": "Bulb ordered from the supplier."})
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "A new bulb is on its way."})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})

    log_in_as(client, "user1")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"A new bulb is on its way." in page and b"Bulb ordered" not in page
    assert inbox(app, ids["user1"]) == ["New reply from the support team", "Status changed to In Progress"]

    # Time passes: the request misses its 8-hour SLA and is escalated.
    runner = app.test_cli_runner()
    assert "now looks 9 hour(s) older" in runner.invoke(args=["age-ticket", str(ticket_id), "9"]).output
    assert "1 request(s) escalated." in runner.invoke(args=["escalate-overdue"]).output
    assert "Escalated — SLA missed: Projector broken in Hall A" in inbox(app, ids["admin"])

    # The technician resolves it and the student rates the help.
    log_in_as(client, "support")
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    log_in_as(client, "user1")
    post_form(client, f"/tickets/{ticket_id}/rating", {"stars": "4", "feedback": "Slow but fixed."})
    assert inbox(app, ids["support"])[-1] == "The requester rated this request 4/5"

    # Staff numbers include it.
    log_in_as(client, "admin")
    assert b"Projector broken in Hall A" not in client.get("/sla").data      # resolved: off the SLA board
    if "member1_frontend.reports" in app.view_functions:
        page = client.get("/reports").data
        assert b'id="tile-resolved">1<' in page and b'id="tile-rating">4.0 / 5<' in page
        assert b'id="tile-sla">0%<' in page                                  # it missed its SLA


def test_student_books_a_lab_that_staff_approve(client, app):
    ids = setup_campus(app)
    with app.app_context():
        lab_id = db.session.scalar(db.select(booking_module.Room.id).where(
            booking_module.Room.name == "Computer Lab 1"))
    with app.test_request_context():
        day = (booking_module.campus_now() + timedelta(days=2)).date().isoformat()

    log_in_as(client, "user1")
    post_form(client, "/bookings", {"room_id": str(lab_id), "day": day, "start": "10:00", "end": "12:00",
                                    "purpose": "Programming project"})
    log_in_as(client, "user2")
    response = post_form(client, "/bookings", {"room_id": str(lab_id), "day": day, "start": "11:00",
                                               "end": "12:00", "purpose": "Revision"})
    assert b"already booked at that time" in client.get(response.location).data

    log_in_as(client, "support")
    with app.app_context():
        booking_id = db.session.scalar(db.select(booking_module.Booking.id))
    post_form(client, f"/bookings/{booking_id}/decision", {"decision": "approve"})

    log_in_as(client, "user1")
    assert b"booking-confirmed" in client.get("/bookings").data
    log_in_as(client, "user2")
    page = client.get(f"/bookings/calendar?room={lab_id}&week={day}").data
    assert b"10:00\xe2\x80\x9312:00" in page and b"Programming project" not in page
    assert ids["user1"] != ids["user2"]


def test_every_phase2_page_loads_for_each_role(client, app):
    setup_campus(app)
    common = ["/", "/profile", "/notifications", "/bookings", "/bookings/calendar"]
    staff = ["/sla", "/bookings/requests", "/support/my-tickets"]
    admin = ["/admin/users", "/admin/departments", "/admin/workload", "/admin/audit", "/admin/rooms"]
    if "member1_frontend.reports" in app.view_functions:
        staff.append("/reports")
    for name, urls, forbidden in (("user1", common, staff + admin), ("support", common + staff, admin),
                                  ("admin", common + staff + admin, [])):
        log_in_as(client, name)
        for url in urls:
            assert client.get(url).status_code == 200, (name, url)
        for url in forbidden:
            assert client.get(url).status_code == 403, (name, url)