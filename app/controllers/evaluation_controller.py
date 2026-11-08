"""
Controller: the /parse and /evaluate* routes. Handles HTTP concerns only
(reading the request, choosing status codes, shaping the JSON response) -
all actual domain logic (parsing, rule evaluation, annotation)
lives in app.models and app.services, called from here.
"""

from flask import Blueprint, jsonify, request

from app.models.annotate import (
    add_arrest_marker,
    add_feedback_categories,
    build_annotated_log,
    merge_patient_talk_log,
    render_annotated_text,
)
from app.models.resuscitation import detect_arrest
from app.models.rules import evaluate, find_unmapped_actions
from app.models.scenario_config import get_scenario
from app.models.scoring import build_report
from app.services.docx_ingest import extract_text as extract_text_docx
from app.services.log_parser import (
    detect_scenario_id,
    parse_action_log,
    parse_header,
    parse_patient_talk_log,
    parse_vital_log,
)
from app.services.pdf_ingest import extract_text as extract_text_pdf
from app.services.txt_ingest import extract_text as extract_text_txt

evaluation_bp = Blueprint("evaluation", __name__)


def _build_response(events, config, vital_log, patient_talk_log, header=None, include_score=False):
    """Shared response assembly for every /evaluate* route. Leads with
    the per-action annotated log (the Model's build_annotated_log);
    findings and unmapped_actions stay available as supporting detail;
    score is opt-in only, via the Model's build_report."""
    findings = evaluate(events, config, vital_log, patient_talk_log)
    unmapped = find_unmapped_actions(events, config)
    arrest = detect_arrest(events, vital_log)
    annotated_log = build_annotated_log(events, findings, config, arrest)
    annotated_log = merge_patient_talk_log(annotated_log, patient_talk_log)
    annotated_log = add_arrest_marker(annotated_log, arrest, findings)
    annotated_log = add_feedback_categories(annotated_log)

    response = {
        "scenario": config["display_name"],
        "annotated_log": annotated_log,
        "annotated_log_text": render_annotated_text(annotated_log, header),
        "findings": findings,
        "findings_count": len(findings),
        "unmapped_actions": unmapped,
        "arrest": arrest,
        "vital_log_missing": not vital_log,
    }
    if unmapped:
        actions_list = ", ".join(f"'{a['action_raw']}'" for a in unmapped)
        response["warning"] = (
            f"{len(unmapped)} action(s) in this log were not recognized by the scenario "
            f"config and were marked 'not evaluated' rather than annotated: {actions_list}."
        )
    if include_score:
        score_report = build_report(findings, config["display_name"], unmapped)
        response["overall_score"] = score_report["overall_score"]
        response["subscores"] = score_report["subscores"]
    return response


@evaluation_bp.post("/parse")
def parse_endpoint():
    body = request.get_json(force=True, silent=True) or {}
    raw_text = body.get("raw_log", "")
    if not raw_text:
        return jsonify({"error": "body must include 'raw_log' (string)"}), 400
    events = parse_action_log(raw_text)
    vital_log = parse_vital_log(raw_text)
    patient_talk_log = parse_patient_talk_log(raw_text)
    return jsonify(
        {
            "events": events,
            "event_count": len(events),
            "vital_log": vital_log,
            "patient_talk_log": patient_talk_log,
        }
    )


@evaluation_bp.post("/evaluate/raw")
def evaluate_raw_endpoint():
    """
    Body:
    {
      "scenario_id": "hemorrhage_l3",
      "raw_log": "11:05:54 | 0:02 | Diane | NPC beauftragen | Start | ...\\n11:06:35 | ..."
    }
    raw_log can be just the Aktion Log lines, or the full export including
    the Vital Log / Patient Talk Log sections -- both are parsed out of it
    automatically if present. Query param ?include_score=true adds scoring.
    """
    body = request.get_json(force=True, silent=True) or {}
    scenario_id = body.get("scenario_id")
    raw_text = body.get("raw_log")

    if not scenario_id:
        return jsonify({"error": "body must include 'scenario_id'"}), 400
    if not raw_text:
        return jsonify({"error": "body must include 'raw_log' (string)"}), 400

    try:
        config = get_scenario(scenario_id)
    except KeyError as e:
        return jsonify({"error": str(e)}), 404

    events = parse_action_log(raw_text)
    if not events:
        return jsonify({"error": "no parseable event lines found in raw_log"}), 400

    vital_log = parse_vital_log(raw_text)
    patient_talk_log = parse_patient_talk_log(raw_text)
    header = parse_header(raw_text)
    include_score = request.args.get("include_score", "").lower() == "true"
    response = _build_response(events, config, vital_log, patient_talk_log, header, include_score)
    response["parsed_event_count"] = len(events)
    response["vital_log_readings_found"] = len(vital_log)
    response["patient_talk_log_entries_found"] = len(patient_talk_log)
    return jsonify(response)


