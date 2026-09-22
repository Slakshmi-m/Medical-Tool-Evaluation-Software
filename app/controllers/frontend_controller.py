"""Controller: serves the single page frontend (View layer). No Model
dependency - the page calls the API routes itself via fetch()."""

from flask import Blueprint, render_template

frontend_bp = Blueprint("frontend", __name__)


@frontend_bp.get("/")
def index():
    return render_template("index.html")
