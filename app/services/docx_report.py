"""
Word report: render an evaluation result (the JSON an /evaluate* route
returns) as a .docx the evaluator can keep, share, or edit further. Same
content as the on-screen view and the print-to-PDF report -- scenario,
session header, summary counts, then the per-action annotated table,
color-coded the same way the frontend colors its rows.
"""

from datetime import datetime
from io import BytesIO

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.models.annotate import summarize_annotated_log

REPORT_TITLE = "VR Evaluation Tool — Evaluation Report"
HEADER_FIELDS = ("Modul", "Patient", "Datum", "Start", "Ende", "Dauer", "Entscheidung", "NPC Team")
TABLE_COLUMNS = ("Time", "Actor", "Action", "Status", "Detail", "Feedback")
# A4 landscape with 1.5 cm margins leaves 26.7 cm; Detail/Feedback get the most
COLUMN_WIDTHS = (Cm(1.6), Cm(2.6), Cm(4.2), Cm(1.8), Cm(7.0), Cm(9.5))

# Same palette as the frontend's CSS variables (--green, --amber, --red, ...)
GREEN = RGBColor(0x1A, 0x7F, 0x37)
AMBER = RGBColor(0x9A, 0x67, 0x00)
RED = RGBColor(0xCF, 0x22, 0x2E)
MUTED = RGBColor(0x63, 0x6C, 0x76)
AMBER_BG = "FFF8C5"
RED_BG = "FFEBE9"
GRAY_BG = "F6F8FA"


def build_report_docx(result: dict, generated_at: datetime | None = None) -> bytes:
    generated_at = generated_at or datetime.now()
    annotated_log = result.get("annotated_log") or []

    doc = Document()
    _set_landscape_a4(doc.sections[0])
    doc.styles["Normal"].font.size = Pt(10)

    doc.add_heading(REPORT_TITLE, level=1)
    scenario = result.get("scenario") or result.get("scenario_id_used") or "?"
    meta = f"Scenario: {scenario}  |  Generated: {generated_at:%Y-%m-%d %H:%M}"
    if result.get("overall_score") is not None:
        meta += f"  |  Score: {result['overall_score']}"
    doc.add_paragraph().add_run(meta).font.color.rgb = MUTED

    header = result.get("header_found") or {}
    header_fields = [(key, header[key]) for key in HEADER_FIELDS if header.get(key)]
    if header_fields:
        doc.add_heading("Session", level=2)
        for key, value in header_fields:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            p.add_run(f"{key}: ").bold = True
            p.add_run(str(value))

    doc.add_heading("Summary", level=2)
    _add_summary_table(doc, summarize_annotated_log(annotated_log))
    unmapped = result.get("unmapped_actions") or []
    if unmapped:
        names = ", ".join(str(u.get("action_raw", "?")) for u in unmapped)
        run = doc.add_paragraph().add_run(f"Not recognized by the scenario config: {names}")
        run.font.color.rgb = MUTED

    _add_student_summary(doc, result.get("summary_sections"))

    doc.add_heading("Annotated log", level=2)
    _add_annotated_table(doc, annotated_log)

    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _set_landscape_a4(section):
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Cm(29.7)
    section.page_height = Cm(21.0)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(1.5))


def _add_summary_table(doc, counts: dict):
    # Same cards as the page: rows with no feedback are neither shown nor totalled
    stats = [
        (counts["total_actions"] - counts["no_feedback"], "total actions", None),
        (counts["korrekt"], "korrekt", GREEN),
        (counts["flagged"], "flagged", AMBER),
        (counts["not_evaluated"], "not evaluated", MUTED),
    ]
    table = doc.add_table(rows=2, cols=len(stats))
    for i, (num, label, color) in enumerate(stats):
        num_cell, label_cell = table.cell(0, i), table.cell(1, i)
        _write_cell(num_cell, str(num), size=Pt(16), bold=True, color=color)
        _write_cell(label_cell, label, size=Pt(8), color=MUTED)
        for cell in (num_cell, label_cell):
            cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
            _shade(cell, GRAY_BG)


def _add_student_summary(doc, sections):
    """The summary as the page wrote it. Left out when a caller doesn't send one."""
    if not isinstance(sections, list):
        return
    sections = [s for s in sections if isinstance(s, dict)]
    if not sections:
        return
    doc.add_heading("Student Summary", level=2)
    for section in sections:
        doc.add_heading(str(section.get("title") or ""), level=3)
        for text in _as_list(section.get("paragraphs")):
            doc.add_paragraph(str(text))
        for text in _as_list(section.get("items")):
            doc.add_paragraph(str(text), style="List Bullet")


def _as_list(value) -> list:
    return value if isinstance(value, list) else []


def _add_annotated_table(doc, annotated_log: list[dict]):
    table = doc.add_table(rows=1, cols=len(TABLE_COLUMNS))
    table.style = "Table Grid"
    table.autofit = False
    for column, width in zip(table.columns, COLUMN_WIDTHS, strict=True):
        column.width = width

    header_row = table.rows[0]
    _repeat_as_header_row(header_row)
    for cell, width, title in zip(header_row.cells, COLUMN_WIDTHS, TABLE_COLUMNS, strict=True):
        cell.width = width
        _write_cell(cell, title, bold=True, color=MUTED)
        _shade(cell, GRAY_BG)

    for e in annotated_log:
        feedback = e.get("feedback") or ""
        color, background, italic = _row_style(feedback, e.get("feedback_code"))
        values = (
            _format_time(e.get("time_s")),
            e.get("actor") or "",
            e.get("action_raw") or e.get("action") or "",
            e.get("status") or "",
            e.get("detail") or "",
        )
        cells = table.add_row().cells
        # values is one short of cells/COLUMN_WIDTHS: the last (Feedback) cell
        # is written separately below because it has color/italic styling.
        for cell, width, value in zip(cells, COLUMN_WIDTHS, values, strict=False):
            cell.width = width
            _write_cell(cell, str(value))
        cells[-1].width = COLUMN_WIDTHS[-1]
        # The raw feedback still decides the colors above; the page may send the
        # sentence it displays for that feedback, and the report shows the same.
        _write_cell(cells[-1], str(e.get("feedback_display") or feedback), color=color, italic=italic)
        if background:
            for cell in cells:
                _shade(cell, background)


def _row_style(feedback: str, code):
    """-> (feedback text color, row background or None, italic). Same
    classification as rowClassFor() in index.html."""
    if not feedback:
        return None, None, False
    if feedback == "korrekt":
        return GREEN, None, False
    if feedback.startswith("not evaluated"):
        return MUTED, None, True
    if code == "INCORRECT":
        return RED, RED_BG, False
    return AMBER, AMBER_BG, False


def _format_time(time_s) -> str:
    """Elapsed seconds -> 'm:ss', same as formatTime() in index.html."""
    if not isinstance(time_s, int):
        return "?"
    return f"{time_s // 60}:{time_s % 60:02d}"


def _write_cell(cell, text: str, size=Pt(9), bold=False, italic=False, color=None):
    run = cell.paragraphs[0].add_run(text)
    run.font.size = size
    if bold:
        run.bold = True
    if italic:
        run.italic = True
    if color is not None:
        run.font.color.rgb = color


def _shade(cell, hex_fill: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _repeat_as_header_row(row):
    """Repeat this row at the top of every page the table spans."""
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    row._tr.get_or_add_trPr().append(tbl_header)
