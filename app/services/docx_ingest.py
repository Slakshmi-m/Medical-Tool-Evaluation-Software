"""
DOCX ingestion: turn an uploaded VR log .docx into raw text ready for
parser.parse_action_log(). Each paragraph becomes one line, joined with
'\n' -- reassemble_wrapped_lines() in parser.py already handles any
entry whose detail text spans multiple paragraphs (a soft return inside
one log cell shows up as separate paragraphs here), so no docx-specific
reassembly is needed beyond what PDF ingestion already requires.
"""

from io import BytesIO

from docx import Document


def extract_text(file_bytes: bytes) -> str:
    doc = Document(BytesIO(file_bytes))
    return "\n".join(p.text for p in doc.paragraphs)
