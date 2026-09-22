"""
PDF ingestion: turn an uploaded VR log PDF into raw text ready for
parser.parse_action_log(). Text-extraction only (pypdf) -- these are
text-based exports, not scanned images, per the confirmed sample PDFs.
If a future log turns out to be a scanned/image PDF, this will need an
OCR step (e.g. pytesseract) added here; parse_action_log() itself
doesn't change either way, since it just consumes raw text.
"""

from io import BytesIO

from pypdf import PdfReader


def extract_text(file_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(file_bytes))
    return "\n".join(page.extract_text() or "" for page in reader.pages)
