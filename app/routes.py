import re
import secrets
import sqlite3

from flask import Blueprint, Response, current_app, flash, jsonify, redirect, render_template, request, session, url_for

from app.rack_matching import match_rack, racks_from_locations
from app.services import (
    analyze_upload,
    create_user,
    get_locations,
    get_latest_reports,
    get_report_history,
    get_latest_report_photo,
    get_user_by_email,
    submit_report,
    verify_password,
)

api = Blueprint("api", __name__)


@api.get("/")
def home():
    return render_template(
        "index.html",
        account_type=session.get("account_type", "guest"),
        account_name=session.get("display_name", "Guest"),
    )


@api.get("/account")
def account():
    return render_template(
        "account.html",
        account_type=session.get("account_type"),
        account_name=session.get("display_name"),
        account_email=session.get("email"),
    )


def _normalized_email(value):
    email = (value or "").strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+", email):
        return None
    return email


def _start_guest_session():
    session.clear()
    session["account_type"] = "guest"
    session["display_name"] = "Guest"
    session["guest_id"] = secrets.token_urlsafe(16)


@api.post("/auth/register")
def register():
    display_name = " ".join((request.form.get("display_name") or "").split())
    email = _normalized_email(request.form.get("email"))
    password = request.form.get("password") or ""
    confirmation = request.form.get("confirm_password") or ""

    if len(display_name) < 2 or len(display_name) > 60:
        flash("Enter a name between 2 and 60 characters.", "error")
    elif not email:
        flash("Enter a valid email address.", "error")
    elif len(password) < 10 or len(password) > 128:
        flash("Choose a password between 10 and 128 characters.", "error")
    elif password != confirmation:
        flash("The passwords don’t match. Try again.", "error")
    else:
        try:
            user_id = create_user(current_app.config["REPORT_DATABASE"], email, display_name, password)
        except sqlite3.IntegrityError:
            flash("We couldn't create an account with those details. If you already registered, sign in instead.", "error")
        else:
            session.clear()
            session["account_type"] = "student"
            session["user_id"] = user_id
            session["display_name"] = display_name
            session["email"] = email
            flash("Your account is ready. You’re signed in.", "success")
            return redirect(url_for("api.home"))
    return redirect(url_for("api.account"))


@api.post("/auth/login")
def login():
    email = _normalized_email(request.form.get("email"))
    password = request.form.get("password") or ""
    user = get_user_by_email(current_app.config["REPORT_DATABASE"], email) if email else None
    if not user or len(password) > 128 or not verify_password(user["password_hash"], password):
        flash("Email or password wasn’t recognized.", "error")
        return redirect(url_for("api.account"))

    session.clear()
    session["account_type"] = "student"
    session["user_id"] = user["id"]
    session["display_name"] = user["display_name"]
    session["email"] = user["email"]
    flash("You’re signed in.", "success")
    return redirect(url_for("api.home"))


@api.post("/auth/guest")
def guest_login():
    _start_guest_session()
    flash("You’re using CicloRUM as a guest. No account is needed.", "success")
    return redirect(url_for("api.home"))


@api.post("/auth/logout")
def logout():
    session.clear()
    return redirect(url_for("api.home"))


@api.get("/api/locations")
def locations():
    return jsonify(get_locations())


@api.post("/api/match-rack")
def match_rack_for_position():
    try:
        lat = float(request.form["lat"])
        lon = float(request.form["lon"])
        accuracy = float(request.form["accuracy"]) if request.form.get("accuracy") else None
    except (KeyError, ValueError):
        return jsonify({"error": "Send lat and lon (and optionally accuracy) as numbers."}), 400
    try:
        result = match_rack(lat, lon, racks_from_locations(get_locations()), accuracy_m=accuracy)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    response = jsonify({
        "status": result.status,
        "reason": result.reason,
        "candidates": [
            {
                "location_id": c.rack.id,
                "name": c.rack.name,
                "area": c.rack.area,
                "distance_m": round(c.distance_m),
            }
            for c in result.candidates
        ],
    })
    response.headers["Cache-Control"] = "no-store"
    return response


@api.get("/api/reports")
def reports():
    response = jsonify(get_latest_reports(current_app.config["REPORT_DATABASE"]))
    response.headers["Cache-Control"] = "no-store"
    return response


@api.get("/api/reports/<location_id>/history")
def report_history(location_id):
    try:
        result = get_report_history(current_app.config["REPORT_DATABASE"], location_id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


@api.get("/api/reports/<location_id>/photo")
def latest_report_photo(location_id):
    report_id = request.args.get("report_id", type=int)
    photo = get_latest_report_photo(current_app.config["REPORT_DATABASE"], location_id, report_id)
    if photo is None:
        response = jsonify({"error": "This preview is no longer available. Refresh the reports to see the latest photo."})
        response.status_code = 404
    else:
        response = Response(photo, mimetype="image/jpeg")
    response.headers["Cache-Control"] = "private, no-store, max-age=0"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@api.post("/api/report")
def report():
    location_id = request.form.get("location_id", "")
    image = request.files.get("photo")
    available = request.form.get("available_spaces", "")
    if image is None or not image.filename:
        return jsonify({"error": "Add a recent photo of the rack to share an update."}), 400
    if not image.mimetype or not image.mimetype.lower().startswith("image/"):
        return jsonify({"error": "Upload an image file such as JPG, PNG, or WEBP."}), 415
    try:
        result = submit_report(image, location_id, available, current_app.config["REPORT_DATABASE"])
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify(result), 201


@api.post("/api/analyze")
def analyze():
    location_id = request.form.get("location_id", "")
    image = request.files.get("photo")
    if image is None or not image.filename:
        return jsonify({"error": "Choose a rack photo to continue."}), 400
    if not image.mimetype or not image.mimetype.lower().startswith("image/"):
        return jsonify({"error": "Upload an image file such as JPG, PNG, or WEBP."}), 415

    try:
        result = analyze_upload(image, location_id, request.form.get("scan_mode", "detailed"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    return jsonify(result)