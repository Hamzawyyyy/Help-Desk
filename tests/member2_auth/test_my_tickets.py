"""Member 2 — tests for the "My assigned tickets" page."""
from app import db
from app.models import Ticket
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def add_ticket(app, users, title, assigned=None, priority="Medium", status="Open"):
    with app.app_context():
        ticket = Ticket(title=title, description="Details", category="General", priority=priority,
                        status=status, creator_id=users["owner"],
                        assigned_to_id=users[assigned] if assigned else None)
        db.session.add(ticket)
        db.session.commit()
        return ticket.id


def test_page_requires_login(client):
    response = client.get("/support/my-tickets")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_regular_user_gets_403(client, users):
    login(client, "owner")
    assert client.get("/support/my-tickets").status_code == 403


def test_agent_sees_only_own_assigned_tickets(client, app, users):
    add_ticket(app, users, "Mine", assigned="agent")
    add_ticket(app, users, "Unassigned ticket")
    add_ticket(app, users, "Admin ticket", assigned="admin")
    login(client, "agent")
    page = client.get("/support/my-tickets").data
    assert b"Mine" in page
    assert b"Unassigned ticket" not in page and b"Admin ticket" not in page


def test_resolved_tickets_hidden_unless_requested(client, app, users):
    add_ticket(app, users, "Still open", assigned="agent")
    add_ticket(app, users, "Already done", assigned="agent", status="Resolved")
    login(client, "agent")
    page = client.get("/support/my-tickets").data
    assert b"Still open" in page and b"Already done" not in page
    page = client.get("/support/my-tickets?show=all").data
    assert b"Still open" in page and b"Already done" in page


def test_most_urgent_first(client, app, users):
    add_ticket(app, users, "Low one", assigned="agent", priority="Low")
    add_ticket(app, users, "High one", assigned="agent", priority="High")
    add_ticket(app, users, "Medium one", assigned="agent", priority="Medium")
    login(client, "agent")
    page = client.get("/support/my-tickets").data
    assert page.index(b"High one") < page.index(b"Medium one") < page.index(b"Low one")


def test_admin_can_use_the_page(client, app, users):
    add_ticket(app, users, "Admin task", assigned="admin")
    login(client, "admin")
    page = client.get("/support/my-tickets")
    assert page.status_code == 200 and b"Admin task" in page.data


def test_empty_list_message(client, users):
    login(client, "agent")
    assert b"No tickets are assigned to you" in client.get("/support/my-tickets").data


def test_menu_link_only_for_staff(client, users):
    login(client, "agent")
    assert b'href="/support/my-tickets"' in client.get("/").data
    post_form(client, "/auth/logout")
    login(client, "owner")
    assert b'href="/support/my-tickets"' not in client.get("/").data


def test_assigning_through_the_website_shows_on_the_page(client, app, users):
    ticket_id = add_ticket(app, users, "Printer jammed")
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/assign", {"assigned_to_id": str(users["agent"])})
    assert b"Printer jammed" in client.get("/support/my-tickets").data