from flask import Flask

from app.routes import api


def create_app():
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
    app.register_blueprint(api)
    app.config["REPORT_DATABASE"] = app.instance_path + "/ciclorum.sqlite"
    from app.services import initialize_report_store

    initialize_report_store(app.config["REPORT_DATABASE"])

    @app.errorhandler(413)
    def too_large(_error):
        return {"error": "That photo is larger than the 10 MB limit. Choose a smaller image."}, 413

    return app
