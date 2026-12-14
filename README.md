# Medical VR Simulation Evaluation Tool

A Flask application, with a single page frontend served from the same app. Primary output is a **per-action annotated log** - the same inline-comment style the evaluators already use manually. A score (100 minus points per finding, grouped by ABCDE step) comes with it as a proposal; the page can hide it with the "Punkte" switch.

## Architecture

```
run.py                        entry point: creates the app, starts the dev server
app/
  __init__.py                  application factory that registers all controllers
  controllers/                 Controller layer: HTTP routes only
    health_controller.py         GET  /health
    scenario_controller.py       GET  /scenarios, /scenarios/<id>
    evaluation_controller.py     POST /parse, /evaluate/raw, /evaluate/pdf, /evaluate/docx, /evaluate/txt
    report_controller.py         POST /report/docx (evaluation result -> Word report)
    frontend_controller.py       GET  /  (serves the single-page UI)
  models/                       Model layer: domain logic + data, no Flask
                                 imports, no HTTP concerns (framework-agnostic)
    scenario_config.py            6 scenarios (hemorrhage, PE, hypoglycemia, healthy,
                                   myocardial infarction, stroke); ABCDE maps,
                                   vital-response maps, low-BG-route check, and
                                   shared cardiac-arrest constants (CPR timing,
                                   adrenaline dose/interval thresholds)
    rules.py                      Rules 1–5, special_rules, rule_low_bg_route,
                                   rule_oxygen_flow_adequacy, and the evaluate()
                                   orchestrator that runs all rules in sequence
    resuscitation.py              cardiac-arrest detection (from vitals or CPR entry)
                                   + arrest/drug rules shared by every scenario:
                                   CPR timing, adrenaline in arrest, norepinephrine
                                   needs-fluids check, induction drugs on a conscious
                                   patient, contraindications during CPR; ROSC
                                   detection and the ERC post-resuscitation checks
    annotate.py                   findings -> per-action annotated_log / annotated_log_text;
                                   arrest and ROSC marker rows
    scoring.py                    findings -> score: 100 minus points per finding, by ABCDE step
  services/                     Service layer: adapters to the outside world
    log_parser.py                 raw log text -> structured events; German-phrase
                                   aliases; Vital Log + Patient Talk Log extraction;
                                   scenario auto-detection from the file header
    pdf_ingest.py                 PDF -> text (pypdf)
    docx_ingest.py                DOCX -> text (python-docx)
    txt_ingest.py                 TXT -> text (UTF-8/UTF-16/cp1252 decoding)
    docx_report.py                evaluation result -> .docx report (python-docx)
  templates/
    index.html                    the frontend: upload form, summary panel, annotated table
tests/                          468 tests, mirroring app/ (see "Running the tests" below)

PROJECT_OVERVIEW.md           the project: data, clinical rules, open questions
docs/                         the clinical reference the rules are built on
data/clean_logs/              test inputs + ground truth (annotations.csv: Dr. Adams, annotations_becker.csv: Amelie Becker)
tools/exe_build/              packs the app into an .exe for the UKK computers
tools/validation/             compares the tool's verdicts with an annotator's comments
report/                       the LaTeX project report
```

**Start with `PROJECT_OVERVIEW.md`.** The source documents it refers to (the
annotated `.docx` logs, the meeting transcript, the recordings) are in Sciebo,
not in this repo — what is kept here is the extract.


## What it does

