from flask import Blueprint, jsonify, render_template, request

from app.services import analyze_upload, get_locations

api = Blueprint("api", __name__)


@api.get("/")
def home():
    return render_template("index.html")


@api.get("/api/locations")
def locations():
    return jsonify(get_locations())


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
