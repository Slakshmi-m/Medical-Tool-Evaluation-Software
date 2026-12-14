# VR Emergency-Training Log Evaluation — Project Overview

**Case study:** MAIT, TH Köln × Uniklinik Köln (UKK)
**Document version:** 1.6, 14 Dec 2026
**Maintainer:** Henning & Team
**Status:** Contains open questions (❓) that still need answers. Nothing marked ❓ may be treated as a requirement.

---

## 0. Read this first

This file is the entry point. Source documents (annotated `.docx`, meeting transcripts, target-flow `.docx`, hardware e-mail, kick-off slides) live in Sciebo — the repo keeps the extracts: [`docs/nba_target_flow.md`](docs/nba_target_flow.md), [`docs/clinical_sources.md`](docs/clinical_sources.md), and `data/clean_logs/`.

**Markers:** ✅ decided · ❓ open · 🔎 inferred from data, not confirmed by a person.

Dr. Adams does not have a fully precise clinical spec in his head — his 21 Sep and 28 Sep statements are directional and often hedged. Treat them as guidance to iterate on, not as firm requirements. Prefer more real logs and correcting the tool's PDF output over pinning down clinical rules up front.

---

## 1. The project in one paragraph

Uniklinik Köln trains medical students and physicians in emergencies with a multiplayer VR simulation from a Swiss vendor (name unknown to the team). After each session the game exports a text log: every action with a timestamp, plus (in newer versions) vital signs and what the virtual patient said. Today a clinician (Dr. Niels Adams) evaluates these logs by hand: he writes red comments next to each action, judged against the **ABCDE scheme**. The goal of this case study is **a tool that evaluates an exported log automatically**. It should return, per action, a verdict with a machine-readable reason plus feedback a student can act on. The feedback must be traceable to explicit clinical rules.

✅ **What the project is really about (Henning, 24 Sep):** there are **no formal requirements** from the course. The goal is to solve a real problem for Dr. Adams, UKK and the students: **after a VR session there is currently no timely feedback or evaluation.** The only feedback is Dr. Adams annotating a log by hand, and that does not scale. Every decision in this project should be judged by whether it helps solve this problem.

**How sessions were evaluated before (Henning, 24 Sep):** rarely at all. When they were, a physician was in the room, followed the game live and heard everything, including the team's communication. The feedback was verbal and not written down. For the physicians it took far too much time. **Dr. Adams' annotations of the six logs were the first evaluation ever based on logs alone, and he made them because we asked him to.** So they show what can be judged *from a log*. They do not show everything a physician in the room would give feedback on. In particular, they say nothing about how important communication is. The tool replaces the physician in the room, not a log annotator.

---

## 2. People and organisations

| Who | Role | Notes |
|---|---|---|
| Prof. Dr. Elena Algorri | TH Köln, Robotics and Software Engineering, Institute for Automation and IT. Supervises the case study | Author of the kick-off slides (30 Jul 2026) |
| Dr. Niels Adams ("NBA") | Clinician at UKK. Domain expert, writes the reference annotations. **Our only channel to the vendor** | 🔎 "NBA" in the file names = probably Niels B. Adams (e-mail niels.b.adams@…), not confirmed. Spoken as "Nils"; his e-mail signature says **Niels** |
| Amelie Becker | Uni Köln. **Second annotator** since 14 Dec 2026 | Sent five logs she annotated in red, with three AWMF guidelines (Dr. Adams in CC). Role not stated. Her comments and the rules taken from them: `docs/clinical_sources.md`, section "Amelie Becker" |
| Rabi Datta | UKK. CC on the hardware e-mail | Role unknown (low priority) |
| Swiss VR vendor | Develops the VR game and the log export | Name unknown to the team. **No direct contact**: everything goes through UKK / Dr. Adams |
| Students (6) | Split into 2 groups of 3 | The other group's task is **not yet defined** |
| **Our group** | **Henning, Sreelakshmi, Kareem** | Sreelakshmi (GitHub `Slakshmi-m`) wrote the current tool (§7). Her repo is the **official team repo**. This file moves there once it has been checked |
| Player avatars (Siegrid, Diane, Elena, Dirk, …) | Names typed in by whoever played | Probably UKK students or staff. Identities unknown and not needed. On 17 Aug our team played too ("hennio" = Henning, "Alaa") |

**Timeline**

