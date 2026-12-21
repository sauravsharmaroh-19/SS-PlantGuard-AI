import os
from pathlib import Path
from flask import Flask, render_template, request, jsonify
from werkzeug.exceptions import RequestEntityTooLarge
from .catalog import load_catalog
from .images import validate_image, ImageValidationError
from .model import ModelService
from .evaluation import load_evaluation

ROOT = Path(__file__).resolve().parents[1]

def create_app(test_config=None):
    app = Flask(__name__, template_folder=str(ROOT / "templates"), static_folder=str(ROOT / "static"))
    app.config.from_mapping(
        MAX_CONTENT_LENGTH=9 * 1024 * 1024,
        MODEL_DIR=str(ROOT / "models"),
        MODEL_REQUIRED=os.environ.get("MODEL_REQUIRED", "0") == "1",
    )
    if test_config:
        app.config.update(test_config)
    catalog = load_catalog(ROOT / "data" / "classes.json")
    model = ModelService(Path(app.config["MODEL_DIR"]), catalog)
    if app.config["MODEL_REQUIRED"] and not model.ready:
        raise RuntimeError("MODEL_REQUIRED=1 but model is unavailable: " + model.status)
    app.extensions["plantguard_model"] = model
    evaluation = load_evaluation(Path(app.config["MODEL_DIR"]), model)
    plants = sorted({item["plant"] for item in catalog})
    sections = {
        "dashboard": "Overview", "scan": "Leaf scanner", "library": "Disease library",
        "history": "Scan history", "analytics": "Analytics", "about": "About"
    }

    @app.get("/")
    @app.get("/<section>")
    def page(section="dashboard"):
        if section not in sections:
            return render_template("404.html"), 404
        return render_template("index.html", page=section, sections=sections, title=sections[section],
                               catalog=catalog, plants=plants, model_status=model.status,
                               model_ready=model.ready, classes_count=len(catalog), evaluation=evaluation)

    @app.get("/health")
    def health():
        return jsonify(status="ok", model_ready=model.ready)

    @app.get("/api/status")
    def status():
        return jsonify(model_ready=model.ready, model_status=model.status, classes=len(catalog), plants=len(plants))

    @app.get("/api/evaluation")
    def get_evaluation():
        return jsonify(available=evaluation is not None, evaluation=evaluation)

    @app.get("/api/catalog")
    def get_catalog():
        return jsonify(catalog=catalog)

    @app.post("/api/scan")
    def scan():
        upload = request.files.get("image")
        if upload is None:
            return jsonify(error="Select a leaf image to continue."), 400
        try:
            image, quality = validate_image(upload.stream)
        except ImageValidationError as exc:
            return jsonify(error=str(exc)), 400
        result = dict(quality=quality, status="validated", prediction=None,
                      message="Image validated. Disease prediction is unavailable until a trained model is installed.")
        if model.ready:
            if quality["warnings"]:
                result.update(status="retake", message="Improve the image quality before classification.")
            else:
                try:
                    result.update(model.predict(image))
                except Exception:
                    app.logger.exception("Model inference failed")
                    return jsonify(error="Analysis is temporarily unavailable. Please try again later."), 503
        return jsonify(result)

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_):
        return jsonify(error="Image is too large. Choose a file up to 8 MB."), 413

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(self), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' blob: data:; style-src 'self'; script-src 'self'; connect-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    return app
