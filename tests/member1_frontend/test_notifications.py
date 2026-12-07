"""Member 1 — tests for in-app notifications."""
from app import db
from app.models import Ticket
from app.member1_frontend.notifications import Notification
from app.member4_workflow import sla
from conftest import post_form
from test_tickets import users, login, create  # noqa: F401  (shared fixtures from Member 3's tests)


def new_ticket(app, users, assigned=None, hours_ago=0):
    from datetime import timedelta
    with app.app_context():
        ticket = Ticket(title="Lab PC broken", description="PC 12", category="Technical", priority="High",
                        creator_id=users["owner"], assigned_to_id=users[assigned] if assigned else None)
        db.session.add(ticket)
        db.session.commit()
        if hours_ago:
            ticket.created_at = ticket.created_at - timedelta(hours=hours_ago)
            db.session.commit()
        return ticket.id


def inbox(app, users, username):
    with app.app_context():
        db.session.remove()
        return [(n.ticket_id, n.message, n.read_at is None) for n in db.session.scalars(
            db.select(Notification).where(Notification.user_id == users[username]).order_by(Notification.id))]


def test_requester_is_told_about_staff_reply_and_status(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "Checking now"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    assert inbox(app, users, "owner") == [(ticket_id, "New reply from the support team", True),
                                          (ticket_id, "Status changed to In Progress", True)]
    assert inbox(app, users, "agent") == []                     # nobody is told about their own actions


def test_agent_is_told_about_assignment_and_requester_comment(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "admin")
    post_form(client, f"/tickets/{ticket_id}/assign", {"assigned_to_id": str(users["agent"])})
    post_form(client, "/auth/logout")
    login(client, "owner")
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "Any news?"})
    assert inbox(app, users, "agent") == [(ticket_id, "Request assigned to you: Lab PC broken", True),
                                          (ticket_id, "The requester added a comment", True)]


def test_internal_note_rating_and_escalation(client, app, users):
    ticket_id = new_ticket(app, users, assigned="agent", hours_ago=9)
    login(client, "admin")
    post_form(client, f"/tickets/{ticket_id}/notes", {"body": "Ordered a new PC"})
    with app.app_context():
        sla.escalate_overdue()
    assert [m for _, m, _ in inbox(app, users, "agent")] == [
        "New request assigned to you: Lab PC broken", "A colleague added an internal note",
        "Escalated — SLA missed: Lab PC broken"]
    assert [m for _, m, _ in inbox(app, users, "admin")] == ["Escalated — SLA missed: Lab PC broken"]
    assert all("internal note" not in m for _, m, _ in inbox(app, users, "owner"))   # notes stay private
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    post_form(client, f"/tickets/{ticket_id}/rating", {"stars": "4"})
    assert inbox(app, users, "agent")[-1][1] == "The requester rated this request 4/5"


def test_auto_assigned_request_notifies_the_technician(client, app, users):
    login(client, "admin")
    post_form(client, "/admin/workload/auto-assign", {"enabled": "on"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    create(client)
    assert [m for _, m, _ in inbox(app, users, "agent")] == ["New request assigned to you: Printer offline"]


def test_bell_shows_unread_count(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "Hi"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    page = client.get("/tickets").data
    assert b'<span class="badge bg-danger" id="unread-count">1</span>' in page
    assert b'aria-label="Notifications, 1 unread"' in page


def test_list_page_and_opening_marks_read(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "<b>hi</b>"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    page = client.get("/notifications").data
    assert f"<strong>#{ticket_id}</strong>".encode() in page and b"New reply from the support team" in page
    with app.app_context():
        note_id = db.session.scalar(db.select(Notification.id))
    response = post_form(client, f"/notifications/{note_id}/open")
    assert response.status_code == 302 and response.location.endswith(f"/tickets/{ticket_id}")
    assert inbox(app, users, "owner")[0][2] is False
    assert b'id="unread-count"' not in client.get("/tickets").data


def test_mark_all_as_read(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    response = post_form(client, "/notifications/read-all")
    assert b"Marked 2 notification(s) as read." in client.get(response.location).data
    assert all(not unread for *_, unread in inbox(app, users, "owner"))


def test_people_cannot_open_others_notifications(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "Hi"})
    with app.app_context():
        note_id = db.session.scalar(db.select(Notification.id))
    post_form(client, "/auth/logout")
    login(client, "other")
    assert post_form(client, f"/notifications/{note_id}/open").status_code == 404
    assert post_form(client, "/notifications/99999999999999999999/open").status_code == 404
    assert b"Hi" not in client.get("/notifications").data
    assert inbox(app, users, "owner")[0][2] is True             # still unread for the real owner


def test_notifications_need_login(client):
    response = client.get("/notifications")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_empty_inbox_message(client, users):
    login(client, "owner")
    assert b"You have no notifications yet." in client.get("/notifications").data


def test_deleting_a_ticket_removes_its_notifications(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/comments", {"body": "Hi"})
    with app.app_context():
        db.session.delete(db.session.get(Ticket, ticket_id))
        db.session.commit()
        assert db.session.query(Notification).count() == 0