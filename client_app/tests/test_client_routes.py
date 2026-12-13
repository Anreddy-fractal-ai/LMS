import re


class FakeApiResponse:
    status_code = 200
    headers = {}

    def json(self):
        return {
            "access_token": "server-only-test-token",
            "user": {"id": 7, "full_name": "Avery Employee", "role": "Employee"},
        }


def csrf_from_page(client):
    page = client.get("/")
    token = re.search(rb'name="csrf-token" content="([^"]+)"', page.data)
    assert token is not None
    return token.group(1).decode()


def test_protected_dashboard_redirects_when_not_signed_in(client):
    response = client.get("/dashboard")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_api_proxy_requires_server_side_session(client):
    response = client.get("/client-api/leaves")

    assert response.status_code == 401
    assert response.json["login_required"] is True


def test_login_keeps_token_in_session_and_logout_clears_it(app, client, monkeypatch):
    from client_app.app import routes

    monkeypatch.setattr(routes.requests, "post", lambda *args, **kwargs: FakeApiResponse())
    csrf_token = csrf_from_page(client)
    login = client.post(
        "/client-api/login",
        json={"email": "avery@example.test", "password": "employee-pass"},
        headers={"X-CSRFToken": csrf_token},
    )

    assert login.status_code == 200
    assert "access_token" not in login.json
    with client.session_transaction() as browser_session:
        assert browser_session["api_token"] == "server-only-test-token"
        assert browser_session["user"]["role"] == "Employee"
    assert client.get("/dashboard").status_code == 200

    dashboard = client.get("/dashboard")
    refreshed_csrf = re.search(rb'name="csrf-token" content="([^"]+)"', dashboard.data)
    assert refreshed_csrf is not None
    logout = client.post(
        "/client-api/logout", headers={"X-CSRFToken": refreshed_csrf.group(1).decode()}
    )
    assert logout.status_code == 200
    with client.session_transaction() as browser_session:
        assert "api_token" not in browser_session
    assert client.get("/dashboard").status_code == 302