Takes a student's VR session log - a **PDF export, DOCX export, TXT
export, or raw Action Log text** - plus a scenario type (auto-detected from
the file's header when you upload a PDF, DOCX or TXT), and returns:
- **`annotated_log`** — every logged action, each with a `feedback` string:
  `"korrekt"` if nothing was flagged, or the specific issue if it was
  (misordered, delayed, incorrect, unnecessary, or omitted). The decision
  from the header ("Entscheidung: …") is added as the last row and judged
  where the scenario says which decision is right
- **`annotated_log_text`** — the same thing rendered back into the
  original `<time> | <actor> | <action> | <status> | <detail><feedback>`
  line format, so it can be read side by side against a real instructor
  annotation
- a flat **`findings`** list (the raw, structured version of the same
  flags, with reason codes: `CORRECT_BUT_MISORDERED`, `CORRECT_BUT_DELAYED`,
  `UNNECESSARY_OR_LOW_PRIORITY` (all three: "korrekt" with a note),
  `INCORRECT`, `INSUFFICIENT`, `WRONG_DOSE`, `OMISSION`)
- **`unmapped_actions`** — any action the scenario config doesn't recognize
  yet (currently empty for all 19 logs in `data/clean_logs/`)
- **`score`** — `total` out of `max` (100), and per group (`A`–`E`,
  `resuscitation`, `other`) the points `deducted` and the `findings`
  counted. Every finding carries its `group` and the `points` it cost (0 for
  a note marked `no_deduction`, and the ABCDE order costs at most 15), every
  row of the annotated log its ABCDE `step`. `overall_score` repeats the
  total for older callers. Dr. Adams decided on 7 Dec 2026 to keep the
  score; the points per finding code are a team proposal he did not object
  to, not yet validated against rated sessions (see `app/models/scoring.py`)

Six scenario configs are wired up: `hemorrhage_l3`, `pe_l2`,
`hypoglycemia_l1`, `healthy_l1`, `myocardial_infarction_l2`, `stroke_l2`.
Cardiac arrest, resuscitation and the steps after a return of spontaneous
circulation (ROSC) are handled for every scenario
(`app/models/resuscitation.py`). Every rule, its source and whether it is
implemented are listed in Appendix C of the report.

## Run it locally

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5050` in a browser for the frontend, or use
Postman against the same base URL for the raw API.


## Using the frontend

1. Go to `http://127.0.0.1:5050/`.
2. Choose a `.pdf`, `.docx` or `.txt` log file. Leave the scenario field
   blank to auto-detect from the file's header, or type a scenario_id to
   override. `.txt` files can be UTF-8, UTF-16 (Notepad "Unicode") or
   Windows "ANSI" (cp1252) -- the encoding is detected automatically.
3. Click Evaluate. You'll see a summary panel (total actions, korrekt,
   flagged, unmapped) followed by the full annotated table, color-coded:
   green feedback text for `korrekt`, amber for a flagged issue, red for
   `INCORRECT`, and italic gray for anything not recognized by the
   scenario config.
4. Save the result from the **Download ▾** menu: **PDF Report** (browser
   print-to-PDF) or **Word Report** (a landscape `.docx` with the same
   header, summary and color-coded table, editable in Word).

For the raw API: import `postman_collection.json` into Postman, or hit the
endpoints listed below directly.

## Endpoints

| Method | Path | Controller | Purpose |
|---|---|---|---|
| GET | `/` | frontend_controller | the single-page UI |
| GET | `/health` | health_controller | liveness check |
| GET | `/scenarios` | scenario_controller | list available scenario configs |
| GET | `/scenarios/<scenario_id>` | scenario_controller | full config for one scenario |
| POST | `/parse` | evaluation_controller | raw Action Log text → structured events + Vital Log + Patient Talk Log (no evaluation) |
| POST | `/evaluate/raw` | evaluation_controller | raw Action Log text + scenario_id → annotated log |
| POST | `/evaluate/pdf` | evaluation_controller | upload a log PDF directly → annotated log |
| POST | `/evaluate/docx` | evaluation_controller | upload a log DOCX directly → annotated log |
| POST | `/evaluate/txt` | evaluation_controller | upload a log TXT directly → annotated log |
| POST | `/report/docx` | report_controller | an `/evaluate*` JSON result → downloadable `.docx` report |


### `/evaluate/raw` request body
```json
{
  "scenario_id": "hemorrhage_l3",
  "raw_log": "11:08:04 | 2:12 | Diane | Blutdruckmanschette | Start | Anlage rechts\n11:08:05 | 2:13 | Diane | Pulsoxymetrie | Start | Anlage Rechts"
}
```
`raw_log` can be just the Aktion Log lines, as above, or a **single string**
containing the full export — Vital Log and Patient Talk Log sections
included, exactly as they appear in a real export. Both are parsed
automatically out of that same string using the `Vital Log:` /
`Patient Talk Log:` section headers. For example:
```json
{
  "scenario_id": "hemorrhage_l3",
  "raw_log": "11:08:04 | 2:12 | Diane | Blutdruckmanschette | Start | Anlage rechts\n11:08:05 | 2:13 | Diane | Pulsoxymetrie | Start | Anlage Rechts\nVital Log:\nUhrzeit | Zeit | GCS | HR | RR | OXY | MEAN | SYS | DIA\n11:08:10 | 2:18 | 13 | 87 | 26 | 93 | 82 | 94 | 67\nPatient Talk Log:\n11:08:00 | 2:08 | Mir ist so schwindelig."
}
```
The response's `vital_log_readings_found` / `patient_talk_log_entries_found`
fields confirm how many rows of each were picked up.

