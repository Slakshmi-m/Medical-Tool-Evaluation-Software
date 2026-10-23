"""Split Dr. Adams' annotated .docx logs into (a) a clean log exactly as the
game exported it and (b) a CSV of his comments, each linked to its log line.
Comments are the red runs (font colour EE0000) in the documents."""
import csv
import glob
import os
import re
import sys

import docx  # pip install python-docx

HERE = os.path.dirname(os.path.abspath(__file__))
# The annotated .docx are NOT in this repo -- they are source material and live
# in Sciebo. Point this at the folder holding annotated_2026-08-31_with_vitals/
# and annotated_undated_without_vitals/:
#   python strip_annotations.py <path>     or  set VR_LOG_SOURCE_DIR
# The default is the old project layout, one level above the repo.
DEFAULT_SRC = os.path.join(HERE, '..', '..', '..', 'data')
U = sys.argv[1] if len(sys.argv) > 1 else (os.environ.get('VR_LOG_SOURCE_DIR') or DEFAULT_SRC)
U = os.path.abspath(U) + os.sep
OUT = HERE + os.sep
os.makedirs(OUT, exist_ok=True)
ENTRY = re.compile(r'^\s*\d{1,2}:\d{2}:\d{2}\s*\|')
KNOWN = re.compile(r'^(Modul|Patient|Datum|Start|Ende|Dauer|Entscheidung|NPC Team|Aktion Log|Log|Vital Log|Patient Talk Log|Uhrzeit)\b')
rows, odd = [], []
sources = sorted(glob.glob(U + 'annotated_2026-08-31_with_vitals/*.docx') + glob.glob(U + 'annotated_undated_without_vitals/*.docx'))
if not sources:
    # Fall back: treat the directory itself as a flat collection of .docx files
    sources = sorted(glob.glob(U + '*.docx'))
if not sources:
    sys.exit(
        "No annotated .docx found under " + U + "\n"
        "Either pass a folder containing annotated_2026-08-31_with_vitals/ and\n"
        "annotated_undated_without_vitals/ subfolders, or a folder with .docx files\n"
        "directly inside it, for example:\n"
        "  python strip_annotations.py /Users/chilu/Uni-klinik\\ Case\\ study/new\\ logs"
    )
print(f"reading {len(sources)} annotated .docx from {U}")
for f in sources:
    name = os.path.splitext(os.path.basename(f))[0]
    clean_lines, last_entry = [], None
    for p in docx.Document(f).paragraphs:
        black = ''.join(r.text for r in p.runs if not (r.font.color and r.font.color.type and str(r.font.color.rgb) == 'EE0000'))
        red = ''.join(r.text for r in p.runs if (r.font.color and r.font.color.type and str(r.font.color.rgb) == 'EE0000')).strip()
        if black.strip() or not red:
            line = black.rstrip()
            clean_lines.append(line)
            if ENTRY.match(line):
                last_entry = (len(clean_lines), line)
            elif line.strip() and not KNOWN.match(line.strip()):
                odd.append((name, line))
        if red:
            anchor = last_entry if (ENTRY.match(black) or not black.strip()) else (len(clean_lines), black)
            rows.append({'file': name, 'clean_line_no': anchor[0] if anchor else '', 'log_line': anchor[1].strip() if anchor else '',
                         'comment_de': red, 'standalone_comment': not black.strip()})
    # Known comment typed in black instead of red (16-4-32 log): move it to the CSV.
    for i, l in enumerate(clean_lines):
        if l.endswith('| Defibrillator angeschlossenkorrekt'):
            clean_lines[i] = l[:-len('korrekt')]
            rows.append({'file': name, 'clean_line_no': '', 'log_line': clean_lines[i].strip(),
                         'comment_de': 'korrekt (typed in black in the original, removed by hand)', 'standalone_comment': False})
    # collapse runs of blank lines
    text = re.sub(r'\n{3,}', '\n\n', '\n'.join(clean_lines)).strip() + '\n'
    open(OUT + name + '_clean.txt', 'w', encoding='utf-8', newline='\n').write(text)  # LF on every OS
with open(OUT + 'annotations.csv', 'w', newline='', encoding='utf-8-sig') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=';'); w.writeheader(); w.writerows(rows)
print('comments:', len(rows)); print('non-log black lines (check):'); [print('  ', n, '|', l) for n, l in odd]
