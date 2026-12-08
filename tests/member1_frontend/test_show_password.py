"""Member 1 — tests for the show / hide password button."""
import pytest
from conftest import post_form
from test_tickets import users, login  # noqa: F401  (shared fixtures from Member 3's tests)


def script(client):
    return client.get("/static/js/main.js").data.decode()


def test_script_adds_a_toggle_to_every_password_box(client):
    js = script(client)
    assert "querySelectorAll('input[type=\"password\"]')" in js
    assert 'button.type = "button"' in js                    # the button never submits the form
    assert 'input.type = showing ? "password" : "text"' in js
    assert '"aria-pressed"' in js and '"Show password"' in js and '"Hide password"' in js
    assert 'input.form.addEventListener("submit"' in js        # hidden again before sending


@pytest.mark.parametrize("url", ["/auth/login", "/auth/register"])
def test_login_and_register_load_the_script_and_have_password_boxes(client, url):
    page = client.get(url).data
    assert b'type="password"' in page and b"/static/js/main.js" in page


def test_profile_and_reset_pages_get_it_too(client, users):
    login(client, "owner")
    page = client.get("/profile").data
    assert page.count(b'type="password"') == 3 and b"/static/js/main.js" in page


def test_login_still_works_without_javascript(client, users):
    response = post_form(client, "/auth/login", {"email": "owner@example.test", "password": "test-password"})
    assert response.status_code == 302


def test_toggle_has_its_own_style(client):
    assert b".password-toggle .btn" in client.get("/static/css/style.css").data