from flask import Blueprint, current_app, jsonify, render_template, request

from app.services import analyze_upload, get_locations, get_latest_reports, submit_report

api = Blueprint("api", __name__)


@api.get("/")
def home():
    return render_template("index.html")


@api.get("/api/locations")
def locations():
    return jsonify(get_locations())


@api.get("/api/reports")
def reports():
    return jsonify(get_latest_reports(current_app.config["REPORT_DATABASE"]))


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
        result = analyze_upload(image, location_id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    return jsonify(result)
