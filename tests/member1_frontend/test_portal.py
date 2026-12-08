"""Member 1 — tests for the CampusHub portal home page and the responsive layout."""
import pytest
from app import db
from app.models import Ticket
from app.member1_frontend.portal import campus_services
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def test_home_is_the_campushub_portal(client):
    page = client.get("/").data
    assert b"<title>Home \xc2\xb7 CampusHub</title>" in page
    assert b"Campus services" in page and b"How it works" in page
    assert b"Log in to create a ticket" in page           # visitors are sent to log in first


def test_default_services_when_no_departments(app):
    with app.app_context():
        assert [s["name"] for s in campus_services()] == ["IT Services", "Facilities", "Library",
                                                          "Student Affairs"]


def test_services_come_from_departments(client, app):
    from app.member2_auth.models import Department
    with app.app_context():
        db.session.add_all([Department(name="Sports Center"), Department(name="IT Services")])
        db.session.commit()
    page = client.get("/").data
    assert b"Sports Center" in page and b"IT Services" in page
    assert b"Questions and requests for this campus service." in page    # unknown → general text
    assert b"Wi-Fi, university accounts" in page                          # known → its own text
    assert b"Facilities" not in page                                       # only real departments


def test_department_names_are_escaped(client, app):
    from app.member2_auth.models import Department
    with app.app_context():
        db.session.add(Department(name="<b>Lab</b>"))
        db.session.commit()
    page = client.get("/").data
    assert b"&lt;b&gt;Lab&lt;/b&gt;" in page and b"<b>Lab</b>" not in page


def test_logged_in_home_shows_open_request_count(client, app, users):
    with app.app_context():
        for status in ("Open", "In Progress", "Resolved"):
            db.session.add(Ticket(title="t", description="d", category="General", priority="Low",
                                  status=status, creator_id=users["owner"]))
        db.session.add(Ticket(title="t", description="d", category="General", priority="Low",
                              creator_id=users["other"]))
        db.session.commit()
    login(client, "owner")
    page = client.get("/").data
    assert b"Welcome back, <strong>owner</strong>" in page
    assert b'<strong id="open-requests">2</strong> open requests' in page
    assert page.count(b'href="/tickets/new">Create ticket</a>') >= 4     # one button per service card


def test_no_open_requests_message(client, users):
    login(client, "other")
    assert b"You have no open requests." in client.get("/").data


def test_admin_menu_lists_admin_pages(client, users):
    login(client, "admin")
    page = client.get("/tickets").data
    for link in (b'href="/admin/users"', b'href="/admin/departments"', b'href="/admin/workload"',
                 b'href="/admin/audit"', b'href="/sla"'):
        assert link in page
    assert b">Admin</a>" in page


@pytest.mark.parametrize("actor, sees_sla", [("agent", True), ("owner", False)])
def test_staff_and_user_menus(client, users, actor, sees_sla):
    login(client, actor)
    page = client.get("/tickets").data
    assert (b'href="/sla"' in page) is sees_sla
    assert b">Admin</a>" not in page and b'href="/admin/audit"' not in page


def test_active_page_is_highlighted(client, users):
    login(client, "owner")
    page = client.get("/tickets").data.decode()
    assert 'nav-link active" href="/tickets"' in page


def test_layout_is_responsive_and_accessible(client):
    page = client.get("/").data
    assert b'name="viewport" content="width=device-width, initial-scale=1"' in page
    assert b'class="skip-link" href="#main"' in page and b'<main id="main"' in page
    assert b"navbar-toggler" in page and b'aria-label="Main menu"' in page
    assert b"Powered by the HelpDesk ticket system" in page
    css = client.get("/static/css/style.css").data
    assert b"@media (max-width: 575.98px)" in css and b"prefers-reduced-motion" in css
    assert b"@media print" in css


def test_logout_still_works_from_new_menu(client, users):
    login(client, "owner")
    response = post_form(client, "/auth/logout")
    assert response.status_code == 302 and b"Log in" in client.get("/").data


def test_home_works_before_tables_exist(app):
    with app.app_context():
        db.drop_all()
    page = app.test_client().get("/")
    assert page.status_code == 200 and b"IT Services" in page.data
    with app.app_context():
        db.create_all()


def test_services_show_the_admins_icon_and_description(client, app):
    from app.member2_auth.models import Department
    with app.app_context():
        db.session.add_all([Department(name="Sports Center", icon="🏟️", description="Gym and courts."),
                            Department(name="IT Services", icon="🔐", description="Accounts and passwords.")])
        db.session.commit()
    page = client.get("/").data.decode()
    assert "🏟️" in page and "Gym and courts." in page
    assert "🔐" in page and "Accounts and passwords." in page          # the admin's text wins
    assert "Wi-Fi, university accounts" not in page and "Questions and requests" not in page


def test_service_buttons_use_create_ticket_wording(client, users):
    page = client.get("/").data
    assert b"Send a request" not in page and b"send a request" not in page
    login(client, "owner")
    page = client.get("/").data
    assert b"Send a request" not in page and b'href="/tickets/new">Create ticket</a>' in page        