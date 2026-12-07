"""Member 4 — tests for SLA deadlines and escalation."""
from datetime import timedelta
from app import db
from app.models import Ticket, utc_now
from app.member4_workflow import sla
from app.member4_workflow.models import TicketEscalation, TicketHistory
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def new_ticket(app, users, priority="High", hours_ago=0, status="Open"):
    with app.app_context():
        ticket = Ticket(title=f"{priority} request", description="Help", category="Technical",
                        priority=priority, status=status, creator_id=users["owner"])
        db.session.add(ticket)
        db.session.commit()
        ticket.created_at = ticket.created_at - timedelta(hours=hours_ago)
        db.session.commit()
        return ticket.id


def state_of(app, ticket_id, now=None):
    with app.app_context():
        db.session.remove()
        return sla.sla_state(db.session.get(Ticket, ticket_id), now)


def test_deadline_depends_on_priority(app, users):
    with app.app_context():
        for priority, hours in (("High", 8), ("Medium", 24), ("Low", 72)):
            ticket = db.session.get(Ticket, new_ticket(app, users, priority))
            assert sla.due_at(ticket) == ticket.created_at + timedelta(hours=hours)


def test_states_on_track_due_soon_overdue(app, users):
    assert state_of(app, new_ticket(app, users, "High", hours_ago=1)) == "on_track"
    assert state_of(app, new_ticket(app, users, "High", hours_ago=7)) == "due_soon"
    assert state_of(app, new_ticket(app, users, "High", hours_ago=9)) == "overdue"
    assert state_of(app, new_ticket(app, users, "Low", hours_ago=9)) == "on_track"


def test_resolved_in_time_is_met_and_late_is_missed(client, app, users):
    quick = new_ticket(app, users, "High", hours_ago=1)
    late = new_ticket(app, users, "High", hours_ago=10)
    login(client, "agent")
    for ticket_id in (quick, late):
        post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
        post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})
    assert state_of(app, quick) == "met"
    assert state_of(app, late) == "missed"


def test_ticket_page_shows_sla(client, app, users):
    ticket_id = new_ticket(app, users, "Medium", hours_ago=30)
    login(client, "owner")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"Service level (SLA)" in page and b"Overdue" in page and b"24h" in page
    assert b"SLA board" not in page                      # the board link is for staff only


def test_escalation_marks_only_overdue_tickets_once(app, users):
    overdue = new_ticket(app, users, "High", hours_ago=9)
    fine = new_ticket(app, users, "Low", hours_ago=9)
    resolved_late = new_ticket(app, users, "High", hours_ago=20, status="Resolved")
    with app.app_context():
        assert sla.escalate_overdue() == 1
        assert sla.escalate_overdue() == 0                # running again changes nothing
        assert [e.ticket_id for e in db.session.scalars(db.select(TicketEscalation))] == [overdue]
        line = db.session.scalar(db.select(TicketHistory).where(TicketHistory.field == "escalated"))
        assert line.ticket_id == overdue and "SLA of 8h missed" in line.new_value
    assert fine and resolved_late


def test_history_shows_escalation(client, app, users):
    ticket_id = new_ticket(app, users, "High", hours_ago=9)
    with app.app_context():
        sla.escalate_overdue()
    login(client, "agent")
    page = client.get(f"/tickets/{ticket_id}").data
    assert b"Escalated: High priority, SLA of 8h missed" in page
    assert b'<span class="badge bg-danger">Escalated</span>' in page


def test_sla_board_lists_unresolved_by_deadline(client, app, users):
    later = new_ticket(app, users, "Low", hours_ago=1)
    sooner = new_ticket(app, users, "High", hours_ago=9)
    new_ticket(app, users, "High", status="Resolved")
    login(client, "agent")
    page = client.get("/sla").data.decode()
    assert page.index(f"#{sooner} ") < page.index(f"#{later} ")
    assert 'id="count-overdue">1<' in page and 'id="count-on-track">1<' in page
    assert "Escalate overdue requests" not in page        # button is for admins only


def test_admin_runs_escalation_from_board(client, app, users):
    new_ticket(app, users, "High", hours_ago=9)
    login(client, "admin")
    response = post_form(client, "/sla/escalate")
    assert b"1 overdue request(s) escalated." in client.get(response.location).data
    with app.app_context():
        assert db.session.query(TicketEscalation).count() == 1


def test_only_staff_see_board_and_only_admin_escalates(client, users):
    login(client, "owner")
    assert client.get("/sla").status_code == 403
    assert post_form(client, "/sla/escalate").status_code == 403
    post_form(client, "/auth/logout")
    login(client, "agent")
    assert client.get("/sla").status_code == 200
    assert post_form(client, "/sla/escalate").status_code == 403


def test_commands(app, users):
    ticket_id = new_ticket(app, users, "High")
    runner = app.test_cli_runner()
    assert "now looks 9 hour(s) older" in runner.invoke(args=["age-ticket", str(ticket_id), "9"]).output
    assert "1 request(s) escalated." in runner.invoke(args=["escalate-overdue"]).output
    assert runner.invoke(args=["age-ticket", "999", "5"]).exit_code != 0
    assert runner.invoke(args=["age-ticket", str(ticket_id), "0"]).exit_code != 0


def test_deleting_a_ticket_removes_its_escalation(app, users):
    ticket_id = new_ticket(app, users, "High", hours_ago=9)
    with app.app_context():
        sla.escalate_overdue(utc_now())
        db.session.delete(db.session.get(Ticket, ticket_id))
        db.session.commit()
        assert db.session.query(TicketEscalation).count() == 0