### `/evaluate/pdf`, `/evaluate/docx` and `/evaluate/txt` request (multipart/form-data)
- `file` — the PDF, DOCX or TXT (required)
- `scenario_id` — optional text field; overrides auto-detection from the
  file's header if you need to force a specific scenario

Response includes `scenario_id_used`, `scenario_id_source` ("form field" or
"auto-detected from file header"), `header_found`, `vital_log_readings_found`,
`patient_talk_log_entries_found`, plus `annotated_log` /
`annotated_log_text` / `findings` / `unmapped_actions` as above.

### `/report/docx` request body
The JSON response of any `/evaluate*` request, sent back as-is. Only
`annotated_log` is required; `scenario`, `header_found`, `unmapped_actions`
and `overall_score` are included in the report when present. Returns the
report as a `.docx` attachment named
`evaluation_<scenario_id_used>_<YYYYMMDD-HHMM>.docx`. Nothing is stored
server-side.

The web page also sends the text it displays, so the report matches the
screen. Both fields are optional:
- `feedback_display` on an `annotated_log` row: the feedback as a sentence.
  Without it, the report shows the row's raw `feedback`.
- `summary_sections`: the Student Summary, as a list of
  `{"title": ..., "paragraphs": [...], "items": [...]}`. Without it, the report
  has no Student Summary.


## Running the tests

```bash
python -m unittest discover -s tests -v
```

468 tests across every file in `app/`, organized to mirror it exactly:

```
tests/
  models/       test_scenario_config.py, test_rules.py, test_annotate.py, test_scoring.py,
                test_annotate_arrest.py, test_resuscitation.py, test_post_rosc.py,
                test_npc_orders_and_adams_rules.py
  services/     test_log_parser.py, test_pdf_ingest.py, test_docx_ingest.py,
                test_txt_ingest.py, test_docx_report.py, test_dose_and_volume_parsing.py
  controllers/  test_health_controller.py, test_scenario_controller.py,
                test_evaluation_controller.py, test_report_controller.py,
                test_frontend_controller.py, test_arrest_and_vital_notice.py,
                test_post_rosc_end_to_end.py,
                test_frontend_language.py (+ frontend_text_harness.js, needs Node)
  helpers.py    shared event-dict factory used by the Model-layer tests
```

Model tests use synthetic event dicts (no Flask, no I/O). Service tests for
PDF/DOCX generate small in-memory files with `pypdf`/`python-docx` directly,
so extraction is tested against real bytes, not mocks. Controller tests use
Flask's `test_client()` — no live server process needed.

## Checking the tool against Dr. Adams' annotations

```bash
python tools/validation/compare_annotations.py
```

Runs the tool on every log that has comments in
`data/clean_logs/annotations.csv` and compares its output with each comment,
line by line. It prints the detected scenario and score per session, the
outcome table and agreement metrics of the report's evaluation section
(recall, precision, specificity, Cohen's kappa, with Wilson intervals), and
the late reactions to vital signs together with the comment on that line.
The protocol is described at the top of the script. Run it after every change
to a rule and update the report's numbers when they change. `--points-only`
counts a line as flagged only if a finding on it costs points (notes without
points count as "korrekt"), the "points only" rows of the report's Table 5.

## Formatting and linting

Ruff is configured in `pyproject.toml`. Install once (`pip install ruff`),
then before committing:

```bash
python -m ruff check .    # or: ruff check --fix .
python -m ruff format .
```

## Known limitations (prototype, not production)

- `ACTION_ALIASES` in `log_parser.py` covers the German phrases seen in the
  sample logs so far — a new action name in a future log falls through to
  a raw slug and won't match any scenario config until added. This doesn't
  fail silently: `unmapped_actions` and a `warning` field name exactly
  which raw action text wasn't recognized, and the corresponding log line
  gets a "not evaluated" feedback instead of a false "korrekt".
- Vital thresholds and response-time windows are standard clinical ranges,
  not professor-confirmed numbers.
- No persistence/auth/etc. — the tool runs locally on one computer.
  `python run.py` uses Flask's development server; the `.exe` built in
  `tools/exe_build/` serves the app with waitress instead.
- Frontend and API are same-origin by design (Flask serves both) — if the
  frontend ever needs to be deployed separately, `flask-cors` would need
  to be added to the API.
