"""Member 4 — tests for rating resolved requests and reopening them."""
from datetime import timedelta
import pytest
from app import db
from app.models import Ticket, utc_now
from app.member4_workflow import rules
from app.member4_workflow.models import TicketHistory, TicketRating
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def resolved_ticket(client, app, users, days_ago=0):
    """A request opened by 'owner' and resolved by the agent (optionally days ago)."""
    with app.app_context():
        ticket = Ticket(title="Projector broken", description="Room 204", category="Technical",
                        priority="Medium", creator_id=users["owner"])
        db.session.add(ticket)
        db.session.commit()
        ticket_id = ticket.id
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    post_form(client, "/auth/logout")
    if days_ago:
        with app.app_context():
            line = db.session.scalar(db.select(TicketHistory).where(
                TicketHistory.ticket_id == ticket_id, TicketHistory.new_value == "Resolved"))
            line.created_at = utc_now() - timedelta(days=days_ago)
            db.session.commit()
    return ticket_id


def rate(client, ticket_id, stars, feedback=""):
    return post_form(client, f"/tickets/{ticket_id}/rating", {"stars": stars, "feedback": feedback})


def reopen(client, ticket_id, reason):
    return post_form(client, f"/tickets/{ticket_id}/reopen", {"reason": reason})


def ticket_info(app, ticket_id):
    with app.app_context():
        db.session.remove()
        ticket = db.session.get(Ticket, ticket_id)
        rating = (ticket.rating.stars, ticket.rating.feedback) if ticket.rating else None
        return ticket.status, rating, [c.body for c in ticket.comments]


def test_requester_rates_resolved_request(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    assert b"Rate the support you got" in client.get(f"/tickets/{ticket_id}").data
    response = rate(client, ticket_id, "5", "  Fixed in 10 minutes, thanks!  ")
    assert ticket_info(app, ticket_id)[1] == (5, "Fixed in 10 minutes, thanks!")
    page = client.get(response.location).data
    assert b"Thank you for your feedback" in page and b"<strong>5/5</strong>" in page
    assert b"Rate the support you got" not in page        # the form disappears after rating


def test_request_can_be_rated_only_once(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    rate(client, ticket_id, "4")
    response = rate(client, ticket_id, "1")
    assert ticket_info(app, ticket_id)[1] == (4, "")
    assert b"already rated" in client.get(response.location).data


@pytest.mark.parametrize("stars", ["0", "6", "", "abc", "²", "٣", "4.5", "-1", "10"])
def test_invalid_stars_are_rejected(client, app, users, stars):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    response = rate(client, ticket_id, stars)
    assert ticket_info(app, ticket_id)[1] is None
    assert b"Choose from 1 to 5 stars" in client.get(response.location).data


def test_feedback_length_limit(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    response = rate(client, ticket_id, "3", "x" * 501)
    assert ticket_info(app, ticket_id)[1] is None
    assert b"at most 500 characters" in client.get(response.location).data


def test_unresolved_request_cannot_be_rated(client, app, users):
    with app.app_context():
        ticket = Ticket(title="t", description="d", category="General", priority="Low",
                        creator_id=users["owner"])
        db.session.add(ticket)
        db.session.commit()
        ticket_id = ticket.id
    login(client, "owner")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"Rate the support you got" not in page and b"Reopen request" not in page
    response = rate(client, ticket_id, "5")
    assert b"once it is resolved" in client.get(response.location).data
    assert ticket_info(app, ticket_id)[1] is None


@pytest.mark.parametrize("actor, code", [("agent", 403), ("admin", 403), ("other", 404)])
def test_only_requester_rates_and_reopens(client, app, users, actor, code):
    ticket_id = resolved_ticket(client, app, users)
    login(client, actor)
    assert rate(client, ticket_id, "1").status_code == code
    assert reopen(client, ticket_id, "I want it open").status_code == code
    assert ticket_info(app, ticket_id)[:2] == ("Resolved", None)


def test_requester_reopens_with_reason(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    response = reopen(client, ticket_id, "  The projector turned off again.  ")
    status, _, comments = ticket_info(app, ticket_id)
    assert status == "Open"
    assert comments == ["Reopened: The projector turned off again."]
    assert b"Request reopened" in client.get(response.location).data
    with app.app_context():
        line = db.session.scalars(db.select(TicketHistory).order_by(TicketHistory.id.desc())).first()
        assert (line.field, line.old_value, line.new_value, line.actor.username) == \
            ("status", "Resolved", "Open", "owner")


@pytest.mark.parametrize("reason", ["", "   ", "nope", "x" * 501])
def test_reopen_needs_a_reason(client, app, users, reason):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    response = reopen(client, ticket_id, reason)
    assert ticket_info(app, ticket_id)[0] == "Resolved"
    assert b"Tell us why in 5-500 characters" in client.get(response.location).data


def test_reopen_only_within_seven_days(client, app, users):
    recent = resolved_ticket(client, app, users, days_ago=6)
    old = resolved_ticket(client, app, users, days_ago=8)
    login(client, "owner")
    assert b"Reopen request" in client.get(f"/tickets/{recent}").data
    assert b"Reopen request" not in client.get(f"/tickets/{old}").data
    response = reopen(client, old, "Broken again since yesterday")
    assert ticket_info(app, old)[0] == "Resolved"
    assert b"within 7 days" in client.get(response.location).data


def test_open_request_cannot_be_reopened(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    reopen(client, ticket_id, "Broken again today")
    response = reopen(client, ticket_id, "Broken again today")
    assert b"Only resolved requests" in client.get(response.location).data
    assert ticket_info(app, ticket_id)[2] == ["Reopened: Broken again today"]


def test_reopening_clears_old_rating_so_it_can_be_rated_again(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    rate(client, ticket_id, "2")
    reopen(client, ticket_id, "Still not fixed properly")
    assert ticket_info(app, ticket_id)[1] is None
    post_form(client, "/auth/logout")
    login(client, "agent")
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Open"})   # staff reopen also clears it
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    rate(client, ticket_id, "5")
    assert ticket_info(app, ticket_id)[1] == (5, "")


def test_staff_see_rating_and_feedback_is_escaped(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    rate(client, ticket_id, "3", "<i>ok</i>")
    post_form(client, "/auth/logout")
    login(client, "agent")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"Requester rating" in page and b"<strong>3/5</strong>" in page
    assert b"&lt;i&gt;ok&lt;/i&gt;" in page and b"<i>ok</i>" not in page
    assert b"Rate the support you got" not in page


def test_can_reopen_helper(app, users):
    with app.app_context():
        ticket = Ticket(title="t", description="d", category="General", priority="Low",
                        creator_id=users["owner"], status="Resolved")
        db.session.add(ticket)
        db.session.commit()
        owner = db.session.get(type(ticket.creator), users["owner"])
        assert rules.can_reopen(ticket, owner) is True
        assert rules.can_reopen(ticket, owner, utc_now() + timedelta(days=8)) is False


def test_deleting_a_ticket_removes_its_rating(client, app, users):
    ticket_id = resolved_ticket(client, app, users)
    login(client, "owner")
    rate(client, ticket_id, "5")
    with app.app_context():
        db.session.delete(db.session.get(Ticket, ticket_id))
        db.session.commit()
        assert db.session.query(TicketRating).count() == 0