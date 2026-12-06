"""Member 2 — tests for technician teams, the workload page and auto-assignment."""
from app import db
from app.models import Ticket, User
from app.member2_auth.models import AuditLog, Department, profile_for
from app.member2_auth.teams import pick_technician
from conftest import post_form
from test_tickets import users, login, create  # noqa: F401  (shared fixtures from Member 3's tests)


def add_technician(app, username):
    with app.app_context():
        user = User(username=username, email=f"{username}@example.test", role="support")
        user.set_password("test-password")
        db.session.add(user)
        db.session.commit()
        return user.id


def add_ticket(app, users, assigned, status="Open"):
    with app.app_context():
        db.session.add(Ticket(title="Busy", description="x", category="General", priority="Low",
                              status=status, creator_id=users["owner"], assigned_to_id=assigned))
        db.session.commit()


def newest_ticket_agent(app):
    with app.app_context():
        db.session.remove()
        ticket = db.session.scalar(db.select(Ticket).order_by(Ticket.id.desc()))
        return ticket.assigned_to.username if ticket.assigned_to else None


def turn_on(client):
    login(client, "admin")
    post_form(client, "/admin/workload/auto-assign", {"enabled": "on"})
    post_form(client, "/auth/logout")


def test_auto_assignment_is_off_by_default(client, app, users):
    login(client, "owner")
    create(client)
    assert newest_ticket_agent(app) is None


def test_new_request_goes_to_least_busy_technician(client, app, users):
    second = add_technician(app, "zara")
    add_ticket(app, users, users["agent"])                     # agent already has 1 open request
    add_ticket(app, users, second, status="Resolved")          # resolved work does not count
    turn_on(client)
    login(client, "owner")
    create(client)
    assert newest_ticket_agent(app) == "zara"
    create(client)                                             # now both have 1 → alphabetical
    assert newest_ticket_agent(app) == "agent"


def test_department_team_is_preferred(app, users):
    library_tech = add_technician(app, "zed")
    with app.app_context():
        library = Department(name="Library")
        db.session.add(library)
        db.session.flush()
        profile_for(db.session.get(User, library_tech)).department = library
        db.session.commit()
        assert pick_technician(db.session, library.id).username == "zed"
        assert pick_technician(db.session).username == "agent"
        assert pick_technician(db.session, 999).username == "agent"   # empty team → anyone


def test_deactivated_technicians_are_skipped(client, app, users):
    login(client, "admin")
    post_form(client, f"/admin/users/{users['agent']}/deactivate")
    with app.app_context():
        assert pick_technician(db.session) is None
    post_form(client, "/admin/workload/auto-assign", {"enabled": "on"})
    post_form(client, "/auth/logout")
    login(client, "owner")
    create(client)
    assert newest_ticket_agent(app) is None


def test_workload_page(client, app, users):
    add_ticket(app, users, users["agent"])
    add_ticket(app, users, users["agent"], status="In Progress")
    login(client, "admin")
    page = client.get("/admin/workload").data
    assert b"Technician workload" in page and b"agent" in page and b"OFF" in page
    assert b"<td>1</td>\n<td>1</td>\n<td>0</td>" in page


def test_admin_sets_technician_team_and_toggle_is_logged(client, app, users):
    with app.app_context():
        db.session.add(Department(name="Facilities"))
        db.session.commit()
        department_id = db.session.scalar(db.select(Department.id))
    login(client, "admin")
    post_form(client, f"/admin/workload/{users['agent']}/department", {"department_id": str(department_id)})
    post_form(client, "/admin/workload/auto-assign", {"enabled": "on"})
    assert b"ON" in client.get("/admin/workload").data
    with app.app_context():
        assert profile_for(db.session.get(User, users["agent"])).department.name == "Facilities"
        assert [a.action for a in db.session.scalars(db.select(AuditLog))] == ["team_changed", "auto_assign_on"]


def test_team_only_for_technicians(client, users):
    login(client, "admin")
    assert post_form(client, f"/admin/workload/{users['owner']}/department", {"department_id": ""}).status_code == 404


def test_only_admin_sees_workload(client, users):
    login(client, "agent")
    assert client.get("/admin/workload").status_code == 403
    assert post_form(client, "/admin/workload/auto-assign", {"enabled": "on"}).status_code == 403


def test_unusual_department_values_show_validation_message(client, users):
    login(client, "admin")
    for value in ("²", "١٢", "abc", "-1", "9999999999"):
        response = post_form(client, f"/admin/workload/{users['agent']}/department", {"department_id": value})
        assert response.status_code == 302
        assert b"Choose a valid department." in client.get(response.location).data


def test_technician_cannot_change_own_team_from_profile(client, app, users):
    with app.app_context():
        it, library = Department(name="IT Services"), Department(name="Library")
        db.session.add_all([it, library])
        db.session.flush()
        profile_for(db.session.get(User, users["agent"])).department = it
        db.session.commit()
        it_id, library_id = it.id, library.id
    login(client, "agent")
    page = client.get("/profile").data
    assert b'name="department_id"' not in page and b"managed by an admin" in page
    for value in (str(library_id), ""):                         # switch team, or leave all teams
        response = post_form(client, "/profile", {"user_type": "staff", "university_id": "T-1",
                                                  "phone": "", "department_id": value})
        assert b"managed by an admin" in client.get(response.location).data
    post_form(client, "/profile", {"user_type": "staff", "university_id": "T-2", "phone": ""})
    with app.app_context():
        db.session.remove()
        profile = profile_for(db.session.get(User, users["agent"]))
        assert profile.department_id == it_id                    # team unchanged
        assert profile.university_id == "T-2"                    # other details still save
        assert not db.session.scalars(db.select(AuditLog)).all()  # nothing bypassed the audited route        