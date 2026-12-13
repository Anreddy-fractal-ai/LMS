import json
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from ..extensions import cache, db
from ..models import Employee, LeaveRequest


leaves_bp = Blueprint("leaves", __name__, url_prefix="/api/leaves")
EMPLOYEE_FIELDS = {"leave_type", "start_date", "end_date", "reason"}
VALID_DECISIONS = {"Approved", "Rejected"}


def current_employee():
    employee = db.session.get(Employee, int(get_jwt_identity()))
    if not employee or not employee.is_active:
        return None
    return employee


def parse_date(value):
    if not isinstance(value, str):
        raise ValueError("Dates must use YYYY-MM-DD format.")
    return datetime.strptime(value, "%Y-%m-%d").date()


def read_employee_fields(payload, existing=None):
    unknown = set(payload) - EMPLOYEE_FIELDS
    if unknown:
        raise ValueError("Only leave type, dates and reason can be changed.")

    values = {}
    for field in EMPLOYEE_FIELDS:
        if field not in payload and existing is not None:
            values[field] = getattr(existing, field)
            continue
        value = payload.get(field)
        if field in {"leave_type", "reason"}:
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Leave type and reason are required.")
            limit = 60 if field == "leave_type" else 1000
            if len(value.strip()) > limit:
                raise ValueError("One of the text fields is too long.")
            values[field] = value.strip()
        else:
            try:
                values[field] = parse_date(value)
            except (TypeError, ValueError):
                raise ValueError("Dates must use YYYY-MM-DD format.")

    if values["end_date"] < values["start_date"]:
        raise ValueError("End date cannot be before start date.")
    return values


def clear_leave_cache():
    # I clear this small demo cache after every change so the next list is fresh.
    cache.clear()


def find_visible_request(request_id, employee):
    leave_request = db.session.get(LeaveRequest, request_id)
    if not leave_request:
        return None
    if employee.role != "Admin" and leave_request.employee_id != employee.id:
        current_app.logger.warning(
            "Leave request ownership check failed",
            extra={"event": "authorization_denied", "actor_id": employee.id},
        )
        return None
    return leave_request


@leaves_bp.get("")
@jwt_required()
def list_leaves():
    employee = current_employee()
    if not employee:
        return jsonify(error="Authentication is required."), 401

    filters = request.args.to_dict(flat=True)
    cache_key = "leaves:{}:{}:{}".format(
        employee.role, employee.id, json.dumps(filters, sort_keys=True)
    )
    cached = cache.get(cache_key)
    if cached is not None:
        current_app.logger.info(
            "Leave list served from cache",
            extra={"event": "cache_read", "actor_id": employee.id, "cache": "hit"},
        )
        response = jsonify(cached)
        response.headers["X-Cache"] = "HIT"
        return response, 200

    query = LeaveRequest.query.join(Employee)
    if employee.role != "Admin":
        query = query.filter(LeaveRequest.employee_id == employee.id)
    else:
        employee_filter = filters.get("employee_id")
        if employee_filter:
            try:
                query = query.filter(LeaveRequest.employee_id == int(employee_filter))
            except ValueError:
                return jsonify(error="Employee ID must be a number."), 400
        for filter_name, column in (
            ("from_date", LeaveRequest.start_date),
            ("to_date", LeaveRequest.end_date),
        ):
            if filters.get(filter_name):
                try:
                    query = query.filter(column >= parse_date(filters[filter_name])) if filter_name == "from_date" else query.filter(column <= parse_date(filters[filter_name]))
                except ValueError:
                    return jsonify(error="Filter dates must use YYYY-MM-DD format."), 400

    status = filters.get("status")
    if status:
        if status not in {"Pending", "Approved", "Rejected"}:
            return jsonify(error="Status must be Pending, Approved or Rejected."), 400
        query = query.filter(LeaveRequest.status == status)

    results = [item.to_dict() for item in query.order_by(LeaveRequest.created_at.desc()).all()]
    cache.set(cache_key, results, timeout=current_app.config["CACHE_DEFAULT_TIMEOUT"])
    response = jsonify(results)
    response.headers["X-Cache"] = "MISS"
    return response, 200


