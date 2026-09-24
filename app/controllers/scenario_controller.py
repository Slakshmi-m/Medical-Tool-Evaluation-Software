"""Controller: read-only access to scenario configs. All the
data lives in the Model layer (app.models.scenario_config); this just
shapes it into an HTTP response."""

from flask import Blueprint, jsonify

from app.models.scenario_config import SCENARIOS, get_scenario

scenario_bp = Blueprint("scenario", __name__)


@scenario_bp.get("/scenarios")
def list_scenarios():
    return jsonify(
        [
            {
                "scenario_id": cfg["scenario_id"],
                "display_name": cfg["display_name"],
                "severity_level": cfg["severity_level"],
            }
            for cfg in SCENARIOS.values()
        ]
    )


@scenario_bp.get("/scenarios/<scenario_id>")
def get_scenario_config(scenario_id):
    try:
        return jsonify(get_scenario(scenario_id))
    except KeyError as e:
        return jsonify({"error": str(e)}), 404
