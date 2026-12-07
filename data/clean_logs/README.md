# Clean logs (generated)

Two generations of Dr. Adams' annotated `.docx` logs, stripped to the game's export:

- **Six older logs** (S4–S9 in `PROJECT_OVERVIEW.md`; the `2026-8-31_*` and `*_Alaa_*` files), generated on 24 Sep 2026. Their 144 comments are no longer in `annotations.csv`; they are in the git history (the CSV before PR #6).
- **Eight newer logs** (`UKK_VR_LogExport_Stufe *`), added with PR #6 on 23 Oct 2026. `annotations.csv` holds **their 142 comments**. This is the ground truth for `tools/validation/compare_annotations.py` and for section 6 of the report.

- `*_clean.txt` is the log as the game exported it. All red text (colour `EE0000`, his comments) was removed. The content is otherwise unchanged; blank lines were collapsed.
- `annotations.csv` (separator `;`, UTF-8) lists his comments. Each comment is linked to the log line it belongs to (`clean_line_no` = line number in the matching `_clean.txt`). `standalone_comment = True` means the comment was on its own line in the document and was assigned to the preceding log line.
- One comment ("korrekt" on `Defibrillator | Start` in the 16-4-32 log) was typed in black, not red. It was removed by hand and added to the CSV.
- The line `Arme können gehoben werden, Sprache normal` is genuine log content: the second line of a multi-line neuro-exam result.
- Use these files as **test inputs** for the tool. Use the CSV as **ground truth** for the validation harness (`python tools/validation/compare_annotations.py` from the repo root).

**The annotated `.docx` are not in this repo** — they are source material and live in Sciebo. To regenerate this folder, point the script at the folder that holds `annotated_2026-08-31_with_vitals/` and `annotated_undated_without_vitals/`:

```
python strip_annotations.py <path-to-that-folder>      # or set VR_LOG_SOURCE_DIR
```

Needs `python-docx`. The script prints a clear error if it cannot find the sources, and the one hand fix is built in. Re-running it against the same sources reproduces these files byte for byte.
If the folder holds no such subfolders, the script falls back to every `.docx` in it (added with PR #6 for the newer logs).

- On the six older logs: 144 comments. The annotation workbook counts 133 because it leaves out the ABCDE legend at the top of the Alaa logs, notes like "Patient allzeit stabil" and some comments that stand on their own line.
