import pytest
from sqlalchemy import text
from app import db
from app.models import RequestType, Ticket, User
from app.member2_auth.models import AuditLog
from app.member4_workflow.models import TicketHistory
from app.member5_platform.migrations import upgrade
from conftest import post_form
from test_tickets import users, login, create
from test_ticket_departments import campus


@pytest.fixture
def types(app, campus):
    with app.app_context():
        wifi = RequestType(name="Wi-Fi issue", department_id=campus["it"])
        library = RequestType(name="Borrowing", department_id=campus["library"])
        inactive = RequestType(name="Old IT type", department_id=campus["it"], active=False)
        db.session.add_all([wifi, library, inactive])
        db.session.commit()
        return {"wifi": wifi.id, "library": library.id, "inactive": inactive.id}


def test_create_edit_details_and_history(client, app, users, campus, types):
    login(client, "owner")
    response = create(client, department_id=campus["it"], request_type_id=types["wifi"])
    assert response.status_code == 302
    assert b"Wi-Fi issue" in client.get(response.location).data
    with app.app_context():
        ticket_id = db.session.scalar(db.select(Ticket.id))
        assert db.session.get(Ticket, ticket_id).request_type_id == types["wifi"]
    edit_url = f"/tickets/{ticket_id}/edit"
    assert f'value="{types["wifi"]}" data-department="{campus["it"]}" selected'.encode() in client.get(edit_url).data
    values = {"title": "Updated", "description": "Details", "category": "General", "priority": "High",
              "department_id": campus["library"], "request_type_id": types["library"]}
    assert post_form(client, edit_url, values).status_code == 302
    with app.app_context():
        ticket = db.session.get(Ticket, ticket_id)
        assert ticket.request_type_id == types["library"] and ticket.department_id == campus["library"]
        history = db.session.scalar(db.select(TicketHistory).where(TicketHistory.field == "request type"))
        assert history.old_value == "Wi-Fi issue" and history.new_value == "Borrowing"
    values["request_type_id"] = ""
    assert post_form(client, edit_url, values).status_code == 302
    with app.app_context():
        assert db.session.get(Ticket, ticket_id).request_type_id is None


@pytest.mark.parametrize("selected", ["999999", "abc", "-1", "١", "9" * 100])
def test_invalid_type_ids_do_not_create_tickets(client, app, users, campus, types, selected):
    login(client, "owner")
    assert create(client, department_id=campus["it"], request_type_id=selected).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Ticket.id))) == 0


def test_department_and_active_validation(client, app, users, campus, types):
    login(client, "owner")
    for values in ({"department_id": campus["it"], "request_type_id": types["library"]},
                   {"request_type_id": types["wifi"]},
                   {"department_id": campus["it"], "request_type_id": types["inactive"]}):
        assert create(client, **values).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Ticket.id))) == 0


def test_existing_inactive_type_can_be_preserved_not_newly_selected(client, app, users, campus, types):
    login(client, "owner")
    create(client, department_id=campus["it"], request_type_id=types["wifi"])
    with app.app_context():
        ticket_id = db.session.scalar(db.select(Ticket.id))
        db.session.get(RequestType, types["wifi"]).active = False
        db.session.commit()
    values = {"title": "Edited legacy", "description": "description", "category": "General", "priority": "Low"}
    url = f"/tickets/{ticket_id}/edit"
    assert post_form(client, url, values).status_code == 302
    assert b"inactive, current type" in client.get(url).data
    assert create(client, department_id=campus["it"], request_type_id=types["wifi"]).status_code == 400
    values["department_id"] = campus["library"]
    assert post_form(client, url, values).status_code == 400
    with app.app_context():
        ticket = db.session.get(Ticket, ticket_id)
        assert ticket.department_id == campus["it"] and ticket.request_type_id == types["wifi"]


def test_admin_manage_and_audit(client, app, users, campus, types):
    login(client, "admin")
    assert client.get("/admin/request-types").status_code == 200
    assert b"Request types" in client.get("/").data
    assert post_form(client, "/admin/request-types", {"name": "Laptop repair", "department_id": campus["it"]}).status_code == 302
    with app.app_context():
        new_id = db.session.scalar(db.select(RequestType.id).where(RequestType.name == "Laptop repair"))
    assert post_form(client, f"/admin/request-types/{new_id}", {"name": "Laptop support"}).status_code == 302
    with app.app_context():
        row = db.session.get(RequestType, new_id)
        assert row.name == "Laptop support" and row.active is False
        assert {"request_type_created", "request_type_updated"} <= set(db.session.scalars(db.select(AuditLog.action)))
    assert post_form(client, f"/admin/request-types/{new_id}", {"name": "Laptop support", "active": "on"}).status_code == 302
    assert post_form(client, f"/admin/request-types/{new_id}", {"name": "Moved", "department_id": campus["library"]}).status_code == 400
    with app.app_context():
        assert db.session.get(RequestType, new_id).department_id == campus["it"]


