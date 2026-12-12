import json
import os
import secrets
from pathlib import Path

from flask import Flask, jsonify, request, session

from app.routes import api


def _session_secret(instance_path):
    configured = os.getenv("CICLORUM_SECRET_KEY")
    if configured:
        if len(configured) < 32:
            raise RuntimeError("CICLORUM_SECRET_KEY must contain at least 32 characters.")
        return configured

    secret_file = Path(instance_path) / "session.secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    try:
        secret = secret_file.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        secret = secrets.token_hex(32)
        try:
            with secret_file.open("x", encoding="utf-8") as file:
                file.write(secret)
        except FileExistsError:
            secret = secret_file.read_text(encoding="utf-8").strip()
    if len(secret) < 32:
        raise RuntimeError("CICLORUM_SECRET_KEY must contain at least 32 characters.")
    return secret


def create_app():
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.secret_key = _session_secret(app.instance_path)
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = os.getenv("CICLORUM_COOKIE_SECURE", "").lower() in {"1", "true", "yes"}
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    app.register_blueprint(api)
    app.config["REPORT_DATABASE"] = app.instance_path + "/ciclorum.sqlite"
    from app.services import initialize_report_store, initialize_user_store

    initialize_report_store(app.config["REPORT_DATABASE"])
    initialize_user_store(app.config["REPORT_DATABASE"])

    @app.before_request
    def protect_post_requests():
        if request.method != "POST":
            return None
        expected = session.get("_csrf_token", "")
        supplied = request.form.get("csrf_token", "") or request.headers.get("X-CSRF-Token", "")
        if expected and supplied and secrets.compare_digest(expected, supplied):
            return None
        if request.path.startswith("/api/"):
            return jsonify({"error": "Your session expired. Refresh the page and try again."}), 400
        return "Your session expired. Refresh the page and try again.", 400

    @app.before_request
    def start_guest_session_for_app():
        if request.path == "/" and not session.get("account_type"):
            session["account_type"] = "guest"
            session["display_name"] = "Guest"
            session["guest_id"] = secrets.token_urlsafe(16)

    @app.context_processor
    def inject_csrf_token():
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return {"csrf_token": token, "translation_catalog": json.loads((Path(app.static_folder) / "translations" / "es.json").read_text(encoding="utf-8-sig"))}

    @app.errorhandler(413)
    def too_large(_error):
        return {"error": "That photo is larger than the 10 MB limit. Choose a smaller image."}, 413

    return app
