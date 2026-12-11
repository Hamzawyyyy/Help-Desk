import pytest
from sqlalchemy import text, inspect
from app import db
from app.models import Ticket, User
from app.member2_auth.models import Department, profile_for, set_setting
from app.member5_platform.booking import Room, Booking
from app.member5_platform.migrations import upgrade
from app.member4_workflow.models import TicketHistory
from conftest import post_form
from test_tickets import users, login, create


@pytest.fixture
def campus(app):
    with app.app_context():
        it, library = Department(name="IT Services"), Department(name="Library")
        room = Room(name="Lab A", building="North", kind="lab", capacity=20)
        inactive = Room(name="Old room", building="South", active=False)
        db.session.add_all([it, library, room, inactive])
        db.session.commit()
        return {"it": it.id, "library": library.id, "room": room.id, "inactive": inactive.id}


def newest(app):
    with app.app_context():
        ticket = db.session.scalar(db.select(Ticket).order_by(Ticket.id.desc()))
        return ticket.id


def test_create_edit_display_and_history(client, app, users, campus):
    login(client, "owner")
    response = create(client, department_id=campus["it"], room_id=campus["room"])
    assert response.status_code == 302
    ticket_id = newest(app)
    with app.app_context():
        ticket = db.session.get(Ticket, ticket_id)
        assert ticket.department_id == campus["it"] and ticket.room_id == campus["room"]
        assert ticket.building == "North" and ticket.creator_id == users["owner"]
        assert db.session.scalar(db.select(db.func.count(Booking.id))) == 0
    detail = client.get(response.location).data
    assert b"IT Services" in detail and b"North" in detail and b"Lab A" in detail
    edit_url = f"/tickets/{ticket_id}/edit"
    page = client.get(edit_url)
    assert f'value="{campus["it"]}" selected'.encode() in page.data
    values = {"title": "Changed", "description": "Still here", "category": "General", "priority": "High",
              "department_id": campus["library"], "room_id": "", "building": "South"}
    assert post_form(client, edit_url, values).status_code == 302
    with app.app_context():
        ticket = db.session.get(Ticket, ticket_id)
        assert ticket.department_id == campus["library"] and ticket.room_id is None
        assert ticket.building == "South" and ticket.status == "Open"
        fields = set(db.session.scalars(db.select(TicketHistory.field).where(TicketHistory.ticket_id == ticket_id)))
        assert {"department", "room", "building"} <= fields
    values.update(department_id="", room_id="", building="")
    assert post_form(client, edit_url, values).status_code == 302
    with app.app_context():
        ticket = db.session.get(Ticket, ticket_id)
        assert ticket.department_id is None and ticket.room_id is None and ticket.building == ""


@pytest.mark.parametrize("field,value", [
    ("department_id", "99999"), ("department_id", "-1"), ("department_id", "١"),
    ("department_id", "9" * 100), ("room_id", "99999"), ("room_id", "abc"),
    ("building", "Unknown building"),
])
def test_invalid_choices_do_not_persist(client, app, users, campus, field, value):
    login(client, "owner")
    response = create(client, **{field: value})
    assert response.status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Ticket.id))) == 0
    assert b"Printer offline" in response.data


def test_room_building_mismatch_and_inactive_room(client, app, users, campus):
    login(client, "owner")
    assert create(client, room_id=campus["room"], building="South").status_code == 400
    assert create(client, room_id=campus["inactive"]).status_code == 400
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Ticket.id))) == 0


def test_homepage_preselection_and_invalid_query(client, users, campus):
    login(client, "owner")
    assert f'/tickets/new?department_id={campus["it"]}'.encode() in client.get("/").data
    response = client.get(f'/tickets/new?department_id={campus["it"]}')
    assert response.status_code == 200
    assert f'value="{campus["it"]}" selected'.encode() in response.data
    assert client.get("/tickets/new?department_id=99999").status_code == 400


def test_department_drives_auto_assignment(client, app, users, campus):
    with app.app_context():
        technician = User(username="z_library", email="library@example.test", role="support")
        technician.set_password("test-password")
        db.session.add(technician)
        db.session.flush()
        profile_for(technician).department_id = campus["library"]
        set_setting("auto_assign", "on")
        db.session.commit()
        tech_id = technician.id
    login(client, "owner")
    assert create(client, department_id=campus["library"]).status_code == 302
    with app.app_context():
        ticket = db.session.scalar(db.select(Ticket))
        assert ticket.assigned_to_id == tech_id  # ordinary alphabetical choice would be agent


def test_edit_permissions_and_invalid_edit_keep_location(client, app, users, campus):
    login(client, "owner")
    create(client, department_id=campus["it"], room_id=campus["room"])
    ticket_id = newest(app)
    values = {"title": "Changed", "description": "text", "category": "General", "priority": "Low",
              "department_id": "99999"}
    assert post_form(client, f"/tickets/{ticket_id}/edit", values).status_code == 400
    post_form(client, "/auth/logout")
    login(client, "other")
    assert post_form(client, f"/tickets/{ticket_id}/edit", values).status_code == 404
    with app.app_context():
        ticket = db.session.get(Ticket, ticket_id)
        assert ticket.department_id == campus["it"] and ticket.room_id == campus["room"]
        assert ticket.title == "Printer offline"


def test_migration_upgrades_existing_ticket_and_repeats(app):
    with app.app_context():
        db.drop_all()
        with db.engine.begin() as conn:
            User.__table__.create(conn)
            conn.execute(text("INSERT INTO user (id,username,email,password_hash,role) VALUES (1,'kept','kept@test.test','unused','user')"))
            conn.execute(text("CREATE TABLE ticket (id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL, description TEXT NOT NULL, category VARCHAR(30) NOT NULL, priority VARCHAR(10) NOT NULL, status VARCHAR(20) NOT NULL, creator_id INTEGER NOT NULL, assigned_to_id INTEGER, created_at DATETIME, updated_at DATETIME)"))
            conn.execute(text("INSERT INTO ticket VALUES (1,'Old ticket','kept description','General','Low','Open',1,NULL,'2026-01-01','2026-01-01')"))
        assert "0005_ticket_department" in upgrade()
        assert upgrade() == []
        ticket = db.session.get(Ticket, 1)
        assert ticket.title == "Old ticket" and ticket.description == "kept description"
        assert ticket.department_id is None and ticket.room_id is None and ticket.building == ""
        assert "ix_ticket_department_id" in {x["name"] for x in inspect(db.engine).get_indexes("ticket")}
