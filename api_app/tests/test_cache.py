from api_app.app.extensions import db
from api_app.app.models import LeaveRequest


def test_cached_list_is_refreshed_after_request_creation(app, client, headers, users):
    admin_headers = headers(users["admin"])
    first = client.get("/api/leaves", headers=admin_headers)
    second = client.get("/api/leaves", headers=admin_headers)
    assert first.headers["X-Cache"] == "MISS"
    assert second.headers["X-Cache"] == "HIT"
    assert second.json == []

    created = client.post(
        "/api/leaves",
        headers=headers(users["employee"]),
        json={
            "leave_type": "Annual",
            "start_date": "2027-04-04",
            "end_date": "2027-04-05",
            "reason": "Long weekend",
        },
    )
    refreshed = client.get("/api/leaves", headers=admin_headers)

    assert created.status_code == 201
    assert refreshed.headers["X-Cache"] == "MISS"
    assert len(refreshed.json) == 1
    with app.app_context():
        assert db.session.query(LeaveRequest).count() == 1