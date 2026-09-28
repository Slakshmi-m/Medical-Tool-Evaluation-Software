"""
Application factory. Wires the Controller layer to the Flask app; the
Controller layer wires itself to the Model/Service layers.

    app/
      controllers/   HTTP routes -- request/response shaping only
      models/        domain logic + data (scenario configs, rule engine,
                      annotation, scoring) -- no Flask imports, no HTTP
                      concerns, framework-agnostic
      services/      adapters to the outside world (PDF/DOCX/TXT text
                      extraction, raw-log parsing, Word report rendering)
      templates/      the single-page frontend
"""

from flask import Flask


def create_app() -> Flask:
    app = Flask(__name__)

    from app.controllers.health_controller import health_bp
    from app.controllers.scenario_controller import scenario_bp
    from app.controllers.evaluation_controller import evaluation_bp
    from app.controllers.report_controller import report_bp
    from app.controllers.frontend_controller import frontend_bp

    app.register_blueprint(health_bp)
    app.register_blueprint(scenario_bp)
    app.register_blueprint(evaluation_bp)
    app.register_blueprint(report_bp)
    app.register_blueprint(frontend_bp)

    return app