@pytest.mark.parametrize("name,department", [("", "it"), ("x" * 81, "it"), ("Wi-Fi issue", "it"), ("Valid", "missing")])
def test_admin_validation_and_duplicate_rollback(client, app, users, campus, types, name, department):
    login(client, "admin")
    before = None
    with app.app_context():
        before = db.session.scalar(db.select(db.func.count(RequestType.id)))
    assert post_form(client, "/admin/request-types", {"name": name, "department_id": campus.get(department, "99999")}).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(RequestType.id))) == before


@pytest.mark.parametrize("actor", ["owner", "agent", "unknown"])
def test_management_permissions(client, users, campus, types, actor):
    login(client, actor)
    assert client.get("/admin/request-types").status_code == 403
    assert post_form(client, "/admin/request-types", {"name": "New", "department_id": campus["it"]}).status_code == 403
    assert post_form(client, f'/admin/request-types/{types["wifi"]}', {"name": "Changed"}).status_code == 403


def test_csrf_missing_rows_and_public_choices(client, users, campus, types):
    assert client.get("/admin/request-types").status_code == 302
    login(client, "admin")
    assert client.post("/admin/request-types", data={"name": "No token"}).status_code == 400
    assert post_form(client, "/admin/request-types/999999", {"name": "Missing"}).status_code == 404
    login_page = client.get("/tickets/new")
    assert b"request-types.js" in login_page.data
    assert b"Borrowing" in login_page.data and b"Old IT type" not in login_page.data


def test_duplicate_update_rolls_back(client, app, users, campus, types):
    login(client, "admin")
    assert post_form(client, f'/admin/request-types/{types["inactive"]}', {"name": "Wi-Fi issue", "active": "on"}).status_code == 400
    with app.app_context():
        row = db.session.get(RequestType, types["inactive"])
        assert row.name == "Old IT type" and row.active is False


def test_seed_is_repeatable_and_preserves_inactive_types(app, campus, types):
    runner = app.test_cli_runner()
    first = runner.invoke(args=["seed-request-types"])
    assert first.exit_code == 0
    second = runner.invoke(args=["seed-request-types"])
    assert second.exit_code == 0 and "Added 0" in second.output
    with app.app_context():
        assert db.session.get(RequestType, types["inactive"]).active is False
        assert db.session.scalar(db.select(db.func.count(RequestType.id)).where(RequestType.name == "Wi-Fi issue")) == 1


def test_type_migration_preserves_existing_campus_ticket(app):
    with app.app_context():
        db.drop_all()
        with db.engine.begin() as conn:
            User.__table__.create(conn)
            conn.execute(text("INSERT INTO user (id,username,email,password_hash,role) VALUES (1,'kept','kept@test.test','unused','user')"))
            conn.execute(text("CREATE TABLE ticket (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, description TEXT NOT NULL, category VARCHAR(30) NOT NULL, priority VARCHAR(10) NOT NULL, status VARCHAR(20) NOT NULL, creator_id INTEGER NOT NULL, assigned_to_id INTEGER, created_at DATETIME, updated_at DATETIME, department_id INTEGER, building VARCHAR(80) NOT NULL DEFAULT '', room_id INTEGER)"))
            conn.execute(text("INSERT INTO ticket VALUES (1,'Existing','kept','General','Low','Open',1,NULL,'2026-01-01','2026-01-01',NULL,'North',NULL)"))
        assert "0006_ticket_request_type" in upgrade()
        assert upgrade() == []
        ticket = db.session.get(Ticket, 1)
        assert ticket.title == "Existing" and ticket.building == "North"
        assert ticket.request_type_id is None


def test_type_name_is_escaped_and_same_name_can_exist_in_another_department(client, app, users, campus, types):
    login(client, "admin")
    assert post_form(client, "/admin/request-types", {"name": "Wi-Fi issue", "department_id": campus["library"]}).status_code == 302
    assert post_form(client, "/admin/request-types", {"name": "<script>alert(1)</script>", "department_id": campus["it"]}).status_code == 302
    for path in ("/admin/request-types", "/tickets/new"):
        page = client.get(path).data
        assert b"<script>alert(1)</script>" not in page
        assert b"&lt;script&gt;" in page


def test_type_and_department_integrate_with_auto_assignment(client, app, users, campus, types):
    from app.member2_auth.models import profile_for, set_setting
    with app.app_context():
        profile_for(db.session.get(User, users["agent"])).department_id = campus["it"]
        set_setting("auto_assign", "on")
        db.session.commit()
    login(client, "owner")
    response = create(client, department_id=campus["it"], room_id=campus["room"], request_type_id=types["wifi"])
    assert response.status_code == 302
    with app.app_context():
        ticket = db.session.scalar(db.select(Ticket))
        assert ticket.request_type_id == types["wifi"] and ticket.assigned_to_id == users["agent"]
        assert ticket.room_id == campus["room"] and ticket.building == "North"
    post_form(client, "/auth/logout")
    login(client, "other")
    assert client.get(response.location).status_code == 404
    post_form(client, "/auth/logout")
    login(client, "agent")
    detail = client.get(response.location)
    assert detail.status_code == 200 and b"Wi-Fi issue" in detail.data
