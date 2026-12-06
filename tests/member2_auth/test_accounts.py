"""Member 2 — tests for forgot/reset password, deactivating accounts and the audit log."""
import re
from datetime import timedelta
from app import db
from app.models import User
from app.member2_auth.models import AuditLog, PasswordResetToken
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def admin_reset_link(client, user_id):
    page = post_form(client, f"/admin/users/{user_id}/reset-link").data.decode()
    return re.search(r'value="(http[^"]+/auth/reset-password/[^"]+)"', page).group(1)


def path_of(link):
    return link.split("localhost", 1)[1]


def actions(app):
    with app.app_context():
        db.session.remove()
        return [entry.action for entry in db.session.scalars(db.select(AuditLog).order_by(AuditLog.id))]


def test_forgot_password_never_logs_links_by_default(client, app, users, caplog):
    for email in ("owner@example.test", "nobody@example.test"):
        response = post_form(client, "/auth/forgot-password", {"email": email})
        assert response.status_code == 302
        assert b"If an account exists" in client.get(response.location).data   # same answer for both
    with app.app_context():
        assert db.session.query(PasswordResetToken).count() == 0      # no link created or logged
    assert "reset-password" not in caplog.text
    assert actions(app) == ["reset_requested"]                        # admins see the request


def test_local_demo_setting_logs_the_link(client, app, users, caplog):
    app.config["RESET_LINKS_IN_LOG"] = True
    post_form(client, "/auth/forgot-password", {"email": "owner@example.test"})
    with app.app_context():
        assert db.session.query(PasswordResetToken).count() == 1
    assert "LOCAL DEMO reset link for owner@example.test" in caplog.text


def test_token_is_stored_hashed(client, app, users):
    login(client, "admin")
    link = admin_reset_link(client, users["owner"])
    token = link.rsplit("/", 1)[1]
    with app.app_context():
        stored = db.session.scalar(db.select(PasswordResetToken.token_hash))
        assert stored != token and len(stored) == 64


def test_reset_link_changes_password_once(client, app, users):
    login(client, "admin")
    link = admin_reset_link(client, users["owner"])
    post_form(client, "/auth/logout")
    assert client.get(path_of(link)).status_code == 200
    response = post_form(client, path_of(link), {"password": "fresh-password", "confirm_password": "fresh-password"})
    assert response.status_code == 302 and "/auth/login" in response.location
    with app.app_context():
        assert db.session.get(User, users["owner"]).check_password("fresh-password")
    again = client.get(path_of(link))                       # used links stop working
    assert again.status_code == 302 and "forgot-password" in again.location


def test_reset_rejects_bad_passwords(client, app, users):
    login(client, "admin")
    link = admin_reset_link(client, users["owner"])
    post_form(client, "/auth/logout")
    assert post_form(client, path_of(link), {"password": "short", "confirm_password": "short"}).status_code == 400
    assert post_form(client, path_of(link), {"password": "fresh-password", "confirm_password": "other-password"}).status_code == 400
    with app.app_context():
        assert db.session.get(User, users["owner"]).check_password("test-password")


def test_only_one_of_two_simultaneous_resets_succeeds(client, app, users, monkeypatch):
    from app.member2_auth import accounts
    login(client, "admin")
    link = admin_reset_link(client, users["owner"])
    post_form(client, "/auth/logout")
    with app.app_context():
        stale = db.session.scalar(db.select(PasswordResetToken))      # loaded while still unused
        stale_id = stale.id
    # Both submissions pass the first "is it unused?" check, as two requests at the same moment would.
    monkeypatch.setattr(accounts, "valid_token",
                        lambda token: db.session.get(PasswordResetToken, stale_id))
    first = post_form(client, path_of(link), {"password": "first-password", "confirm_password": "first-password"})
    second = post_form(client, path_of(link), {"password": "second-password", "confirm_password": "second-password"})
    assert "/auth/login" in first.location                          # first one wins
    assert "forgot-password" in second.location                     # second one is refused
    with app.app_context():
        owner = db.session.get(User, users["owner"])
        assert owner.check_password("first-password")
        assert not owner.check_password("second-password")
        assert actions(app).count("password_reset") == 1