| Date | Event |
|---|---|
| 15 Jul 2026 | Dr. Adams sends the specs of the UKK VR PCs (see §5.6) |
| 30 Jul 2026 | Kick-off slides by Prof. Algorri ("The use of LLMs to automatically evaluate VR medical training videos") |
| 17 Aug 2026 | Visit to the UKK VR room. Students play the game, logs and 4 audio recordings are made |
| 31 Aug 2026 | New export format with header, Vital Log and Patient Talk Log (3 sessions) |
| before 21 Sep | Dr. Adams annotates 6 logs (red comments) |
| 21 Sep 2026 | Clarification meeting with Dr. Adams (transcript in folder). Claude writes the status and roadmap documents |
| 24 Sep 2026 | The tool repository is cloned into the project folder. This document is created |
| 28 Sep 2026 | Prototype demo with Dr. Adams. He liked what he saw, in particular the DELAYED timing findings (*"Perfect, this is one point we would really like to have for the students"*). He will install the `.exe` himself once it is on Sciebo and will send 10–20 more annotated logs this and next week. For known scenarios he will use the tool to pre-annotate and only correct the PDF output; for entirely new scenarios he still annotates from scratch |
| 21–23 Oct 2026 | New scenarios myocardial infarction and stroke (PR #5) and the cardiac-arrest / resuscitation rules for every scenario, agreed with the UKK team (PR #6) |
| 2–9 Nov 2026 | Results page reworked: feedback as sentences, filters, timeline, dark mode, German/English toggle, CI (PRs #7–#9). 9 Nov: Dr. Adams calls a score "not necessary" (§3) |
| 9–11 Nov 2026 | Score by ABCDE step, ABCDE summary board, printable feedback sheet (branch `feat/abcde-summary-score`) |
| 29 Nov 2026 | Orders to NPCs judged as the ordered action, five rules from Dr. Adams' written comments, "Punkte" switch to hide the score; new `.exe` on Sciebo and Google Drive; e-mail to Dr. Adams with the scoring scheme and open questions (Q-N22–Q-N25) |
| 9–10 Nov 2026 | Five sessions played (Blutung, Hypoglykämie ×2, Lungenarterienembolie ×2), later annotated by Amelie Becker |
| 7 Dec 2026 | Rule 1 refined for a talking patient (R1a softens R1, no longer skips it); validation harness `tools/validation/compare_annotations.py`; project report in `report/`. Dr. Adams keeps the score and sends the ERC post-resuscitation algorithm; ROSC detection and post-ROSC checks (R16, branch `feat/post-rosc`), report updated. The `.exe` still has to be rebuilt with this code |
| 14 Dec 2026 | Amelie Becker's five annotated logs (94 comments) arrive by e-mail. From both annotators: ABCDE order judged by phase, cancelled actions count as not done, hypoglycaemia route by GCS, the decision at the end judged (C16), blood draw before the infusion, order deductions capped (branch `feat/becker-logs`) |

---

## 3. Scope

✅ **In scope (Henning, 24 Sep):**
- An evaluation system for **future** exported logs: upload a log, detect or select the scenario, evaluate it, show the results. The current code base (§7) is the starting point.
- Clinical rules based on the ABCDE scheme, as confirmed by Dr. Adams.

✅ **Purpose:** formative feedback for students; grading is secondary. Confirmed by Adams on 28 Sep. A weighted per-session overview came up as a future idea but is not a requirement.

✅ **Target environment (Henning, 24 Sep):** the tool runs **on the UKK computers**. It must be as simple as possible for UKK staff: load the log file, get the evaluation. ❓ Technical details still open (Q-N16).

✅ **Score (team, 24 Sep):** no points or percentage for now. First we have to settle *how* to evaluate (verdicts, rules). A score can be added at the end.

✅ **Score (Henning, 9 Nov):** superseded. On 9 Nov Dr. Adams said a score is "not necessary", but "Robi" (🔎 probably Rabi Datta; the transcript is garbled) is in favour, and Dr. Adams will discuss it with him. To have something concrete to show them, the score is now always shown: 100 minus points per finding, grouped by ABCDE step, so every lost point is a point to review the student can read (`app/models/scoring.py`). The points per finding code are a team proposal; on 7 Dec Dr. Adams decided to keep the score without commenting on them (Q-N22). ❓ Whether a step that was never examined should cost points (Q-N23): R2 says no step may be skipped, but in his annotations Dr. Adams flagged a missing temperature check in one log and not in two others, so it is shown without a deduction for now. Since 29 Nov a "Punkte" switch on the page hides the score and the points lost (page, print and Word report); the feedback stays.

**Timeline:** at the start we assumed "something finished in October". This is **not a fixed deadline**.

**Out of scope for now:**
- The past camera/video recording (one 1.9 GB UKK file, out of the repo). It shows people in the room, not what happens in the game — the log already records that.
- An ML layer. Only makes sense once there are dozens of annotated sessions.

✅ **Goal 2 (audio) deferred (Adams, 28 Sep):** current recordings are unusable quality and solo sessions add little value (NPC commands are already logged). Revisit if multiplayer sessions become the norm — the wall-clock timestamps are already in the log, so audio can be aligned later.

Whether Prof. Algorri expects LLMs to be used (her slide title says so, the content is rule-based) is still open — the only LLM use ever discussed is the transcription idea above.

---

## 4. Language policy

✅ (tentative, Henning 24 Sep — "not finally settled yet"):
- **English:** code, identifiers, commit messages, internal documentation (like this file).
- **German:** everything the game or students see, i.e. the feedback texts in the evaluation output. The game and its patients are German.
- **English mode of the game:** the game can be played in German or English. Supporting English logs and feedback is possible later, only if UKK asks for it.

⚠ The current tool mixes the two: it outputs "korrekt" (German) and English finding notes such as `'neuro_exam' (D) should follow…`. See C17.

🔎 The game language probably also affects the log itself. The status field appears as both `Abbrechen` and `Cancel` in different logs. If the English mode changes action names, the parser needs one alias table per language, or better: stable IDs from the vendor (Q-V1).

---

## 5. The VR game and its logs (facts from the data)

### 5.1 Modules and scenarios seen so far

| Module | Scenario (header text) | Level ("Stufe") | Seen in |
|---|---|---|---|
| Station (ward) | Gesund (healthy) | 1 | 31-08 15-22 |
| Station | Hypoglykämie (hypoglycemia) | 1 | Alaa_3; 🔎 17-08 duo session |
| Station | Lungenarterienembolie (pulmonary embolism) | 2 | 31-08 16-04, Alaa_2 |
| Station | Blutung (post-op hemorrhage) | 3 | 31-08 15-57, Alaa (1) |
| 🔎 Schockraum / trauma (shock room) | unknown — no header | ? | 17-08 Elena, 17-08 Dirk (inferred from actions such as HWS-Stabilisieren, CT, Thoraxdrainage, Transfusion) |

❓ Which modules, scenarios and levels exist in total, and which are in scope? Q-N10.

### 5.2 Session inventory (all real logs)

**The log files themselves are in Sciebo**, in the folders named below; the repo
only holds the six annotated ones in stripped form under `data/clean_logs/` (§8).

| # | File(s) | Date | Scenario | Player avatar(s) | Wall clock | Header | Vitals | Talk | Annotated by NBA | Duration | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| S1 | `raw_2026-08-17_visit/…10-20-33.txt` | 17 Aug | 🔎 shock room / trauma | Elena | ✗ | ✗ | ✗ | ✗ | ✗ | ~40 min | UTF-8 with BOM |
| S2 | `…10-32-3.txt` | 17 Aug | 🔎 shock room / trauma | Dirk | ✗ | ✗ | ✗ | ✗ | ✗ | ~25 min | UTF-16 LE |
| S3 | `…11-56-39.txt` | 17 Aug | 🔎 hypoglycemia (BZ 18 mg/dL) | Alaa + hennio (**2 players**) | ✗ | ✗ | ✗ | ✗ | ✗ | ~16 min | UTF-16 LE. UKK sent this session twice under two names (`…11-56-39.txt` and `…11-57-57.txt`); **the two files are byte-identical**, so this is one session, not two (C14) |
| S4 | `annotated_2026-08-31_with_vitals/…15-22-25_NBA.docx` | 31 Aug | Gesund L1 | Siegrid | ✓ | ✓ | ✓ | ✗ | ✓ | 9:15 | |
| S5 | `…15-57-0_NBA.docx` | 31 Aug | Blutung L3 | Siegrid | ✓ | ✓ | ✓ | ✓ | ✓ | 6:56 | |
| S6 | `…16-4-32_NBA.docx` | 31 Aug | LAE L2 | Siegrid | ✓ | ✓ | ✓ | ✓ | ✓ | 5:58 | |
| S7 | `annotated_undated_without_vitals/Logs_NST_Alaa_NBA.docx` | ? | Blutung L3 | Diane | ✓ | partial | ✗ | ✗ | ✓ | 8:14 | Header without Datum/Start/Ende |
| S8 | `…/Log_NST_Alaa_NBA_2.docx` | ? | LAE L2 | Diane | ✓ | partial | ✗ | ✗ | ✓ | 9:02 | |
| S9 | `…/Los_NST_Alaa_NBA_3.docx` | ? | Hypoglykämie L1 | Diane | ✓ | partial | ✗ | ✗ | ✓ | 9:06 | The "BZ 18 / juice / G20" case discussed on 21 Sep |
| — | `Log_1.txt`, `Log_1_with_time_stamp.txt` (not in this repo) | ≤ Jul | unknown | Jens (NPCs Kim, Alex) | only the 2nd | ✗ | ✗ | ✗ | ✗ | ~2 min | **Illustrative sample** from the concept documents. Not a UKK session. Do not derive rules from it |

**This gives 9 unique real sessions**: 3 from 17 Aug (not annotated, old format) and 6 annotated. Two scenarios were played twice (Blutung L3 and LAE L2, once each by Siegrid and by Diane).

The Alaa logs have the older, header-lite format but their session date is unknown — could be older exports that were annotated later. The repo keeps stripped clean versions of S4–S9 in `data/clean_logs/`, plus eight newer annotated sessions (Stufe 1–3: healthy, hypoglycaemia ×2, PE ×2, stroke, myocardial infarction, hemorrhage) added with PR #6 on 23 Oct. `annotations.csv` now holds his **142 comments on those eight sessions** — the ground truth for the validation harness and the report. The 144 comments on S4–S9 are in the git history (the CSV before PR #6). Since 14 Dec, five more sessions (`Station_*`, played 9/10 Nov, new log format with "Entscheidung" in the header) with **Amelie Becker's 94 comments** in a separate `annotations_becker.csv`, so each annotator can be evaluated on their own. See `data/clean_logs/README.md`.

### 5.3 Log format versions

| Version | Line format | Header | Sections | Seen in |
|---|---|---|---|---|
| F0 | `m:ss \| actor \| action \| status \| detail` | – | Action lines only | 17-08 logs; also the invented `Log_1.txt` |
| F1 | `hh:mm:ss \| m:ss \| actor \| action \| status \| detail` | – | Action lines only | Only the invented `Log_1_with_time_stamp.txt`. Real exports use this *line* format too, but always with a header — see F2 |
| F2 | like F1 | `Modul`, `Patient: <Szenario> (Stufe N)`, `Datum`, `Start`, `Ende`, `Dauer`, `Entscheidung`, `NPC Team` | `Aktion Log:` · `Vital Log:` (a row every 30 s: `Uhrzeit \| Zeit \| GCS \| HR \| RR \| OXY \| MEAN \| SYS \| DIA`) · `Patient Talk Log:` (`hh:mm:ss \| m:ss \| text`) | 31-08 logs |
| F2-reduced | like F1 | Only `Modul`, `Patient`, `Dauer`, `Entscheidung` | `Log:` only | Alaa logs |

✅ **Native export format is `.txt`** (Dr. Adams, 28 Sep — that is what the game writes and what he downloads from Sciebo without any conversion). The annotated logs are `.docx` because Adams (or someone before him) saves them to Word to add red comments. Section labels, encoding and English-mode behaviour are still unconfirmed — Q-V1.

### 5.4 Details of the log content that matter for parsing

- **Status values seen:** `Start`, `Stop`, `Abbrechen`, `Cancel`, `Warning`, `Info`.
- **Delegation:** `Siegrid | NPC beauftragen | Start | Charlie -> ReCap |` followed by `Charlie | ReCap | Start | …`. The player's command and the NPC's execution are two separate lines.
- **The detail field can contain `|`** (`Kim -> PVK | Anlage rechts`, `Wells 1 | Genfer 2`) and **line breaks** (neuro exam results).
- **Results appear in the detail field:** `GCS 12` (Stop), `Puls schwach`, ReCap `Langsam`, `18 mg/dL` (on the *Start* of Blutzucker messen), `37,2°C`, Palpation `weich`/`stabil`, Auskultation `Info | Thorax okay`.
- **Game warnings:** `PVK | Warning | Nicht auf Desinfektion gewartet`, `Invasive Blutdruckmessung | Warning | Nicht auf Anästhesie gewartet`. No rule uses these; shown as information.
- **Multiplayer:** S3 has two human players (Alaa, hennio) plus NPCs. Team-vs-per-player scoring is Q-N12.
- **Generic actions:** `Palpation` and `Medikament` name the body site or drug only in the detail field.
- **Quantities are missing or incomplete:** juice/dextrose without an amount, perfusor doses without a rate or duration, PVK without a gauge. Dr. Adams agreed on 21 Sep that these should be added (vendor side). Q-V3.
- **Start/Stop semantics are unclear:** an infusion stopped after 6 s (S9) was probably a misclick. The game seems to treat a started action as fully completed. Q-V2.
- **Orphan Stop lines without a Start** appear in some logs (e.g. S7 medication actions). Not a game bug: Dr. Adams confirmed on 28 Sep that in one or two of the earlier logs he manually removed medication Start lines because the player (a study nurse) had used clinically absurd drugs that would have been distracting. Do not treat orphan Stops as a parser or vendor issue.
- **Annotations in the .docx files are red text (colour `EE0000`).** The comments can therefore be separated cleanly from the raw log by font colour. This has been done in `data/clean_logs/`. Only one comment was typed in black, and it was fixed by hand. The current tool ignores the colour: if you upload an annotated .docx, the comments become part of the detail text. Use the `data/clean_logs/` files as input instead.
- **Free text inside the Vital Log section,** e.g. "Patient allzeit stabil" (patient stable throughout). According to the transcript this is Dr. Adams' own note.

### 5.5 Vital Log columns

`GCS`, `HR` (heart rate), `RR` (🔎 almost certainly **respiratory rate**, see C10), `OXY` (SpO₂ %), `MEAN` (mean arterial pressure), `SYS`/`DIA` (systolic/diastolic blood pressure). One row every 30 s.

### 5.6 Hardware at UKK

Alienware Aurora Ryzen Edition: AMD Ryzen 9 5900X (12 cores), 32 GB RAM, NVIDIA RTX 3080 with 12 GB VRAM (e-mail from Dr. Adams, 15 Jul 2026). ✅ The evaluation tool is meant to run on these UKK computers (§3). The specs are more than enough for the rule-based tool. They only become relevant for local models (e.g. Whisper for Goal 2). Operating system and installation are still open (Q-N16).

---

## 6. Clinical rules — current state of knowledge

### 6.1 The core principle (confirmed)

Everything is judged against the **ABCDE scheme** (Airway, Breathing, Circulation, Disability, Exposure), following the ERC guidelines. Dr. Adams, 21 Sep: *"everything we do in this context is about this scheme"*, *"the order never changes"*. Scenario differences belong in **configuration**, not in code.

### 6.2 Rules from the 21 Sep meeting

Verbatim quotes in [`docs/clinical_sources.md`](docs/clinical_sources.md); read Adams' hedging there before encoding a rule too rigidly.

| Rule | Notes |
|---|---|
| R1 First action = address patient / check breathing, in every scenario including Healthy | ✔ |
| R1a Exception if the patient speaks first | Hedged, and contradicted by his S5/S6 annotations that still demand *"besser vorher Ansprache und Atemkontrolle"*. Not encoded as an exemption: since 7 Dec it only softens R1 (missing check → note if the patient spoke; late check → note). See `docs/clinical_sources.md` |
| R2 ABCDE order is invariant | ✔ |
| R3 Re-enter at A after every intervention | ✔ clinically; pass detection in the log is an engineering inference |
| R4 Starting at D or E is always wrong | ✔ |
| R5 No fixed time window per ABCDE letter | ✔ |
| R6 Oxygen: decision within 20–30 s | Hedged ("let's say") |
| R7 Vasopressor: thought in ~5 s, given within 20–30 s after that | Hedged |
| R8 React to a pathological vital sign within 30–60 s | Direct only for SpO₂; for BP he said *"one or two minutes"* |
| R9 SpO₂ < 90–93 requires a reaction | ✔ |
| R10 ReCap > 2 s → severely ill, full-flow O₂ justified | ✔ |
| R11 New chest pain → 12-lead ECG within 10 min | ✔ |
| R12 BZ normal 80–120 mg/dL; juice/dextrose at BZ 18 is insufficient = wrong; 8–16 g initially | ✔ |
| R13 Keep measuring BZ after glucose was given | Student proposal, Adams agreed |
| R14 Insufficient = incorrect (binary verdict), nuance in the feedback text | ✔ |
| R15 Healthy scenario uses the same rubric | ✔ |
| R16 After a ROSC: ERC 2025 immediate treatment (12-lead ECG, IV access, SpO₂ 94–98 %, systolic > 100 mmHg) | ✔ from the ERC flowchart he sent on 7 Dec; ROSC detection, the 3-minute wait, the airway only at GCS ≤ 8 and the temperature check are team hypotheses. No log has a ROSC yet. See `docs/clinical_sources.md` |

**From Amelie Becker's annotations (14 Dec)** — quotes and confidence in `docs/clinical_sources.md`:

| Rule | Notes |
|---|---|
| B1 ABCDE order by phase: no C/D/E exam before the B assessment (thorax palpation, auscultation, SpO₂) is finished; no C exam after D has begun; heart and abdominal auscultation are C | Direct; same as Dr. Adams' comments. Pulse and ReCap at the start "vertretbar" (her) / "korrekt" (him) → note without points |
| B2 A cancelled action ("Abbrechen") did not happen | Direct |
| B3 Oral glucose wrong only while the patient is not awake (GCS < 15); an infusion without glucose first is wrong; recheck BZ after glucose (R13) | Direct; Dr. Adams: "bei GCS 15 kann auch die orale Gabe verwendet werden" |
| B4 The decision: bleeding → OP, PE → CT angiography, hypoglycaemia → ward only at GCS 15 | Direct; Dr. Adams marked CT angiography "korrekt" twice |
| B5 Blood draw / BGA before the infusion | Hypothesis: Dr. Adams marked both late BGAs "korrekt", so only a note without points |

**Additional rules visible in the annotations:** SpO₂ before BP cuff (B before C). Thorax palpation, abdomen palpation and ReCap belong in the **first** ABCDE pass. Ultrasound only after the physical exam. Ketamine, sufentanil and an adrenaline perfusor are wrong in the hemorrhage scenario. Wells/Genfer score is not needed in the hemorrhage scenario. In an unstable PE patient, O₂ flow should be > 12 L/min via mask. Shock positioning should come much earlier when circulation is weak and consciousness preserved.

### 6.3 Verdicts and reason codes

Every action gets a **verdict** (`korrekt` / `falsch`) and, when flagged, a **reason code** so the feedback text is a consistent template rather than free prose. After the 28 Sep demo the split is: `MISORDERED`, `DELAYED`, `UNNECESSARY` are `korrekt` with a note (Adams welcomed the tool's DELAYED finding as-is); `INSUFFICIENT`, `CONTRAINDICATED`, `OMITTED` are `falsch`.

| Code | Meaning | Typical wording by Dr. Adams | Verdict |
|---|---|---|---|
| — | No remarks | "korrekt", "richtig", "gut" | korrekt |
| `MISORDERED` | Right action, wrong place in the ABCDE sequence | "besser vorher …", "sollte erst nach … erfolgen" | korrekt (mit Hinweis) |
| `DELAYED` | Right action, too late after the trigger | "hätte früher erfolgen müssen" | korrekt (mit Hinweis) |
| `UNNECESSARY` | Not needed here or low priority | "hier nicht notwendig", "nachrangig" | korrekt (mit Hinweis) |
| `INSUFFICIENT` | Right idea, not enough | "korrekt, aber nicht ausreichend bei BZ 18" | falsch (R14) |
| `CONTRAINDICATED` | Clinically wrong | "falsch, keine Narkoseinduktion notwendig" | falsch |
| `OMITTED` | Expected action never happened | "vorherige Kontrolle der Atmung eigentlich notwendig" | falsch |

### 6.4 The NBA target flow

Adams' 26-step gold-standard flow for post-operative hemorrhage on the ward, in [`docs/nba_target_flow.md`](docs/nba_target_flow.md). The absolute time targets (35-min scenario) do not match the real 6–9-min sessions and Adams himself said "no times in the guideline" — so the flow is best read for its **Fehlerkriterien** (F1–F3) and its negative list (catecholamines on the ward without emergency team, 12-lead ECG before shock diagnostics, oxygen without indication above 96 %). Whether the flow is the game's spec, a didactic ideal or aspirational is still open (Q-N7).

### 6.5 Vital signs

**What Adams said (21 Sep):** vitals are central; players see them on the wall and must react. SpO₂ below **90–93 %** requires a reaction (example 85 %, no reaction within 30–60 s → wrong). Falling BP → PVK, fluids or vasopressor within "one or two minutes"; no numeric BP threshold given. Vasopressor: thought in ~5 s, given within 20–30 s (hedged). Oxygen: idea within 20–30 s, applied within 1–2 min. ReCap ≤ 2 s normal, longer = severely ill → full-flow O₂ via mask always right. Guiding principle: "as fast as possible, treat first what kills first" — judged per session, no fixed times in the guideline.

**What the annotations add:** unstable patient → O₂ from the start, > 12 L/min via mask (nasal cannula not enough). Weak pulse with preserved consciousness → shock positioning much earlier. GCS 12 = potenzieller Notfall.

**What the Vital Logs look like** (only S4–S6 have one; 30-s sampling):

| Scenario | First reading | Course |
|---|---|---|
| Gesund L1 (S4) | SpO₂ 97, HR 72, RR 12, BP 114/74, GCS 13–14 | constant |
| Blutung L3 (S5) | SpO₂ 93, HR 87, RR 26, SYS 94, GCS 13 | HR rises to 108; after O₂ + infusion SYS falls to 78, GCS to 10 |
| LAE L2 (S6) | SpO₂ 82, HR 152, RR 29, SYS 86 | SpO₂ 98–100 right after O₂ (3:40) |

`RR` is the respiratory rate (data show 12 vs. 25–29 across scenarios; BP is in SYS/DIA/MEAN). In the LAE the values are pathological from t=0, so "time since abnormal" = time since session start. The code's thresholds (SpO₂ < 94, response windows 60/90/120 s by severity) are textbook, not Adams' numbers (G8).

---

## 7. The existing code: `Medical-Tool-Evaluation-Software/`

**Origin:** written by a fellow student in our group. Remote: `https://github.com/Slakshmi-m/Medical-Tool-Evaluation-Software.git` (branch `main`, cloned 24 Sep 2026).

### 7.1 What it is

- **Stack:** Python / Flask. Dependencies: `flask`, `pypdf`, `python-docx`. Start with `python run.py`, then open http://127.0.0.1:5050. Environment variable `EVAL_TOOL_PORT` overrides the port.
- **Layers:** `controllers/` (HTTP) → `models/` (scenario configs, rules, annotation, scoring) → `services/` (parser, PDF/DOCX ingest). Single-page frontend in `templates/index.html`.
- **Endpoints:** `GET /`, `/health`, `/scenarios`, `/scenarios/<id>` · `POST /parse`, `/evaluate/raw` (JSON with raw text), `/evaluate/pdf`, `/evaluate/docx` (multipart upload).
- **Main output:** an **annotated log**. Every action gets a feedback text: "korrekt" or the reason it was flagged, in the same inline style as Dr. Adams' annotations. Patient-Talk-Log entries are interleaved into the same table (Actor "Patient", Action "Talking", dialogue in the detail column, no feedback) so the reviewer sees what the patient said next to each action. A score (0–100, broken down by ABCDE step) comes with every evaluation.
- **Scenario configs** (Python dicts in `scenario_config.py`): `hemorrhage_l3`, `pe_l2`, `hypoglycemia_l1`, `healthy_l1`, `myocardial_infarction_l2`, `stroke_l2`. Cardiac arrest, resuscitation and the steps after a ROSC (R16) are handled for every scenario in `resuscitation.py`. Each config has an ABCDE map, a vital→action map, contraindicated and low-value actions, and special rules.
- **Rules** (`rules.py`):
  - `rule1` breathing check before any B–E assessment (logistics ignored); late → note; missing → OMISSION, or only a note if the patient spoke within 30 s of the first action (R1a, window = team assumption)
  - `rule2` ABCDE order **by phase** (since 14 Dec, B1): a C/D/E action before the B assessment is finished, a B item only after it, a C exam only after D/E. Pulse and ReCap at the start are a note without points; each action costs points for its order once, and the order costs at most 15 points per session (`ORDER_DEDUCTION_CAP`, hypothesis)
  - `rule3` contraindicated / low-value actions
  - `rule4` vital-sign response (threshold crossing → expected action within a severity-dependent window); one finding per expected treatment, listing every vital that called for it (since 14 Dec: before, SpO₂ and RR both → oxygen cost two deductions for one mistake)
  - `special_rules` (`must_follow_any`)
  - `rule_low_bg_route` (critically low BZ → oral glucose wrong only below GCS 15, once; glucose as a drug or a glucose infusion is right), `rule_infusion_before_glucose`, `rule_bz_recheck` (R13) — since 14 Dec, B3
  - `rule_decision` (since 14 Dec, B4): the header's "Entscheidung" becomes the last log line and is judged where the scenario's `decision_check` says which decision is right
  - `rule_cancelled_not_repeated` (B2): a cancelled action never done afterwards is shown without points; cancelled starts never count as treatment and are not "korrekt"
  - `BLOOD_DRAW_BEFORE_INFUSION` (special rule `must_precede_given`, B5): a note without points
  - `rule_oxygen_flow_adequacy` (**new, 25 Sep**): when the Vital Log has crossed into *critical* territory at or before an oxygen action, the parsed flow rate must exceed `OXYGEN_FLOW_THRESHOLD_LMIN = 12 L/min` — matches Dr. Adams' S6 annotation *"O₂ von Anfang an, > 12 L/min via Maske"*. Emits `INSUFFICIENT`. 📌 The 12 L/min threshold is a team assumption pulled from that single annotation.
  - From Dr. Adams' written comments (**29 Nov**, each quoted in `scenario_config.py`): myocardial infarction — no oxygen above SpO₂ 90 % (`rule_oxygen_indication`), aspirin at most 250 mg (`rule_max_dose`), 12-lead ECG after the basic monitoring and the neurological exam before aspirin (special rules); hypoglycaemia — a glucose solution below 10 % is too weak (`rule_glucose_infusion`). Left out because his own comments contradict each other: Q-N24.
- **Orders to NPCs** (**29 Nov**): `NPC beauftragen | Kim -> PVK` is parsed as the ordered action (`delegated_to`, `delegated_detail`), so every rule judges it on the order line, where Dr. Adams writes his comment. The NPC's own line that follows it (`executes_order_at`) is left out of the rules and gets no verdict. Calling an NPC and "Antwort: Ja" stay `call_staff`.
- **Reason codes:** `CORRECT_NO_ISSUE`, `CORRECT_BUT_MISORDERED`, `CORRECT_BUT_DELAYED`, `UNNECESSARY_OR_LOW_PRIORITY`, `INCORRECT`, `OMISSION`, `INSUFFICIENT` (re-introduced by the oxygen-flow rule).
- **Frontend (`app/templates/index.html`):** single-page. New since 25 Sep: a **"Download PDF Report"** button that triggers `window.print()` with a print-only stylesheet (upload panel hidden, colored row backgrounds preserved, timestamp added). The summary stat grid now excludes patient-talk rows from action counts and has a separate **"not evaluated"** stat for stop/warning/cancel/unmapped rows.
- **Tests:** 469 tests (14 Dec), all passing. CI runs them and `ruff check` on every PR; `ruff format --check` is report-only.

### 7.2 Behaviour on the real data (Claude's test run, 24 Sep)

The six annotated .docx logs were fed in directly (red comments included, since the tool cannot strip them), plus the 17-08 .txt logs through the parser. **These results are indicative only.**

| Session | Scenario detected | Events | Findings | Unmapped action types |
|---|---|---|---|---|
| S4 Healthy | healthy_l1 | 34 | 4× misordered, 1× OMISSION address_patient | 0 |
| S5 Blutung (Siegrid) | hemorrhage_l3 | 55 | 5× misordered, 1× low-value (Wells), 4× delayed (vitals) | 0 |
| S6 LAE (Siegrid) | pe_l2 | 39 | 4× misordered, 4× delayed (vitals) | 0 |
| S7 Blutung (Diane) | hemorrhage_l3 | 73 | 5× misordered, 2× INCORRECT (ketamine, sufentanil), 1× OMISSION | 3 (Pflaster, Medikament=Adrenalin, Intubation) |
| S8 LAE (Diane) | pe_l2 | 64 | 4× misordered, 1× OMISSION | 6 |
| S9 Hypo (Diane) | hypoglycemia_l1 | 67 | 2× misordered, 1× low-value | **13** (incl. `Gabe Traubenzucker/Saft`, Puls, Palpation, PVK, monitoring…) |
| S1–S3 (17-08, .txt) | – | **0** | – | Parser rejects every line: no wall-clock timestamp |

Several findings match Dr. Adams' comments well (e.g. "SpO₂ before BP cuff", "abdomen before thorax", ketamine/sufentanil wrong, Wells not needed, oxygen too late).

### 7.3 Gaps and problems found

**Status 29 Nov:** resolved since this list was written — G1 (`.txt` upload), G3 (no unmapped actions left on the hypoglycaemia logs; the low-BG check needs a glucose infusion), G4 (aliases for adrenaline, intubation, patch), G10 (German/English toggle), G18 (orders to NPCs, §7.1). The others are still open.

| # | Problem | Impact |
|---|---|---|
| G1 | The parser requires the `hh:mm:ss \| m:ss` prefix, so F0 logs parse to **0 events**. UTF-16 files are not handled. The upload form accepts only `.pdf`/`.docx`, not the `.txt` the game exports | Important: `.txt` is the native export format, so UKK staff cannot upload the exported file directly today |
| G2 | DOCX ingest ignores the red annotation colour, so comments end up in the detail field (e.g. `Radialiskorrekt`) | Solved for testing: use `data/clean_logs/`. On the clean logs the tool produces the same number of events and findings as before |
| G3 | **Hypoglycemia config incomplete** (13 unmapped action types). `Gabe Traubenzucker/Saft` has no alias. On top of that, `rule_low_bg_route` suppresses the "oral glucose" finding as soon as *any* `infusion` follows (electrolyte solutions included) | The case Dr. Adams discussed at length (R12) is **not** reproduced |
| G4 | No alias for `Adrenalin`: `Medikament` becomes `medication_unspecified`, or is misread as ketamine (G17). `Intubation` and `Pflaster` are also unmapped | The three "Adrenalin falsch" comments in S7 are not reproduced |
| G5 | Scenario detection ignores the level: every "Blutung" becomes `hemorrhage_l3` | Breaks as soon as other levels arrive (Dr. Adams promised all levels) |
| G6 | Rule 1 expects `address_patient`, but **"Ansprache" never appears as an action in any log**. Only `Atmung prüfen` does | Probably a systematic OMISSION false positive. Q-N1 |
| G7 | Rule 2 only looks at the first occurrence of each action. No pass segmentation, so later passes (re-entry at A) are not evaluated | R3 is not implemented |
| G8 | Rule 4: the thresholds are textbook guesses (SpO₂ < 94, response windows 60/90/120 s by severity), which differ from Dr. Adams (< 90–93, 30–60 s). ~~One late action is reported twice (e.g. OXY and RR both → oxygen)~~ fixed 14 Dec: one finding per treatment. The vital→action maps for Healthy and Hypo are guesses | Timing verdicts are unreliable |
| G9 | Game warnings, player vs. NPC actions and multiplayer are not handled | See Q-N11, Q-N12 |
| G10 | Output mixes German ("korrekt") and English notes | Conflicts with the language policy (§4) |
| G11 | Configs are Python dicts. The roadmap recommended YAML/JSON so a clinician can review them | Dr. Adams cannot review them himself |
| G12 | No validation harness (tool verdict vs. Dr. Adams' comment, per action) | **Resolved 7 Dec:** `tools/validation/compare_annotations.py` reproduces the figures of report §6 |
| G15 | Deployment: the tool is a Flask dev server (Python install, `python run.py`, browser on port 5050) | Too complicated for UKK staff (§3). A double-click launcher and a PyInstaller build recipe now live in `tools/exe_build/` (single source of truth: `VR-Bewertung.spec`), addressing the installation half of this gap. Sharing the *result* is now easier too: the frontend has a "Download PDF Report" button (`window.print()`, print-only stylesheet). The remaining unknowns are UKK's install policy and where logs land — Q-N16 |
| G13 | README inconsistencies: "146" vs "151" tests. "Rules 1, 2, 4, 5" (the code has rule1–rule4). Claims validation against "clean production logs" that are not in the folder | Documentation only |
| G14 | The "Entscheidung" (decision) field is parsed but not evaluated | **Resolved 14 Dec**: judged per scenario (B4); shown without a verdict where no `decision_check` exists |
| G16 | "korrekt" means only "no rule fired". Rules check only the **first** occurrence of an action, so every later occurrence of a known action gets "korrekt" | S7: the actual administration of ketamine (6:49) and sufentanil (7:10) is annotated **"korrekt"**; only the preceding "prepare" lines are flagged. Dr. Adams marked the ketamine line "falsch, keine Narkoseinduktion notwendig" |
| G17 | Parser bug in `_carry_forward_disambiguation`: a `Medikament` line whose drug is unknown inherits the last recognised drug of the same actor | S7: "Adrenalin 2,5 mg (Perfusor)" prepared by Kim becomes `ketamine` and gets "korrekt" |
| G18 | Delegation `NPC beauftragen \| X -> <action>` is always mapped to `call_staff`; the ordered action itself is not judged | S7: ordering ketamine or an adrenaline perfusor through an NPC gets "korrekt". In solo sessions many actions go through NPCs |

### 7.4 First comparison with Dr. Adams' annotations (Claude, 24 Sep)

Method: the tool was run on the six `data/clean_logs/*_clean.txt` files. Each of Dr. Adams' comments in `annotations.csv` was matched to the tool's output on the same log line. A comment counts as "critical" if it contains words such as *falsch, besser, hätte, sollte, früher, nicht notwendig, nachrangig, später, erst nach*. **This keyword classification is rough; the numbers are indicative only.** The script is not in the folder yet (it would be the start of G12).

| Dr. Adams | Tool flags it | Tool says "korrekt" | Tool: not evaluated |
|---|---|---|---|
| critical (42 lines) | 15 | **24** | 3 |
| not critical (93 lines) | 11 | 64 | 18 |

The tool finds about a third of what Dr. Adams criticises and writes "korrekt" on more than half of it. The main causes are G3, G4, G16, G17 and G18.

**Current figures (7 Dec, commit `173b8c4`, the eight newer sessions, 142 comments):** specificity 0.93, precision 0.67 (8/12), recall 0.14 (0.26 with near misses ≤ 60 s), κ = 0.09. Not comparable with the table above (different sessions, different code). Regenerate with `python tools/validation/compare_annotations.py`; details in report §6.

**Figures after the Becker changes (14 Dec, branch `feat/becker-logs`).** The harness protocol changed on the same day (a Stop line is judged on its Start, an NPC line on its order, the "Entscheidung" comment on the decision row), so "before" is the old code under the new protocol:

| Annotator | | Recall | Precision | Specificity | κ |
|---|---|---|---|---|---|
| Dr. Adams (142 comments, 8 sessions) | before | 0.22 | 0.59 | 0.89 | 0.12 |
| | after | 0.41 | 0.44 | 0.62 | 0.04 |
| Amelie Becker (94 comments, 5 sessions) | before | 0.26 | 0.71 | 0.82 | 0.10 |
| | after | **0.79** | 0.74 | 0.54 | **0.38** |
| Dr. Adams | after, points only | 0.24 | 0.61 | 0.89 | 0.14 |
| Amelie Becker | after, points only | 0.38 | **0.85** | **0.89** | 0.24 |

"Points only" (`--points-only`): a line counts as flagged only if a finding on it costs points. The old code gives the same figures both ways (it had no notes without points), so on what the score punishes the new code is at least as good for Dr. Adams and better on every measure for Becker; the drop in specificity above comes entirely from notes without points.

⚠ Both are **in-sample**: the new rules were derived from these very comments, so the figures are optimistic; only new annotated logs give an unbiased number. For Dr. Adams, 14 of the 30 lines the tool now flags against his "korrekt" are pulse/ReCap at the start, which he calls "korrekt" and Becker "falsche Reihenfolge … vertretbar" in the same situation — a disagreement between the annotators, shown as a note without points. Run Becker's set with `--csv data/clean_logs/annotations_becker.csv`.

### 7.5 Plan for the code

✅ **Workflow (Henning, 24 Sep):** changes are first made **locally only**. A branch + pull request to the team repo follows once Henning is confident. Sreelakshmi should be involved early, because the changes touch most of her files.

**After the 28 Sep demo,** priorities shift toward getting more data and iterating on real feedback rather than pinning down clinical rules up front. Dr. Adams is comfortable with the current level of precision and does not have a fully worked-out spec himself (see §0, §6). Concretely:
- **Ship the `.exe` to UKK** so Adams and the study nurses can use it (§3, Q-N16).
- **Keep improving verdict accuracy on his logs** — the biggest false-verdict sources are still G3, G4, G16, G17, G18 (§7.3). Pick them off as new logs come in.
- **Rerun the validation harness (G12)** after every rule change and on every newly annotated log; only logs not used to derive rules give an unbiased figure.
- **Not now:** audio (deferred until multiplayer), dose rules, English logs, framework change, plugin system, database, big rules-as-YAML refactor (do that only once a second maintainer needs to edit rules).

---

## 8. Repo layout and what lives where

```
Medical-Tool-Evaluation-Software/        the repo = the project
├── PROJECT_OVERVIEW.md                  entry point (this file)
├── README.md, run.py, app/, tests/      Flask tool (§7)
├── docs/
│   ├── nba_target_flow.md               Adams' clinical target flow (§6.4)
│   └── clinical_sources.md              verbatim quotes backing R1–R15, the ERC source of R16, Becker's B1–B5 (§6.2)
├── data/clean_logs/                     19 stripped logs + annotations.csv (Dr. Adams, 142) + annotations_becker.csv (94)
├── report/                              LaTeX project report (sources only; logo + PDF stay out of git)
└── tools/
    ├── exe_build/                       PyInstaller build for the UKK .exe
    └── validation/                      compare_annotations.py: tool vs. an annotator's comments (--csv)
```

The repo is text-only. Source documents (annotated `.docx` logs, meeting transcripts, target-flow `.docx`, hardware e-mail, kick-off slides, 17 Aug `.txt` logs, audio/video recordings) live in Sciebo. `.gitignore` blocks `*.m4a`, `*.mp4`, `*.wav`, `*.exe`, `*.docx`, `*.pdf`, `*.pptx`, `*.xlsx` so a source document cannot be committed by accident.

To regenerate `data/clean_logs/`: point `strip_annotations.py` at the Sciebo folder that holds `annotated_2026-08-31_with_vitals/` and `annotated_undated_without_vitals/`.

⚠ **Player names** — the logs carry first names typed in by whoever played. The repo is private, so this is acceptable; pseudonymise via `strip_annotations.py` before making it public.


---

## 9. Open contradictions

Only points still affecting how the tool evaluates. Historical items resolved in earlier versions are omitted.

| # | Topic | Assessment |
|---|---|---|
| C4 | Patient-talk exemption vs. S5/S6 annotations still demanding address + breathing check | **Resolved 7 Dec** by his written comment on the healthy log ("Pat hat bereits am Anfang gesprochen, atmen ist daher möglich, der Vollständigkeit halber …"): R1a softens R1 but never skips it (§7.1) |
| C6 | Time windows: NBA flow's absolute minutes vs. Adams' reactive 30–60 s vs. code's 60/90/120 s by severity | Keep code's textbook windows for now, mark as assumption |
| C7 | SpO₂ threshold: NBA "no O₂ > 96 %" vs. Adams "react below 90–93" vs. code < 94/< 90 vs. Becker's S3 guideline target 92–96 % | Assumption, revisit with more logs |
| C8 | Catecholamines on the ward: NBA negative vs. annotations positive | Follow annotations |
| C16 | "Entscheidung" field | **Resolved 14 Dec** by Becker's comments on all five decisions and Dr. Adams' "korrekt" on CT angiography: judged per scenario (B4, G14) |
| C22 | Pulse/ReCap before B is finished: Becker "Falsche Reihenfolge … vertretbar", Dr. Adams "Korrekt" | Note without points (both accept it); ask which wording the feedback should use |
| C23 | Blood draw / BGA after the infusion: Becker "Falsche Reihenfolge", Dr. Adams "korrekt" | Note without points (MISORDERED, `no_deduction`) — B5 |
| C17 | Output language: policy German, tool mixed DE/EN | Fix opportunistically |

---

## 10. Open questions

Kept short on purpose: only what still influences a decision. Everything else is either resolved (see the changelog) or on hold until more logs arrive.

**Team / process:**
- Q-T1 — what the other group works on, and whether there's overlap or a shared interface. Not yet defined.
- Q-T18 — align the code plan (§7.5) with Sreelakshmi and Kareem before building. Workflow decided: local first, then branch + PR.
- Q-T15 — reason-code taxonomy (§6.3) needs a team ✅ so the code sticks to one list.

**Clinical / for Adams as more logs come in** (do not ask up front — resolve by looking at his corrections on tool output):
- Q-N1 / Q-N2 — is "Ansprache" a loggable action, or only "Atmung prüfen"? His S5/S6 annotations still demand both even when the patient spoke first (C4). Rule 1 accepts either; the R1a part is settled (C4).
- Q-N4 / Q-N5 / Q-N20 — vital-sign thresholds and response windows per vital, and what counts as a "reaction" (e.g. for falling BP: is *one* of PVK / fluids / vasopressor enough?). Currently textbook numbers (G8).
- Q-N7 — is the NBA target flow the game's spec, a didactic ideal, or aspirational? Decides whether its 26 steps become rules.
- Q-N10 — which modules, scenarios and levels exist (shock room? Stufe 2 vs. 3 hemorrhage?).
- Q-N12 — multiplayer scoring (per player vs. per team) and NPC delegation (order timestamp vs. execution timestamp). Central for G18.
- Q-N16 — UKK computer specifics: OS, install rights, where logs land after a session. Practical, not clinical.
- Q-N21 — hypoglycemia: BZ threshold for "oral glucose alone insufficient", and which i.v. therapy counts as correct.
- Q-N22 — score: answered in part on 7 Dec — Dr. Adams: "We would like to keep the scoring." The point values (wrong action 15, missing or insufficient 10, late, out of order or wrong adrenaline dose 5, unnecessary 3) were not commented on, so they count as accepted but not validated against rated sessions.
- Q-N24 — his comments contradict each other on: blood draw in the healthy scenario (31 Aug "korrekt", 22 Sep "nicht notwendig"); monitoring before the IV line ("immer", but an early PVK praised in the PE and "korrekt" in the healthy log); 100 ml of G40 ("viel" in one log, "korrekt" in another, 500 ml G20 "korrekt"); a noradrenaline perfusor after a bolus (asked for once, a bolus alone "korrekt" once). No rule until he decides. Asked on 29 Nov.
- ~~Q-N25 — the steps after a successful resuscitation.~~ Answered 7 Dec: Dr. Adams sent the ERC Guidelines 2025 post-resuscitation care algorithm. Encoded as R16 as far as the log shows it (branch `feat/post-rosc`).
- Q-N23 — score: should a step that was never examined (most often E, the temperature check) cost points? R2 says yes, his annotations are mixed. Becker writes "Fehlend: D-Assessment (mindestens GCS-Bestimmung)" (LAE 2) but also "Verzicht … vertretbar, da zeitkritische Patientin" (Blutung): still shown without a deduction.
- Q-N26 — from Becker's comments, not encoded yet: expected actions per scenario (troponin/D-dimers and point-of-care echo in the PE, transfusion after a bedside test in the bleeding), ultrasound without indication outside the bleeding, and the SpO₂ target 92–96 % from the S3 oxygen guideline (C7). See `docs/clinical_sources.md`.

**For the VR vendor (through UKK):**
- Q-V1 — export spec: file type, encoding, sections, header, status values, English-mode differences. Stable action IDs instead of localised text?
- Q-V2 — Start/Stop/Abbrechen semantics: is an action complete at Start?
- Q-V3 — add amounts (juice/dextrose), perfusor rate/duration, PVK gauge to the log.

---

## 11. Glossary

| Term | Meaning |
|---|---|
| ABCDE | Airway, Breathing, Circulation, Disability (neurology), Exposure. Structured emergency assessment |
| Ansprache / Atemkontrolle | Addressing the patient / checking breathing. The expected first actions |
| BGA | Blutgasanalyse (blood gas analysis) |
| BZ | Blutzucker (blood glucose), in mg/dL. Normal range 80–120 per Dr. Adams |
| ERC | European Resuscitation Council (guidelines) |
| FAST | Focused Assessment with Sonography for Trauma (ultrasound) |
| G5/G10/G20/G40 | Glucose solution at 5/10/20/40 % |
| GCS | Glasgow Coma Scale (3–15) |
| ISBAR | Structured handover scheme (Identification, Situation, Background, Assessment, Recommendation) |
| LAE | Lungenarterienembolie (pulmonary embolism) |
| NBA | 🔎 Niels B. Adams (file suffix of his documents) |
| NPC | Non-player character (virtual nurse or physician the player can instruct) |
| Perfusor | Syringe pump for continuous drug delivery |
| PVK | Peripherer Venenkatheter (peripheral IV cannula) |
| ReCap | Capillary refill time. Over 2 s = sign of severe illness |
| Stufe | Scenario difficulty level (1–3) |
| Vollelektrolytlösung | Balanced electrolyte infusion |

---

## 12. Changelog

| Date | Version | Change |
|---|---|---|
| 24 Sep 2026 | 1.0 | Initial version after full review of documents, data and code. **Repo scope settled: sources in Sciebo, extracts in the repo** — `docs/nba_target_flow.md` and `docs/clinical_sources.md` are the two extracts; `data/clean_logs/` are the test inputs plus `annotations.csv` (144 comments). Code run against all real logs; contradictions (§9) and open questions (§10) collected. |
| 27 Sep 2026 | 1.1 | Merged three team changes from `main` into §7: (a) `merge_patient_talk_log` interleaves Patient Talk Log entries into the annotated output; (b) `rule_oxygen_flow_adequacy` flags oxygen delivered at ≤12 L/min while the Vital Log shows a critical reading (INSUFFICIENT); (c) a "Download PDF Report" button on the frontend uses `window.print()` with a dedicated print stylesheet, and the summary now separates "not evaluated" from flagged actions. Test count 151 → 157. G15 status updated (installation via `.exe` + PDF share addressed; UKK install policy still open). |
| 28 Sep 2026 | 1.2 | Prototype demo with Dr. Adams; §2 timeline updated; §5.3 confirms `.txt` as native format; §5.4 explains orphan Stop lines. Resolved: C21, Q-N3, Q-N15, Q-N17, Q-T8, Q-T11. **Trimmed:** §0 (source-of-truth ranking, marker legend and meta-rules removed — treat Adams' statements as directional, not authoritative), §6.2 (R1–R15 table lost the "Status document says" column), §6.3 (dropped the code-list contradiction meta-discussion; MISORDERED/DELAYED/UNNECESSARY now firmly "korrekt mit Hinweis"), §6.4 (target-flow section reduced to a pointer), §6.5 (level-tagged evidence structure replaced by one factual block), §8 (long inventory tables → one folder tree), §9 (only truly open contradictions), §10 (Q-T/Q-N triage system dropped in favour of a short prose list). |
| 29 Nov 2026 | 1.3 | §2 timeline brought up to date (PRs #5–#9, score branch, 29 Nov changes); §3 points switch; §7.1 new scenarios, rules from Dr. Adams' comments, orders to NPCs, test count; §7.3 status of resolved gaps; §10 Q-N24 (contradictions in his comments) and Q-N25 (post-resuscitation steps). |
| 7 Dec 2026 | 1.4 | Rule 1 refined for a talking patient (§6.2 R1a, §7.1, C4 resolved); validation harness (G12 resolved, current figures in §7.4); §5.2 and §8 describe the eight newer annotated sessions and the 142-comment ground truth; test count 377; `report/` and `tools/validation/` in §8. |
| 7 Dec 2026 | 1.5 | Dr. Adams' reply: score kept (Q-N22), ERC post-resuscitation algorithm (Q-N25 answered) → R16 in §6.2, ROSC in §7.1; test count 424; report updated. |
| 14 Dec 2026 | 1.6 | Second annotator Amelie Becker (§2, §5.2): rules B1–B5 in §6.2 and §7.1; C16/G14 resolved, C22/C23 and Q-N26 added, evidence on Q-N23; before/after figures for both annotators in §7.4; test count 469; B5 without points like C22; rule 4 one finding per treatment (G8); infusion/noradrenaline/oral glucose given their ABCDE step where it was missing. |