def _run_upload_pipeline(raw_text: str, scenario_id_override, include_score: bool):
    """Shared logic for /evaluate/pdf, /evaluate/docx and /evaluate/txt: header parse,
    scenario detection/override, parse action log + vital log + patient
    talk log, build the annotated log. Returns (response_dict, http_status)."""
    if not raw_text.strip():
        return {
            "error": "no extractable text found in this file. If this is a scanned/image "
            "PDF rather than a text-based export, this endpoint doesn't support "
            "it yet - it would need an OCR step added to the pdf_ingest service."
        }, 422

    header = parse_header(raw_text)
    scenario_id = scenario_id_override or detect_scenario_id(raw_text)
    if not scenario_id:
        return {
            "error": "could not auto-detect scenario from the file's header, and no "
            "scenario_id was provided as a form field.",
            "header_found": header,
        }, 400

    try:
        config = get_scenario(scenario_id)
    except KeyError as e:
        return {"error": str(e), "header_found": header}, 404

    events = parse_action_log(raw_text)
    if not events:
        return {
            "error": "no parseable log entries found after text extraction",
            "header_found": header,
        }, 400

    vital_log = parse_vital_log(raw_text)
    patient_talk_log = parse_patient_talk_log(raw_text)
    response = _build_response(events, config, vital_log, patient_talk_log, header, include_score)
    response["parsed_event_count"] = len(events)
    response["vital_log_readings_found"] = len(vital_log)
    response["patient_talk_log_entries_found"] = len(patient_talk_log)
    response["scenario_id_used"] = scenario_id
    response["scenario_id_source"] = (
        "form field" if scenario_id_override else "auto-detected from file header"
    )
    response["header_found"] = header
    return response, 200


@evaluation_bp.post("/evaluate/pdf")
def evaluate_pdf_endpoint():
    """
    multipart/form-data:
      file          : the PDF log (required)
      scenario_id   : optional - overrides auto-detection from the
                       "Patient: <condition> (Stufe N)" header line
    Query param ?include_score=true adds overall_score/subscores.
    """
    if "file" not in request.files:
        return jsonify({"error": "multipart form must include a 'file' field with the PDF"}), 400
    upload = request.files["file"]
    if not upload.filename:
        return jsonify({"error": "no file selected"}), 400

    try:
        raw_text = extract_text_pdf(upload.read())
    except Exception as exc:  # pypdf can raise several exception types on malformed PDFs
        return jsonify({"error": f"could not read PDF: {exc}"}), 400

    include_score = request.args.get("include_score", "").lower() == "true"
    response, status = _run_upload_pipeline(
        raw_text, request.form.get("scenario_id"), include_score
    )
    return jsonify(response), status


@evaluation_bp.post("/evaluate/docx")
def evaluate_docx_endpoint():
    """
    multipart/form-data:
      file          : the .docx log (required)
      scenario_id   : optional - overrides auto-detection from the
                       "Patient: <condition> (Stufe N)" header line
    Query param ?include_score=true adds overall_score/subscores.
    """
    if "file" not in request.files:
        return jsonify({"error": "multipart form must include a 'file' field with the .docx"}), 400
    upload = request.files["file"]
    if not upload.filename:
        return jsonify({"error": "no file selected"}), 400

    try:
        raw_text = extract_text_docx(upload.read())
    except Exception as exc:  # python-docx raises on malformed/non-docx files
        return jsonify({"error": f"could not read .docx: {exc}"}), 400

    include_score = request.args.get("include_score", "").lower() == "true"
    response, status = _run_upload_pipeline(
        raw_text, request.form.get("scenario_id"), include_score
    )
    return jsonify(response), status


@evaluation_bp.post("/evaluate/txt")
def evaluate_txt_endpoint():
    """
    multipart/form-data:
      file          : the .txt log (required)
      scenario_id   : optional - overrides auto-detection from the
                       "Patient: <condition> (Stufe N)" header line
    Query param ?include_score=true adds overall_score/subscores.
    """
    if "file" not in request.files:
        return jsonify({"error": "multipart form must include a 'file' field with the .txt"}), 400
    upload = request.files["file"]
    if not upload.filename:
        return jsonify({"error": "no file selected"}), 400

    try:
        raw_text = extract_text_txt(upload.read())
    except Exception as exc:  # e.g. a UTF-16 BOM followed by an odd byte count
        return jsonify({"error": f"could not read .txt: {exc}"}), 400

    include_score = request.args.get("include_score", "").lower() == "true"
    response, status = _run_upload_pipeline(
        raw_text, request.form.get("scenario_id"), include_score
    )
    return jsonify(response), status