def test_consume_token_works_only_once(app, users):
    from app.member2_auth.accounts import consume_token, create_reset_link
    with app.test_request_context():
        create_reset_link(db.session.get(User, users["owner"]))
        db.session.commit()
        reset_id = db.session.scalar(db.select(PasswordResetToken.id))
        assert consume_token(reset_id) is True
        assert consume_token(reset_id) is False
        db.session.commit()


def test_expired_and_fake_links_are_rejected(client, app, users):
    login(client, "admin")
    link = admin_reset_link(client, users["owner"])
    with app.app_context():
        reset = db.session.scalar(db.select(PasswordResetToken))
        reset.expires_at = reset.expires_at - timedelta(hours=1)
        db.session.commit()
    assert "forgot-password" in client.get(path_of(link)).location
    assert "forgot-password" in client.get("/auth/reset-password/not-a-real-token").location


def test_admin_deactivates_and_activates(client, app, users):
    login(client, "admin")
    post_form(client, f"/admin/users/{users['owner']}/deactivate")
    assert b"deactivated</span>" in client.get("/admin/users").data
    post_form(client, "/auth/logout")
    post_form(client, "/auth/login", {"email": "owner@example.test", "password": "test-password"})
    page = client.get("/tickets", follow_redirects=True).data
    assert b"has been deactivated" in page
    assert client.get("/tickets").status_code == 302          # logged out again
    login(client, "admin")
    post_form(client, f"/admin/users/{users['owner']}/activate")
    post_form(client, "/auth/logout")
    login(client, "owner")
    assert client.get("/tickets").status_code == 200


def test_deactivated_user_is_logged_out_immediately(client, app, users):
    login(client, "owner")
    with app.test_client() as admin_client:
        login(admin_client, "admin")
        post_form(admin_client, f"/admin/users/{users['owner']}/deactivate")
    response = client.get("/tickets")
    assert response.status_code == 302 and "/auth/login" in response.location


def test_admin_cannot_deactivate_self(client, app, users):
    login(client, "admin")
    response = post_form(client, f"/admin/users/{users['admin']}/deactivate")
    assert b"cannot deactivate your own" in client.get(response.location).data


def test_deactivated_account_gets_no_reset_link(client, app, users):
    app.config["RESET_LINKS_IN_LOG"] = True
    login(client, "admin")
    post_form(client, f"/admin/users/{users['owner']}/deactivate")
    post_form(client, "/auth/logout")
    post_form(client, "/auth/forgot-password", {"email": "owner@example.test"})
    with app.app_context():
        assert db.session.query(PasswordResetToken).count() == 0


def test_only_admin_controls_accounts(client, users):
    login(client, "agent")
    assert post_form(client, f"/admin/users/{users['owner']}/deactivate").status_code == 403
    assert post_form(client, f"/admin/users/{users['owner']}/reset-link").status_code == 403
    assert client.get("/admin/audit").status_code == 403


def test_audit_log_records_changes(client, app, users):
    login(client, "admin")
    post_form(client, f"/admin/users/{users['owner']}/role", {"role": "support"})
    post_form(client, f"/admin/users/{users['owner']}/deactivate")
    post_form(client, f"/admin/users/{users['owner']}/activate")
    admin_reset_link(client, users["other"])
    assert actions(app) == ["role_changed", "deactivated", "activated", "reset_link_created"]
    page = client.get("/admin/audit").data
    assert b"user \xe2\x86\x92 support" in page and b"deactivated" in page


def test_login_page_links_to_forgot_password(client):
    assert b'href="/auth/forgot-password"' in client.get("/auth/login").data