from datetime import date

from api_app.app.extensions import db
from api_app.app.models import LeaveRequest


def valid_request():
    return {
        "leave_type": "Personal",
        "start_date": "2027-02-02",
        "end_date": "2027-02-03",
        "reason": "A personal appointment",
    }


def test_employee_can_create_leave_request(app, client, headers, users):
    response = client.post("/api/leaves", headers=headers(users["employee"]), json=valid_request())

    assert response.status_code == 201
    assert response.json["status"] == "Pending"
    assert response.json["employee_id"] == users["employee"]
    with app.app_context():
        assert LeaveRequest.query.count() == 1


def test_employee_list_contains_only_their_own_requests(client, headers, users, leave_request):
    response = client.get("/api/leaves", headers=headers(users["employee"]))

    assert response.status_code == 200
    assert len(response.json) == 1
    assert response.json[0]["id"] == leave_request
    assert response.json[0]["employee_name"] == "Avery Employee"


def test_missing_required_fields_are_rejected(client, headers, users):
    response = client.post(
        "/api/leaves", headers=headers(users["employee"]), json={"leave_type": "Annual"}
    )

    assert response.status_code == 400
    assert "required" in response.json["error"].lower() or "dates" in response.json["error"].lower()


def test_end_date_before_start_date_is_rejected(client, headers, users):
    payload = valid_request()
    payload.update(start_date="2027-03-10", end_date="2027-03-09")
    response = client.post("/api/leaves", headers=headers(users["employee"]), json=payload)

    assert response.status_code == 400
    assert "before" in response.json["error"].lower()


def test_database_uses_two_related_business_tables(app, users, leave_request):
    with app.app_context():
        assert set(db.metadata.tables) == {"employees", "leave_requests"}
        leave = db.session.get(LeaveRequest, leave_request)
        assert leave.employee.id == users["employee"]
        assert leave in leave.employee.leave_requests


def test_employee_cannot_get_another_employees_request(client, headers, users, leave_request):
    response = client.get(
        "/api/leaves/{}".format(leave_request), headers=headers(users["other"])
    )

    assert response.status_code == 404


def test_employee_cannot_decide_request_and_status_stays_pending(
    app, client, headers, users, leave_request
):
    response = client.patch(
        "/api/leaves/{}/decision".format(leave_request),
        headers=headers(users["employee"]),
        json={"status": "Approved"},
    )

    assert response.status_code == 403
    with app.app_context():
        assert db.session.get(LeaveRequest, leave_request).status == "Pending"


def test_employee_cannot_change_status_or_admin_comment(app, client, headers, users, leave_request):
    response = client.patch(
        "/api/leaves/{}".format(leave_request),
        headers=headers(users["employee"]),
        json={"status": "Approved", "admin_comment": "changed by employee"},
    )

    assert response.status_code == 400
    with app.app_context():
        leave = db.session.get(LeaveRequest, leave_request)
        assert leave.status == "Pending"
        assert leave.admin_comment is None


def test_owner_can_update_pending_request(client, headers, users, leave_request):
    response = client.patch(
        "/api/leaves/{}".format(leave_request),
        headers=headers(users["employee"]),
        json={"reason": "Updated family plans", "end_date": "2027-01-13"},
    )

    assert response.status_code == 200
    assert response.json["reason"] == "Updated family plans"
    assert response.json["end_date"] == "2027-01-13"
    assert response.json["status"] == "Pending"


def test_owner_can_cancel_pending_request(app, client, headers, users, leave_request):
    response = client.delete(
        "/api/leaves/{}".format(leave_request), headers=headers(users["employee"])
    )

    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(LeaveRequest, leave_request) is None


def test_admin_can_decide_pending_request(app, client, headers, users, leave_request):
    response = client.patch(
        "/api/leaves/{}/decision".format(leave_request),
        headers=headers(users["admin"]),
        json={"status": "Approved", "admin_comment": "Enjoy the time away."},
    )

    assert response.status_code == 200
    assert response.json["status"] == "Approved"
    assert response.json["admin_comment"] == "Enjoy the time away."
    with app.app_context():
        assert db.session.get(LeaveRequest, leave_request).status == "Approved"


def test_admin_cannot_decide_a_request_twice(client, headers, users, leave_request):
    admin_headers = headers(users["admin"])
    first = client.patch(
        "/api/leaves/{}/decision".format(leave_request),
        headers=admin_headers,
        json={"status": "Rejected"},
    )
    second = client.patch(
        "/api/leaves/{}/decision".format(leave_request),
        headers=admin_headers,
        json={"status": "Approved"},
    )

    assert first.status_code == 200
    assert second.status_code == 400
    assert second.json["error"] == "Only pending requests can be decided."


def test_decision_rejects_invalid_status(client, headers, users, leave_request):
    response = client.patch(
        "/api/leaves/{}/decision".format(leave_request),
        headers=headers(users["admin"]),
        json={"status": "Maybe"},
    )

    assert response.status_code == 400


def test_decision_rejects_non_string_status(client, headers, users, leave_request):
    response = client.patch(
        "/api/leaves/{}/decision".format(leave_request),
        headers=headers(users["admin"]),
        json={"status": ["Approved"]},
    )

    assert response.status_code == 400