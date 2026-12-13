import requests
from flask import Blueprint, current_app, jsonify, make_response, redirect, render_template, request, session, url_for


client_bp = Blueprint("client", __name__)


def api_request(path, method="GET", json_body=None, params=None):
    token = session.get("api_token")
    if not token:
        return jsonify(error="Please sign in again.", login_required=True), 401

    try:
        upstream = requests.request(
            method,
            current_app.config["API_BASE_URL"].rstrip("/") + path,
            headers={"Authorization": "Bearer " + token},
            json=json_body,
            params=params,
            timeout=current_app.config["API_TIMEOUT"],
        )
    except requests.RequestException:
        current_app.logger.exception(
            "API service could not be reached", extra={"event": "api_unavailable"}
        )
        return jsonify(error="The leave service is temporarily unavailable."), 502

    if upstream.status_code == 401:
        # I remove an expired token now, so the browser cannot keep using a stale login.
        session.clear()
    try:
        body = upstream.json()
    except ValueError:
        body = {"error": "The leave service returned an unexpected response."}
    response = make_response(jsonify(body), upstream.status_code)
    if "X-Cache" in upstream.headers:
        response.headers["X-Cache"] = upstream.headers["X-Cache"]
    return response


@client_bp.get("/")
@client_bp.get("/login")
def login_page():
    if session.get("api_token") and session.get("user"):
        return redirect(url_for("client.dashboard"))
    return render_template("login.html")


@client_bp.get("/dashboard")
def dashboard():
    user = session.get("user")
    if not session.get("api_token") or not user:
        return redirect(url_for("client.login_page"))
    return render_template("dashboard.html", user=user)


@client_bp.post("/client-api/login")
def client_login():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return jsonify(error="Enter your email and password."), 400
    try:
        upstream = requests.post(
            current_app.config["API_BASE_URL"].rstrip("/") + "/api/auth/login",
            json={"email": payload.get("email"), "password": payload.get("password")},
            timeout=current_app.config["API_TIMEOUT"],
        )
    except requests.RequestException:
        current_app.logger.exception(
            "API service could not be reached", extra={"event": "api_unavailable"}
        )
        return jsonify(error="The leave service is temporarily unavailable."), 502

    try:
        result = upstream.json()
    except ValueError:
        result = {"error": "The leave service returned an unexpected response."}
    if upstream.status_code != 200:
        current_app.logger.warning(
            "Client login rejected", extra={"event": "authentication_failed"}
        )
        return jsonify(error=result.get("error", "Sign-in failed.")), upstream.status_code

    session.clear()
    session["api_token"] = result["access_token"]
    session["user"] = result["user"]
    current_app.logger.info(
        "Client session created", extra={"event": "authentication_succeeded"}
    )
    # The access token stays in this server-side session and is never returned below.
    return jsonify(user=result["user"]), 200


@client_bp.post("/client-api/logout")
def client_logout():
    session.clear()
    current_app.logger.info("Client session cleared", extra={"event": "logout"})
    return jsonify(message="You have been signed out."), 200


@client_bp.get("/client-api/me")
def client_me():
    return api_request("/api/auth/me")


@client_bp.route("/client-api/leaves", methods=["GET", "POST"])
def client_leaves():
    if request.method == "GET":
        return api_request("/api/leaves", params=request.args.to_dict(flat=True))
    return api_request("/api/leaves", method="POST", json_body=request.get_json(silent=True))


@client_bp.route("/client-api/leaves/<int:request_id>", methods=["GET", "PUT", "PATCH", "DELETE"])
def client_leave(request_id):
    body = request.get_json(silent=True) if request.method in {"PUT", "PATCH"} else None
    return api_request(
        "/api/leaves/{}".format(request_id), method=request.method, json_body=body
    )


@client_bp.patch("/client-api/leaves/<int:request_id>/decision")
def client_decision(request_id):
    return api_request(
        "/api/leaves/{}/decision".format(request_id),
        method="PATCH",
        json_body=request.get_json(silent=True),
    )