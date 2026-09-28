# Clean logs (generated)

Generated on 24 Sep 2026 from Dr. Adams' six annotated `.docx` logs.

- `*_clean.txt` is the log as the game exported it. All red text (colour `EE0000`, his comments) was removed. The content is otherwise unchanged; blank lines were collapsed.
- `annotations.csv` (separator `;`, UTF-8) lists his comments. Each comment is linked to the log line it belongs to (`clean_line_no` = line number in the matching `_clean.txt`). `standalone_comment = True` means the comment was on its own line in the document and was assigned to the preceding log line.
- One comment ("korrekt" on `Defibrillator | Start` in the 16-4-32 log) was typed in black, not red. It was removed by hand and added to the CSV.
- The line `Arme können gehoben werden, Sprache normal` is genuine log content: the second line of a multi-line neuro-exam result.
- Use these files as **test inputs** for the tool. Use the CSV as **ground truth** for the validation harness.

**The six annotated `.docx` are not in this repo** — they are source material and live in Sciebo. To regenerate this folder, point the script at the folder that holds `annotated_2026-08-31_with_vitals/` and `annotated_undated_without_vitals/`:

```
python strip_annotations.py <path-to-that-folder>      # or set VR_LOG_SOURCE_DIR
```

Needs `python-docx`. The script prints a clear error if it cannot find the sources, and the one hand fix is built in. Re-running it against the same sources reproduces these files byte for byte.
- 144 comments. The annotation workbook counts 133 because it leaves out the ABCDE legend at the top of the Alaa logs, notes like "Patient allzeit stabil" and some comments that stand on their own line.
