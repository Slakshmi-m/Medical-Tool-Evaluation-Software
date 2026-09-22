# VR Simulation Evaluation Tool — Controller/Model/Service API + Frontend

A Flask application, with a single-page frontend served from the same app. Primary output is a **per-action annotated log** - the same inline-comment style the evaluators already use manually not a point based score system. 

## Architecture

```
run.py                        entry point: creates the app, starts the dev server
app/
  __init__.py                  application factory that registers all controllers
  controllers/                 Controller layer: HTTP routes only
    health_controller.py         GET  /health
    scenario_controller.py       GET  /scenarios, /scenarios/<id>
    evaluation_controller.py     POST /parse, /evaluate/raw, /evaluate/pdf, /evaluate/docx
    frontend_controller.py       GET  /  (serves the single-page UI)
  models/                       Model layer: domain logic + data, no Flask
                                 imports, no HTTP concerns (framework-agnostic)
    scenario_config.py            ABCDE maps, vital-response maps, contraindications,
                                   the low-BG-route check (see Q1-Q6 below)
    rules.py                      Rules 1, 2, 4, 5 + special rules + low-BG-route check
    annotate.py                   findings -> per-action annotated_log / annotated_log_text
    scoring.py                    findings -> sub-scores/overall score (opt-in only)
  services/                     Service layer: adapters to the outside world
    log_parser.py                 raw log text -> structured events; German-phrase
                                   aliases; Vital Log + Patient Talk Log extraction;
                                   scenario auto-detection from the file header
    pdf_ingest.py                 PDF -> text (pypdf)
    docx_ingest.py                DOCX -> text (python-docx)
  templates/
    index.html                    the frontend: upload form, summary panel, annotated table
tests/                          146 unit tests, mirroring app/ (see "Running the tests" below)
```


## What it does

Takes a student's VR session log - a **PDF export, DOCX export, or raw
Action Log text** - plus a scenario type (auto-detected from the file's
header when you upload a PDF or DOCX), and returns:
- **`annotated_log`** — every logged action, each with a `feedback` string:
  `"korrekt"` if nothing was flagged, or the specific issue if it was
  (misordered, delayed, incorrect, unnecessary, or omitted)
- **`annotated_log_text`** — the same thing rendered back into the
  original `<time> | <actor> | <action> | <status> | <detail><feedback>`
  line format, so it can be read side by side against a real instructor
  annotation
- a flat **`findings`** list (the raw, structured version of the same
  flags, with reason codes: `CORRECT_BUT_MISORDERED`, `CORRECT_BUT_DELAYED`,
  `INCORRECT`, `UNNECESSARY_OR_LOW_PRIORITY`, `OMISSION`)
- **`unmapped_actions`** — any action the scenario config doesn't recognize
  yet (currently empty against all three real sample logs)
- **`overall_score`/`subscores`** — only included if you add
  `?include_score=true` to the request; omitted by default

Four scenario configs are wired up: `hemorrhage_l3`, `pe_l2`,
`hypoglycemia_l1`, `healthy_l1`.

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
2. Choose a `.pdf` or `.docx` log file. Leave the scenario field blank to
   auto-detect from the file's header, or type a scenario_id to override.
3. Optionally check "include score".
4. Click Evaluate. You'll see a summary panel (total actions, korrekt,
   flagged, unmapped) followed by the full annotated table, color-coded:
   green feedback text for `korrekt`, amber for a flagged issue, red for
   `INCORRECT`, and italic gray for anything not recognized by the
   scenario config.

Same-origin only right now (frontend and API share host:port via
`run.py`) -- no CORS configuration needed.

## Test it in Postman

1. Open Postman → Import → select `postman_collection.json` from this folder.
2. Run **Health check** first to confirm the server is reachable.
3. Run **Evaluate — upload PDF log directly** or **upload DOCX log directly**:
   select a file in the Body tab's `file` field. Scenario is auto-detected
   from the header unless you fill in the `scenario_id` field.
4. Look at `annotated_log_text` in the response body.
5. Try the other pre-built requests, or write your own body against
   `/evaluate/raw`.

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

Every `/evaluate*` endpoint accepts an optional `?include_score=true`
query parameter to add `overall_score`/`subscores` to the response.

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

### `/evaluate/pdf` and `/evaluate/docx` request (multipart/form-data)
- `file` — the PDF or DOCX (required)
- `scenario_id` — optional text field; overrides auto-detection from the
  file's header if you need to force a specific scenario

Response includes `scenario_id_used`, `scenario_id_source` ("form field" or
"auto-detected from file header"), `header_found`, `vital_log_readings_found`,
`patient_talk_log_entries_found`, plus `annotated_log` /
`annotated_log_text` / `findings` / `unmapped_actions` as above.

**Validated against real, clean (no-instructor-comment) production logs**
for all three scenario types — Hemorrhage L3, PE L2, and Healthy L1 — in
both PDF and DOCX format, through the live restructured server (not just
direct function calls). Results match the flat-file version exactly:
same event counts, same `korrekt` counts, `unmapped_actions: []` for all
three.

## Professor's clarification answers (Q1-Q6) — what changed

All six were answered and are now implemented, not guessed:

