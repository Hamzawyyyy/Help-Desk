"""Member 1 — tests for the reports page and the CSV export."""
import csv
import io
from datetime import timedelta
import pytest
from app import db
from app.models import Ticket, utc_now
from app.member1_frontend.reports import build_report, safe_cell
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def add(app, users, title="Wi-Fi", category="Technical", priority="High", days_ago=0, assigned="agent"):
    with app.app_context():
        ticket = Ticket(title=title, description="d", category=category, priority=priority,
                        creator_id=users["owner"], assigned_to_id=users[assigned] if assigned else None)
        db.session.add(ticket)
        db.session.commit()
        if days_ago:
            ticket.created_at = utc_now() - timedelta(days=days_ago)
            db.session.commit()
        return ticket.id


def resolve(client, ticket_id):
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "In Progress"})
    post_form(client, f"/tickets/{ticket_id}/status", {"status": "Resolved"})


def report(app, days=30):
    with app.app_context():
        db.session.remove()
        result = build_report(days)
        return {key: value for key, value in result.items() if key not in ("created_tickets", "technicians")}


def test_counts_and_breakdowns(client, app, users):
    first = add(app, users, category="Technical", priority="High")
    add(app, users, category="Account", priority="Low")
    add(app, users, category="Technical", priority="Medium", days_ago=40)   # outside 30 days
    login(client, "agent")
    resolve(client, first)
    data = report(app)
    assert (data["created"], data["resolved"], data["open_now"]) == (2, 1, 2)
    assert dict((name, count) for name, count, _ in data["by_category"]) == \
        {"General": 0, "Technical": 1, "Account": 1, "Billing": 0}
    assert ("High", 1, 50) in data["by_priority"]
    assert data["sla_percent"] == 100 and data["avg_hours"] is not None
    assert report(app, 90)["created"] == 3


def test_sla_and_rating_numbers(client, app, users):
    quick, slow = add(app, users), add(app, users, title="Late")
    with app.app_context():
        db.session.get(Ticket, slow).created_at = utc_now() - timedelta(hours=20)    # High = 8h SLA
        db.session.commit()
    login(client, "agent")
    resolve(client, quick)
    resolve(client, slow)
    post_form(client, "/auth/logout")
    login(client, "owner")
    post_form(client, f"/tickets/{quick}/rating", {"stars": "5"})
    post_form(client, f"/tickets/{slow}/rating", {"stars": "2"})
    data = report(app)
    assert (data["sla_met"], data["sla_percent"]) == (1, 50)
    assert (data["rating_avg"], data["rating_count"]) == (3.5, 2)


def test_trend_has_one_entry_per_day(client, app, users):
    add(app, users)
    data = report(app, 7)
    assert len(data["trend"]) == 7 and data["trend"][-1]["created"] == 1


def test_report_page_for_staff(client, app, users):
    ticket_id = add(app, users)
    login(client, "agent")
    resolve(client, ticket_id)
    page = client.get("/reports").data
    assert b"Reports" in page and b'id="tile-created">1<' in page and b'id="tile-resolved">1<' in page
    assert b"Technicians" in page and b"<td>agent</td><td>1</td><td>1</td>" in page
    assert b"Download CSV" not in page                     # CSV is for admins only
    assert b'href="/reports"' in page                       # menu link for staff


@pytest.mark.parametrize("value, expected", [("7", b"Last 7 days</a>"), ("90", b"Last 90 days</a>"),
                                             ("abc", b"Last 30 days</a>"), ("5", b"Last 30 days</a>"),
                                             ("²", b"Last 30 days</a>")])
def test_range_choice_is_validated(client, users, value, expected):
    login(client, "admin")
    page = client.get(f"/reports?days={value}").data.decode()
    active = page.split('aria-current="page"')[1][:20]
    assert expected.decode() in active


def test_users_cannot_see_reports(client, users):
    login(client, "owner")
    assert client.get("/reports").status_code == 403
    assert client.get("/reports/export.csv").status_code == 403
    assert b'href="/reports"' not in client.get("/tickets").data


def test_support_cannot_download_csv(client, users):
    login(client, "agent")
    assert client.get("/reports/export.csv").status_code == 403


def test_admin_downloads_csv(client, app, users):
    add(app, users, title="=HYPERLINK(\"http://evil\")")
    add(app, users, title="Projector", assigned=None)
    login(client, "admin")
    response = client.get("/reports/export.csv?days=7")
    assert response.status_code == 200 and response.mimetype == "text/csv"
    assert "campushub-report-7d.csv" in response.headers["Content-Disposition"]
    rows = list(csv.reader(io.StringIO(response.data.decode())))
    assert rows[0][:3] == ["id", "created_utc", "title"] and len(rows) == 3
    assert rows[1][2].startswith("'=")                      # formula is neutralised
    assert rows[2][2] == "Projector" and rows[2][7] == "" and rows[2][9] == "on_track"


def test_safe_cell():
    assert safe_cell("=1+1") == "'=1+1" and safe_cell("@SUM") == "'@SUM" and safe_cell("-2") == "'-2"
    assert safe_cell("Hello") == "Hello" and safe_cell(None) == "" and safe_cell(5) == "5"


def test_reports_need_login(client):
    response = client.get("/reports")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_empty_report_shows_dashes(client, users):
    login(client, "admin")
    page = client.get("/reports").data
    assert b'id="tile-hours">\xe2\x80\x94<' in page and b'id="tile-rating">\xe2\x80\x94<' in page