"""Member 4 — tests for internal notes (staff only)."""
import pytest
from app import db
from app.models import Ticket
from app.member4_workflow.models import InternalNote
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def new_ticket(app, users):
    with app.app_context():
        ticket = Ticket(title="Wi-Fi down", description="No signal in hall B.",
                        category="Technical", priority="High", creator_id=users["owner"])
        db.session.add(ticket)
        db.session.commit()
        return ticket.id


def notes_of(app, ticket_id):
    with app.app_context():
        db.session.remove()
        return [(n.author.username, n.body) for n in db.session.get(Ticket, ticket_id).internal_notes]


def add_note(client, ticket_id, body):
    return post_form(client, f"/tickets/{ticket_id}/notes", {"body": body})


@pytest.mark.parametrize("actor", ["agent", "admin"])
def test_staff_add_internal_notes(client, app, users, actor):
    ticket_id = new_ticket(app, users)
    login(client, actor)
    response = add_note(client, ticket_id, "  Router in hall B needs replacing.  ")
    assert notes_of(app, ticket_id) == [(actor, "Router in hall B needs replacing.")]
    page = client.get(response.location).data
    assert b"Internal note added" in page and b"Internal notes (1)" in page


def test_requester_never_sees_internal_notes(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    add_note(client, ticket_id, "Secret: user keeps unplugging the router")
    post_form(client, "/auth/logout")
    login(client, "owner")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"Secret: user keeps unplugging" not in page
    assert b"Internal notes" not in page and b"Add an internal note" not in page


@pytest.mark.parametrize("actor", ["owner", "other", "unknown"])
def test_non_staff_cannot_add_notes(client, app, users, actor):
    ticket_id = new_ticket(app, users)
    login(client, actor)
    assert add_note(client, ticket_id, "hello").status_code == 403
    assert notes_of(app, ticket_id) == []


def test_logged_out_visitor_cannot_add_notes(client, app, users):
    ticket_id = new_ticket(app, users)
    response = add_note(client, ticket_id, "hello")
    assert response.status_code == 302 and "/auth/login" in response.location
    assert notes_of(app, ticket_id) == []


@pytest.mark.parametrize("body", ["", "   ", "x" * 2001])
def test_invalid_notes_are_rejected(client, app, users, body):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    response = add_note(client, ticket_id, body)
    assert notes_of(app, ticket_id) == []
    page = client.get(response.location).data
    assert b"cannot be empty" in page or b"at most 2000" in page


def test_note_on_missing_ticket_is_404(client, users):
    login(client, "agent")
    assert add_note(client, 999, "hello").status_code == 404


def test_notes_are_escaped_and_do_not_appear_as_comments_or_history(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    add_note(client, ticket_id, "<b>bold</b>")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"&lt;b&gt;bold&lt;/b&gt;" in page and b"<b>bold</b>" not in page
    assert b"Comments (0)" in page
    with app.app_context():
        assert [h.field for h in db.session.get(Ticket, ticket_id).history] == ["created"]


def test_internal_note_needs_csrf_token(client, app, users):
    ticket_id = new_ticket(app, users)
    login(client, "agent")
    assert client.post(f"/tickets/{ticket_id}/notes", data={"body": "Hi"}).status_code == 400
    assert notes_of(app, ticket_id) == []


def test_deleting_a_ticket_removes_its_notes(app, users):
    ticket_id = new_ticket(app, users)
    with app.app_context():
        db.session.add(InternalNote(ticket_id=ticket_id, author_id=users["agent"], body="hi"))
        db.session.commit()
        db.session.delete(db.session.get(Ticket, ticket_id))
        db.session.commit()
        assert db.session.query(InternalNote).count() == 0