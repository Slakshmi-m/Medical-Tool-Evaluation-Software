"""Split annotated PDF logs into (a) a clean log exactly as the game exported it
and (b) a CSV of the annotator's comments, each linked to its log line.

The PDF counterpart of strip_annotations.py (which reads Dr. Adams' .docx):
Amelie Becker sent her annotated logs as PDF on 14 Dec 2026. Her comments are
the red text (colour EE0000), as in his documents. Each text block of the PDF is
one paragraph of the original document; lines wrapped by the page width are
joined again, and a Wingdings arrow is written as "→".

    python strip_annotations_pdf.py <folder with the PDFs>   # or set VR_LOG_PDF_DIR

Needs PyMuPDF (pip install pymupdf), only for regenerating these files; the
tool itself does not use it. The PDFs are not in this repo (they are in Sciebo).
"""

import csv
import glob
import os
import re
import sys
import unicodedata

try:
    import pymupdf
except ImportError:
    sys.exit("PyMuPDF is needed to read the PDFs: pip install pymupdf")

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_NAME = "annotations_becker.csv"
RED = 0xEE0000
ENTRY = re.compile(r"^\s*\d{1,2}:\d{2}:\d{2}\s*\|")
SECTIONS = ("Aktion Log:", "Vital Log:", "Patient Talk Log:")
KNOWN = re.compile(
    r"^(Modul|Patient|Datum|Start|Ende|Dauer|Entscheidung|NPC Team|Aktion Log|Log|Vital Log"
    r"|Patient Talk Log|Uhrzeit)\b"
)


def nfc(text: str) -> str:
    # macOS writes umlauts in file names as two code points; the logs use one
    return unicodedata.normalize("NFC", text)


def span_text(span: dict) -> str:
    return "→" if "Wingdings" in span["font"] else span["text"]


def join(lines: list[str]) -> str:
    out = ""
    for part in lines:
        if not out:
            out = part
        elif out.endswith((" ", "-")) or part.startswith(" "):
            out += part  # a hyphen at a line break belongs to the word ("B-Assessment")
        else:
            out += " " + part
    return re.sub(r"[ \t]+", " ", out).strip()


def paragraphs(path: str):
    """(black text, red text) per paragraph of the PDF."""
    for page in pymupdf.open(path):
        for block in page.get_text("dict")["blocks"]:
            black, red = [], []
            for line in block.get("lines", []):
                spans = line["spans"]
                b = "".join(span_text(s) for s in spans if s["color"] != RED)
                r = "".join(span_text(s) for s in spans if s["color"] == RED)
                if b.strip():
                    black.append(b)
                if r.strip():
                    red.append(r)
            yield nfc(join(black)), nfc(join(red))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    src = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("VR_LOG_PDF_DIR", "")
    sources = sorted(glob.glob(os.path.join(src, "*.pdf"))) if src else []
    if not sources:
        sys.exit(
            "No annotated PDF found. Usage: python strip_annotations_pdf.py <folder with the PDFs>"
        )
    print(f"reading {len(sources)} annotated PDF from {os.path.abspath(src)}")
    rows, odd = [], []
    for path in sources:
        name = nfc(os.path.splitext(os.path.basename(path))[0])
        clean, last_entry, last_line = [], None, None
        for black, red in paragraphs(path):
            if black:
                if black in SECTIONS:
                    clean.append("")  # blank line before each section, as in the export
                clean.append(black)
                last_line = (len(clean), black)
                if ENTRY.match(black):
                    last_entry = last_line
                elif not KNOWN.match(black):
                    odd.append((name, black))
            if red:
                # A comment of its own belongs to the line above it: the last log
                # entry, or a header line such as "Entscheidung: ..." before the log
                anchor = last_line if black else (last_entry or last_line)
                rows.append(
                    {
                        "file": name,
                        "clean_line_no": anchor[0] if anchor else "",
                        "log_line": anchor[1] if anchor else "",
                        "comment_de": red,
                        "standalone_comment": not black,
                    }
                )
        with open(
            os.path.join(HERE, name + "_clean.txt"), "w", encoding="utf-8", newline="\n"
        ) as fh:
            fh.write("\n".join(clean) + "\n")
    with open(os.path.join(HERE, CSV_NAME), "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print("comments:", len(rows))
    print("non-log black lines (check):")
    for name, line in odd:
        print("  ", name, "|", line)


if __name__ == "__main__":
    main()
