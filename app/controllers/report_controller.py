"""
Controller: the /report/* routes. Takes an evaluation result the client
already has (the JSON an /evaluate* route returned) and sends it back as a
downloadable file. Stateless -- nothing is re-evaluated or stored; the
rendering itself lives in app.services.docx_report.
"""

import re
from datetime import datetime
from io import BytesIO

from flask import Blueprint, jsonify, request, send_file

from app.services.docx_report import build_report_docx

report_bp = Blueprint("report", __name__)

DOCX_MIMETYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@report_bp.post("/report/docx")
def report_docx_endpoint():
    """
    Body: the JSON response from any /evaluate* route, as-is. Only
    'annotated_log' is required; scenario, header_found, unmapped_actions
    and overall_score are included in the report when present.
    Returns the report as a .docx attachment.
    """
    result = request.get_json(force=True, silent=True)
    if not isinstance(result, dict):
        return jsonify({"error": "body must be the JSON result of an /evaluate* request"}), 400
    annotated_log = result.get("annotated_log")
    if not isinstance(annotated_log, list) or not all(isinstance(e, dict) for e in annotated_log):
        return jsonify({"error": "body must include 'annotated_log' (list of objects)"}), 400

    generated_at = datetime.now()
    docx_bytes = build_report_docx(result, generated_at)
    scenario_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(result.get("scenario_id_used") or "report"))
    return send_file(
        BytesIO(docx_bytes),
        mimetype=DOCX_MIMETYPE,
        as_attachment=True,
        download_name=f"evaluation_{scenario_slug}_{generated_at:%Y%m%d-%H%M}.docx",
    )
