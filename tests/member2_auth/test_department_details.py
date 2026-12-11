"""Member 2 — tests for department descriptions and icons."""
import pytest
from sqlalchemy import text
from app import db
from app.member2_auth.models import AuditLog, DEFAULT_ICON, Department
from app.member5_platform.migrations import upgrade
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def departments(app):
    with app.app_context():
        db.session.remove()
        return [(d.name, d.icon, d.description) for d in db.session.scalars(db.select(Department).order_by(Department.id))]


def test_admin_adds_department_with_icon_and_description(client, app, users):
    login(client, "admin")
    response = post_form(client, "/admin/departments", {"name": "Sports Center", "icon": "🏟️",
                                                        "description": "  Gym, courts and   sports events.  "})
    assert b"Department Sports Center added." in client.get(response.location).data
    assert departments(app) == [("Sports Center", "🏟️", "Gym, courts and sports events.")]


def test_icon_and_description_are_optional(client, app, users):
    login(client, "admin")
    post_form(client, "/admin/departments", {"name": "Library"})
    assert departments(app) == [("Library", DEFAULT_ICON, "")]


@pytest.mark.parametrize("form, message", [
    ({"icon": "<script>"}, b"Choose one of the icons"),
    ({"icon": "X"}, b"Choose one of the icons"),
    ({"description": "x" * 201}, b"at most 200 characters"),
])
def test_invalid_details_are_refused(client, app, users, form, message):
    login(client, "admin")
    response = post_form(client, "/admin/departments", {"name": "Library", **form})
    assert message in client.get(response.location).data
    assert departments(app) == []


def test_admin_edits_details_and_it_is_audited(client, app, users):
    login(client, "admin")
    post_form(client, "/admin/departments", {"name": "Library"})
    with app.app_context():
        department_id = db.session.scalar(db.select(Department.id))
    response = post_form(client, f"/admin/departments/{department_id}",
                         {"icon": "📚", "description": "Books, study rooms and e-resources."})
    assert b"Library updated." in client.get(response.location).data
    assert departments(app) == [("Library", "📚", "Books, study rooms and e-resources.")]
    with app.app_context():
        line = db.session.scalar(db.select(AuditLog).where(AuditLog.action == "department_updated"))
        assert line.details == "Library" and line.actor.username == "admin"
    response = post_form(client, f"/admin/departments/{department_id}", {"icon": "nope", "description": ""})
    assert b"Choose one of the icons" in client.get(response.location).data
    assert departments(app)[0][1] == "📚"                       # nothing changed
    assert post_form(client, "/admin/departments/999", {"icon": "📚"}).status_code == 404


def test_page_shows_details_and_escapes_them(client, app, users):
    with app.app_context():
        db.session.add(Department(name="Lab", icon="🔬", description="<b>Microscopes</b>"))
        db.session.commit()
    login(client, "admin")
    page = client.get("/admin/departments").data
    assert "🔬".encode() in page and b"&lt;b&gt;Microscopes&lt;/b&gt;" in page and b"<b>Microscopes</b>" not in page


def test_only_admin_changes_departments(client, app, users):
    with app.app_context():
        db.session.add(Department(name="Library"))
        db.session.commit()
    login(client, "agent")
    assert post_form(client, "/admin/departments/1", {"icon": "📚"}).status_code == 403
    assert departments(app)[0][1] == DEFAULT_ICON


def test_seed_campus_fills_in_details(app):
    runner = app.test_cli_runner()
    runner.invoke(args=["seed-campus"])
    assert ("IT Services", "💻", "Wi-Fi, university accounts, lab computers, printers and software.") in departments(app)
    with app.app_context():
        library = db.session.scalar(db.select(Department).where(Department.name == "Library"))
        library.description = "Our own text"
        db.session.commit()
    runner.invoke(args=["seed-campus"])
    assert ("Library", "📚", "Our own text") in departments(app)          # an admin's text is kept


def test_migration_adds_details_to_an_old_department_table(app):
    with app.app_context():
        db.session.remove()
        for table in ("user_profile", "department"):
            db.metadata.tables[table].drop(db.engine)
        with db.engine.begin() as conn:                         # the table as it was before
            conn.execute(text("CREATE TABLE department (id INTEGER PRIMARY KEY, name VARCHAR(80) NOT NULL UNIQUE)"))
            conn.execute(text("INSERT INTO department VALUES (1, 'IT Services'), (2, 'Sports Center')"))
            conn.execute(text("CREATE TABLE IF NOT EXISTS schema_migration (id VARCHAR(80) PRIMARY KEY, "
                              "description VARCHAR(200) NOT NULL, applied_at DATETIME NOT NULL)"))
            conn.execute(text("INSERT INTO schema_migration VALUES ('0001_baseline', '', '2026-12-01'), "
                              "('0002_ticket_indexes', '', '2026-12-01'), ('0003_booking_approval', '', '2026-12-01')"))
        assert upgrade()[0] == "0004_department_details"  # later migrations may follow
    assert departments(app) == [("IT Services", "💻", "Wi-Fi, university accounts, lab computers, printers and software."),
                                ("Sports Center", DEFAULT_ICON, "")]