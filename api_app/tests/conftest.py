import pytest
from datetime import date
from flask_jwt_extended import create_access_token

from api_app.app import create_app
from api_app.app.extensions import cache, db
from api_app.app.models import Employee, LeaveRequest


@pytest.fixture
def app(tmp_path):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-client-secret",
            "JWT_SECRET_KEY": "test-jwt-secret",
            "SQLALCHEMY_DATABASE_URI": "sqlite:///{}".format(tmp_path / "api-test.db"),
            "CACHE_DEFAULT_TIMEOUT": 20,
        }
    )
    with app.app_context():
        db.create_all()
        cache.clear()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()
        cache.clear()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def users(app):
    with app.app_context():
        employee = Employee(full_name="Avery Employee", email="avery@example.test")
        employee.set_password("employee-pass")
        admin = Employee(full_name="Morgan Admin", email="morgan@example.test", role="Admin")
        admin.set_password("admin-pass")
        other = Employee(full_name="Jordan Employee", email="jordan@example.test")
        other.set_password("other-pass")
        db.session.add_all([employee, admin, other])
        db.session.commit()
        return {"employee": employee.id, "admin": admin.id, "other": other.id}


@pytest.fixture
def headers(app):
    def make_headers(employee_id):
        with app.app_context():
            token = create_access_token(identity=str(employee_id))
        return {"Authorization": "Bearer " + token}

    return make_headers


@pytest.fixture
def leave_request(app, users):
    with app.app_context():
        leave = LeaveRequest(
            employee_id=users["employee"],
            leave_type="Annual",
            start_date=date(2027, 1, 10),
            end_date=date(2027, 1, 12),
            reason="Family visit",
        )
        db.session.add(leave)
        db.session.commit()
        return leave.id