- **Q1 (address/breathing rule)**: it's universal, and it's the **A** step
  (Airway) — not B (Breathing) as originally guessed. Every scenario's
  `abcde_map` maps `address_patient`/`check_breathing` to `"A"`. One
  exemption: if the Patient Talk Log shows the patient already
  spontaneously talking near the start of the session, that's accepted as
  proof of Airway + responsiveness, and the omission isn't penalized. See
  `_patient_already_talking` in `app/models/rules.py` — the 30-second grace
  window (`PATIENT_TALK_EXEMPTION_WINDOW_S` in `app/models/scenario_config.py`)
  is a first-pass estimate, not a confirmed cutoff.
  **Residual gap**: this only helps when the patient log has an early talk
  entry. The real Healthy log has zero Patient Talk Log entries, so Rule 1
  still flags the omission there, even though the instructor's own comment
  says the student did it right — the VR system still doesn't log
  Ansprache/Atemkontrolle as a discrete action when the patient never
  speaks.
- **Q2 (insufficient glucose dose)**: a real, scored `INCORRECT` finding.
  `HYPOGLYCEMIA_L1["low_bg_route_check"]` in `scenario_config.py`: below
  40 mg/dl (adjustable — the professor's example was 18), an oral route
  (juice/dextrose tablets) is wrong; IV glucose/infusion is expected. Fixed
  a bug where the rule checked a generic `glucose_administration` action
  with the route hidden in `action_raw`, but real raw-log parsing resolves
  "Traubenzucker" straight to its own `dextrose_tablets` action code — so
  on genuine raw-log input the rule would never have fired. Now checks the
  resolved action code directly.
- **Q3 (no implicit timing threshold)**: the old fixed-number timing check
  (guessed numbers like "oxygen among the first 4 actions") is removed
  entirely. Timing is judged against the Vital Log instead (Q5).
- **Q4 (healthy scenario)**: uses the exact same rule set as every other
  scenario. It produces fewer findings only because a genuinely healthy
  patient's vitals and actions give the rules nothing to flag.
- **Q5 (use the Vital Log)**: `log_parser.parse_vital_log` /
  `parse_patient_talk_log` extract both tables. `rules.rule5_vital_response`
  finds the first reading where a scenario-mapped vital crosses into
  "abnormal" (`VITAL_THRESHOLDS` — standard adult clinical ranges, not
  confirmed by the professor) and checks whether the mapped action followed
  within a severity-scaled window (`VITAL_RESPONSE_WINDOW_BY_SEVERITY`).
  Verified against the real Hemorrhage and PE logs: correctly caught PE's
  SpO2 at 82% (critically low) from the very first reading with oxygen not
  given for another 3+ minutes.
- **Q6 (more logs)**: noted; working with the current three samples for now.

## Real-log findings

- **Rule 2 ordering bug, fixed**: it originally compared *every* status
  event of an action against neighbors, so a misorder finding could land
  on a Stop line instead of the Start line it was actually about. Now uses
  each action's first occurrence only.
- **Scenario config gaps, closed**: `unmapped_actions` surfaced real action
  vocabulary missing from the configs across all three scenarios (`PVK`,
  `Wells/Genfer-Score`, `Monitor anbauen`, `EKG 12-Kanal`/`EKG 3-Kanal`,
  `Neurologische Untersuchung`, `Blutdruckmanschette`, `Pulsoxymetrie`,
  `Blutentnahme`, `BGA durchführen`, `Defibrillator`, and more). All three
  real sample logs now come back with `unmapped_actions: []`.
  **Caveat**: several of these letter assignments (e.g. `PVK`→C,
  `EKG 3-Kanal`→C, `Defibrillator`→order-exempt) are reasonable clinical
  judgment calls, not professor-confirmed values.
- **Two real instructor findings the rules still don't catch (false
  negatives)**: a blood-glucose-should-come-after-other-vitals ordering
  comment, and an EKG timing comment in the Healthy scenario tied to
  clinical indication rather than ABCDE sequence.

## Running the tests

```bash
python -m unittest discover -s tests -v
```

146 tests across every file in `app/`, organized to mirror it exactly:

```
tests/
  models/       test_scenario_config.py, test_rules.py, test_annotate.py, test_scoring.py
  services/     test_log_parser.py, test_pdf_ingest.py, test_docx_ingest.py
  controllers/  test_health_controller.py, test_scenario_controller.py,
                test_evaluation_controller.py, test_frontend_controller.py
  helpers.py    shared event-dict factory used by the Model-layer tests
```

Model tests use synthetic event dicts (no Flask, no I/O). Service tests
for PDF/DOCX generate small in-memory files with `pypdf`/`python-docx`
directly, so extraction is tested against real bytes, not mocks. Controller
tests use Flask's `test_client()` — no live server process needed — and
include regression tests for the two real bugs found earlier: Rule 2
attaching a finding to a Stop line instead of its Start line, and
`rule_low_bg_route` never firing on genuine raw-log-parsed input.

## Known limitations (prototype, not production)

- `ACTION_ALIASES` in `log_parser.py` covers the German phrases seen in the
  sample logs so far — a new action name in a future log falls through to
  a raw slug and won't match any scenario config until added. This doesn't
  fail silently: `unmapped_actions` and a `warning` field name exactly
  which raw action text wasn't recognized, and the corresponding log line
  gets a "not evaluated" feedback instead of a false "korrekt".
- Vital thresholds and response-time windows are standard clinical ranges,
  not professor-confirmed numbers.
- No persistence/auth/etc. — this is a local dev server for a demo, not a
  deployable service (`app.run(debug=False)`; swap for a WSGI server later).
- Frontend and API are same-origin by design (Flask serves both) — if the
  frontend ever needs to be deployed separately, `flask-cors` would need
  to be added to the API.
