from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required

from ..extensions import db
from ..models import Employee


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/login")
def login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Email and password are required."), 400
    email = payload.get("email", "")
    password = payload.get("password", "")
    if not isinstance(email, str) or not isinstance(password, str):
        return jsonify(error="Email and password are required."), 400

    employee = Employee.query.filter_by(email=email.strip().lower()).first()
    if not employee or not employee.is_active or not employee.check_password(password):
        current_app.logger.warning(
            "Login rejected", extra={"event": "authentication_failed"}
        )
        return jsonify(error="The email or password is incorrect."), 401

    token = create_access_token(
        identity=str(employee.id), additional_claims={"role": employee.role}
    )
    current_app.logger.info(
        "Login accepted",
        extra={"event": "authentication_succeeded", "actor_id": employee.id},
    )
    return jsonify(access_token=token, user=employee.to_dict()), 200


@auth_bp.get("/me")
@jwt_required()
def me():
    employee = db.session.get(Employee, int(get_jwt_identity()))
    if not employee or not employee.is_active:
        return jsonify(error="Authentication is required."), 401
    return jsonify(user=employee.to_dict()), 200