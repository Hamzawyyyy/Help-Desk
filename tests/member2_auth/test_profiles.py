"""Member 2 — tests for campus profiles, change password and departments."""
from app import db
from app.models import User
from app.member2_auth.models import Department, UserProfile
from conftest import post_form
from test_tickets import users, login, create  # noqa: F401  (shared fixtures from Member 3's tests)


def add_department(app, name="IT Services"):
    with app.app_context():
        department = Department(name=name)
        db.session.add(department)
        db.session.commit()
        return department.id


def profile_of(app, user_id):
    with app.app_context():
        db.session.remove()
        profile = db.session.get(UserProfile, user_id)
        if profile is None:
            return None
        return (profile.user_type, profile.university_id, profile.phone,
                profile.department.name if profile.department else None)


def test_profile_requires_login(client):
    response = client.get("/profile")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_profile_page_shows_details_and_stats(client, users):
    login(client, "owner")
    create(client)
    page = client.get("/profile").data
    assert b"My profile" in page and b"owner@example.test" in page
    assert b"Requests created: <strong>1</strong>" in page


def test_staff_see_assigned_stats(client, users):
    login(client, "agent")
    assert b"Assigned to me (open)" in client.get("/profile").data
    post_form(client, "/auth/logout")
    login(client, "owner")
    assert b"Assigned to me (open)" not in client.get("/profile").data


def test_update_profile(client, app, users):
    department_id = add_department(app)
    login(client, "owner")
    response = post_form(client, "/profile", {"user_type": "staff", "university_id": "STU-2024",
                                              "phone": "+20 100 123 4567", "department_id": str(department_id)})
    assert response.status_code == 302
    assert profile_of(app, users["owner"]) == ("staff", "STU-2024", "+20 100 123 4567", "IT Services")
    assert b"Profile updated" in client.get(response.location).data


def test_invalid_profile_values_are_rejected(client, app, users):
    login(client, "owner")
    for data, message in (
        ({"user_type": "teacher", "university_id": "", "phone": "", "department_id": ""}, b"Choose student or staff"),
        ({"user_type": "student", "university_id": "bad id!", "phone": "", "department_id": ""}, b"University ID"),
        ({"user_type": "student", "university_id": "", "phone": "abc", "department_id": ""}, b"Phone can have"),
        ({"user_type": "student", "university_id": "", "phone": "", "department_id": "999"}, b"valid department"),
    ):
        response = post_form(client, "/profile", data)
        assert message in client.get(response.location).data
    assert profile_of(app, users["owner"]) in (None, ("student", "", "", None))


def test_unusual_department_values_show_validation_message(client, app, users):
    login(client, "owner")
    for bad in ("²", "١٢", "12a", "-1", " 1", "9" * 20):
        response = post_form(client, "/profile", {"user_type": "student", "university_id": "",
                                                  "phone": "", "department_id": bad})
        assert response.status_code == 302, bad
        assert b"valid department" in client.get(response.location).data
    assert profile_of(app, users["owner"]) in (None, ("student", "", "", None))


def test_change_password(client, app, users):
    login(client, "owner")
    post_form(client, "/profile/password", {"current_password": "test-password",
                                            "new_password": "brand-new-pass", "confirm_password": "brand-new-pass"})
    with app.app_context():
        user = db.session.get(User, users["owner"])
        assert user.check_password("brand-new-pass")


def test_change_password_rules(client, app, users):
    login(client, "owner")
    cases = (
        ({"current_password": "wrong", "new_password": "brand-new-pass", "confirm_password": "brand-new-pass"}, b"current password is not correct"),
        ({"current_password": "test-password", "new_password": "short", "confirm_password": "short"}, b"8-128 characters"),
        ({"current_password": "test-password", "new_password": "brand-new-pass", "confirm_password": "other-pass-1"}, b"do not match"),
        ({"current_password": "test-password", "new_password": "test-password", "confirm_password": "test-password"}, b"must be different"),
    )
    for data, message in cases:
        response = post_form(client, "/profile/password", data)
        assert message in client.get(response.location).data
    with app.app_context():
        assert db.session.get(User, users["owner"]).check_password("test-password")


def test_admin_manages_departments(client, app, users):
    login(client, "admin")
    post_form(client, "/admin/departments", {"name": "  Facilities  "})
    response = post_form(client, "/admin/departments", {"name": "Facilities"})
    assert b"already exists" in client.get(response.location).data
    with app.app_context():
        assert [d.name for d in db.session.scalars(db.select(Department))] == ["Facilities"]


def test_only_admin_manages_departments(client, users):
    login(client, "agent")
    assert client.get("/admin/departments").status_code == 403
    assert post_form(client, "/admin/departments", {"name": "Hackers"}).status_code == 403


def test_menu_username_links_to_profile(client, users):
    login(client, "owner")
    assert b'href="/profile"' in client.get("/").data


def test_users_page_shows_type_and_department(client, app, users):
    department_id = add_department(app, "Library")
    login(client, "owner")
    post_form(client, "/profile", {"user_type": "staff", "university_id": "", "phone": "",
                                   "department_id": str(department_id)})
    post_form(client, "/auth/logout")
    login(client, "admin")
    page = client.get("/admin/users").data
    assert b"Library" in page and b"staff" in page


def test_seed_campus_command(app):
    runner = app.test_cli_runner()
    runner.invoke(args=["seed-demo", "--password", "demo-pass-123"])
    result = runner.invoke(args=["seed-campus"])
    assert result.exit_code == 0, result.output
    result = runner.invoke(args=["seed-campus"])          # safe to run twice
    assert result.exit_code == 0
    with app.app_context():
        assert db.session.query(Department).count() == 4
        user1 = db.session.scalar(db.select(User).where(User.email == "user1@demo.test"))
        assert user1.profile.user_type == "student"
        assert user1.profile.department.name == "Student Affairs"