@leaves_bp.post("")
@jwt_required()
def create_leave():
    employee = current_employee()
    if not employee:
        return jsonify(error="Authentication is required."), 401
    if employee.role != "Employee":
        return jsonify(error="Only employees can submit leave requests."), 403
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Request body must be a JSON object."), 400
    try:
        values = read_employee_fields(payload)
    except ValueError as error:
        return jsonify(error=str(error)), 400

    leave_request = LeaveRequest(employee_id=employee.id, **values)
    db.session.add(leave_request)
    db.session.commit()
    clear_leave_cache()
    current_app.logger.info(
        "Leave request created",
        extra={
            "event": "leave_created",
            "actor_id": employee.id,
            "request_id": leave_request.id,
        },
    )
    return jsonify(leave_request.to_dict()), 201


@leaves_bp.get("/<int:request_id>")
@jwt_required()
def get_leave(request_id):
    employee = current_employee()
    if not employee:
        return jsonify(error="Authentication is required."), 401
    leave_request = find_visible_request(request_id, employee)
    if not leave_request:
        return jsonify(error="Leave request not found."), 404
    return jsonify(leave_request.to_dict()), 200


@leaves_bp.route("/<int:request_id>", methods=["PUT", "PATCH"])
@jwt_required()
def update_leave(request_id):
    employee = current_employee()
    if not employee:
        return jsonify(error="Authentication is required."), 401
    leave_request = find_visible_request(request_id, employee)
    if not leave_request:
        return jsonify(error="Leave request not found."), 404
    if employee.role != "Employee":
        return jsonify(error="Only the request owner can edit a request."), 403
    if leave_request.status != "Pending":
        return jsonify(error="Only pending requests can be edited."), 400

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Request body must be a JSON object."), 400
    try:
        values = read_employee_fields(payload, existing=leave_request)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    for field, value in values.items():
        setattr(leave_request, field, value)
    db.session.commit()
    clear_leave_cache()
    current_app.logger.info(
        "Leave request updated",
        extra={"event": "leave_updated", "actor_id": employee.id, "request_id": request_id},
    )
    return jsonify(leave_request.to_dict()), 200


@leaves_bp.delete("/<int:request_id>")
@jwt_required()
def delete_leave(request_id):
    employee = current_employee()
    if not employee:
        return jsonify(error="Authentication is required."), 401
    leave_request = find_visible_request(request_id, employee)
    if not leave_request:
        return jsonify(error="Leave request not found."), 404
    if employee.role != "Employee":
        return jsonify(error="Only the request owner can cancel a request."), 403
    if leave_request.status != "Pending":
        return jsonify(error="Only pending requests can be cancelled."), 400

    db.session.delete(leave_request)
    db.session.commit()
    clear_leave_cache()
    current_app.logger.info(
        "Leave request cancelled",
        extra={"event": "leave_cancelled", "actor_id": employee.id, "request_id": request_id},
    )
    return jsonify(message="Leave request cancelled."), 200


@leaves_bp.patch("/<int:request_id>/decision")
@jwt_required()
def decide_leave(request_id):
    employee = current_employee()
    if not employee:
        return jsonify(error="Authentication is required."), 401
    if employee.role != "Admin":
        current_app.logger.warning(
            "Non-admin attempted a leave decision",
            extra={"event": "authorization_denied", "actor_id": employee.id, "request_id": request_id},
        )
        return jsonify(error="Administrator access is required."), 403
    leave_request = db.session.get(LeaveRequest, request_id)
    if not leave_request:
        return jsonify(error="Leave request not found."), 404
    if leave_request.status != "Pending":
        return jsonify(error="Only pending requests can be decided."), 400

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Request body must be a JSON object."), 400
    decision = payload.get("status")
    comment = payload.get("admin_comment")
    if not isinstance(decision, str) or decision not in VALID_DECISIONS:
        return jsonify(error="Status must be Approved or Rejected."), 400
    if comment is not None and (not isinstance(comment, str) or len(comment) > 1000):
        return jsonify(error="Administrator comment must be 1000 characters or fewer."), 400

    leave_request.status = decision
    leave_request.admin_comment = comment.strip() if comment else None
    db.session.commit()
    clear_leave_cache()
    current_app.logger.info(
        "Leave request decision recorded",
        extra={"event": "leave_decided", "actor_id": employee.id, "request_id": request_id},
    )
    return jsonify(leave_request.to_dict()), 200