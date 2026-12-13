from api_app.app.models import Employee
from api_app.app.extensions import db


def test_valid_login_returns_token_and_minimum_identity(client, users):
    response = client.post(
        "/api/auth/login",
        json={"email": "avery@example.test", "password": "employee-pass"},
    )

    assert response.status_code == 200
    assert response.json["user"]["id"] == users["employee"]
    assert response.json["user"]["role"] == "Employee"
    assert response.json["access_token"]
    assert "password_hash" not in response.json["user"]


def test_invalid_login_returns_safe_message_and_password_is_hashed(app, client, users):
    response = client.post(
        "/api/auth/login",
        json={"email": "avery@example.test", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json["error"] == "The email or password is incorrect."
    with app.app_context():
        employee = db.session.get(Employee, users["employee"])
        assert employee.password_hash != "employee-pass"
        assert employee.check_password("employee-pass")


def test_login_rejects_non_object_json(client):
    response = client.post("/api/auth/login", json=["not", "an", "object"])

    assert response.status_code == 400
    assert response.json["error"] == "Email and password are required."