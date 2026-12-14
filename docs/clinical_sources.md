# Clinical sources — what Dr. Adams actually said

**Why this file exists.** Every clinical rule in the tool has to be traceable to
a source (PROJECT_OVERVIEW §0). The primary source is the meeting with
Dr. Adams on **21 Sep 2026**, whose raw auto-transcription is a noisy 47 KB text
file with no speaker labels. That file lives in Sciebo, not in this repo. This
document keeps the part that matters: **the verbatim quotes that back each
rule**, so a rule can be checked without reading the transcript. Since
14 Dec 2026 there is a second annotator, Amelie Becker: her written comments
and the rules taken from them are in their own section near the end.

**How to read it.** Quotes are copied verbatim from the auto-transcription,
including its errors and repetitions; only obvious filler ("um", "uh", stutter
repeats) is trimmed. Where the transcription garbled a term, the correction is
in brackets. **Speakers are not labelled in the source** — attribution to
Dr. Adams is inferred from context and is noted where it is not certain.

**Confidence markers**
- **Direct** — he stated it as a rule.
- **Hedged** — he qualified it ("let's say", "maybe", "I think").
- **Assent** — someone else proposed it and he agreed.

---

## R1 — First action: address the patient, check breathing. In every scenario.

**Direct.**

> "this algorithm always starts with, is the patient awake and does he breathe?
> So, just talk to the patient, hello. If he opens his eyes, everything is fine.
> If he's talking to you, he's also breathing and so everything is fine. So,
> this check can maybe take for two seconds."

> "we want our students and even the experienced emergency physicians to check
> if the patient is awake and we want the students and the physicians to check
> breathing first. So, to address your question, this is as expected as the very
> first action."

On the healthy scenario specifically:

> "I think we should do it like this. More in every condition, including the
> healthy condition." … "normally it sounds a little bit dogmatic, but we want
> the students to check this. So I would prefer even for the healthy scenario to
> do it like this."

His reason — it is about habit, not about this patient:

> "so they have to think about this at every patient. So when you treat 99
> patients, you don't forget it at 3am in the morning when you are treating the
> patient number 100."

## R1a — Exception when the patient speaks first

**Hedged, and contradicted by his own annotations** (→ C4, Q-N2).

> "when the patient is talking to you while you are coming inside, you don't
> have to be so specific and check the person's breathing. So then you know, the
> patient is awake and the patient is breathing because when you speak, you
> breathe."

But then:

> "**maybe** we can do it like this. When the patient is talking while you're
> coming inside your room, then you don't have to address this single button,
> **maybe**. So this would **maybe** be the right procedure, **I think**."

Three hedges in two sentences. And in S5/S6 the patient *does* speak first, yet
his written annotation still says *"besser vorher Ansprache und Atemkontrolle"*.
**Do not encode this as a blanket exemption.**

His most specific statement came later, as a written comment on `Atmung prüfen`
in the healthy-patient log (`Stufe 1-Gesund`, 1:19, `annotations.csv`):

> "Sehr gut (Atmung überprüfen sinnvoll zu beginn, Einschränkung: Pat hat
> bereits am anfang gesprochen, atmen ist daher möglich, der vollständigkeit
> halber ist das hier aber korrekt)"

So speech shows that breathing is *possible*, but the check still belongs at
the start "der Vollständigkeit halber". In the stroke log he wrote on the same
check at 2:11: *"Korrekt, aber hätte früher erfolgen sollen (A/B)"*.

**As implemented (`rule1_expected_first_actions`, commit `173b8c4`).** R1a no
longer skips R1; it only softens it:

- The breathing check is expected before any assessment step from B to E.
  Logistic actions (emergency kit, call staff, …) do not count as preceding.
- A late check is `CORRECT_BUT_MISORDERED` (korrekt with a note), whether or not
  the patient has spoken. The note mentions the speech if there was any.
- A missing check is `OMISSION` (falsch) unless the patient spoke within 30 s
  of the first action; then it is a note. **The 30 s window is a team
  assumption**, not from Dr. Adams.

This matches both written comments above and the S5/S6 annotations; the
blanket exemption matched none of them, because the simulated patient speaks
at the start of every scenario.

## R2 / R3 / R4 — ABCDE order is invariant; re-enter at A after an intervention

**Direct.** This is the single most emphatic passage in the whole meeting.

> "everything we do in this context is about this scheme, everything. […] so
> everything we do, everything in this context is about this scheme, you find
> everything in this scheme. […] every right or wrong answer you can find in
> this scheme."

> "you don't skip any point at the scheme. When you start with A it doesn't
> matter what the patient looks like, you start with A, you continue with B and
> you continue with C."

Re-entry at A after treating a problem (R3):

> "when the C problem like maybe a real low blood pressure is addressed by
> getting an IV, getting some fluids and getting a vasopressor, **you start at A
> again** — we don't have an A problem, don't have a B problem … and then
> continue to D. And this is always the same, this doesn't change depending on
> the pathologies."

> "**what's really important is that the order never changes.**"

Starting at D or E is always wrong (R4):

> "if you start with like D or E at this scheme — E would be for example
> measuring the patient's temperature — and if you start with E at the beginning
> of the scenario **this would be wrong**. […] this would be wrong in every case."

**Note:** R3's *"re-enter at A"* is clinical behaviour he described. Detecting
"a pass has ended" from a log is an **engineering inference**, not something he
specified.

## R5 — No fixed time window per ABCDE letter

**Direct.**

> "when you have a severe A problem, it's possible that you stay and play at A
> for maybe two, three, four minutes until you go to B, because you have to
> intubate the patient. So you can't say 'in the first two minutes you should
> have examined the whole body' — that could be wrong if the patient isn't
> breathing anymore."

> "in other cases it would be totally wrong to say we should measure the blood
> glucose in the first two minutes when the patient can't breathe properly or
> has a circulation problem."

A first quick pass through A–D, however, is fast:

> "at first you should do a little bit of A, a little bit of B, a little bit of
> C, a little bit of D and this can take maybe 20 seconds."

## R6 — Oxygen: the *decision* within 20–30 s

**Hedged.** Note carefully: the threshold is on the **decision**, not on the
oxygen arriving.

> "there is no written time in the guideline. So there is no 'you should
> administer oxygen in 10 seconds or 15 seconds'. So there's just as fast as
> possible when you get an idea that the patient is severely ill."

> "And what is as fast as possible? It is like, **let's say** in a normal
> scenario, it's like 20 to 30 seconds. Then you should have the idea in your
> mind that oxygen now is a good idea. **That it can be administered a little bit
> later, like a minute later.** So you have to get the bottle, you have to open
> the bottle, you have to get the mask … This can maybe take one or two minutes,
> but your idea of getting oxygen to the patient should be in, yeah, let's say
> 20 to 30 seconds."

Since the log records the *command to an NPC*, that command is the observable
proxy for the decision:

> "you just address one of your team … and say, person XX, please give oxygen to
> the patient. And then this is what you do with the NPCs in this scenario. So
> the idea and the command to give oxygen to the patient should be in, let's
> say, 30 seconds."

## R7 — Vasopressor: decision in ~5 s, given 20–30 s after that

**Hedged.**

> "normally the most used vasopressor here in Europe is noradrenaline … when you
> get an idea of a low blood pressure then you should give noradrenaline. So
> this is the right decision, and **I think maybe** the decision should come to
> your mind in like five seconds … **normally** it should come to your mind in
> five seconds, so **let's say** 20 to 30 seconds afterwards it would be wrong
> when you don't give any vasopressors."

## R8 — React to a pathological vital sign

⚠ **Two different numbers for two different examples** (→ C20). Do not
generalise one threshold across all vitals.

For oxygen saturation:

> "when the saturation of oxygen, for example, let's say 85 — then you have to
> react. And when you **don't react in 30 to 60 seconds**, this would be wrong."

For blood pressure:

> "when the blood pressure lowers, like maybe at minute six … the player should
> start to give an IV to the patient, should give some fluids, should use a
> vasopressor. And when he doesn't do anything of this in, let's say, **the next
> one or two minutes**, this would be wrong. This would be really, really wrong."

The general principle behind both:

> "treat first what kills first."

> "it is judged **per session**." (asked whether thresholds are absolute or
> contextual)

## R9 — SpO₂ below 90–93 requires a reaction

**Direct.**

> "when the measurement of saturation of oxygen — this red light finger clip —
> lowers, goes down maybe lower than 90, lower than 93, this is the range, lower
> than 90 to 93, then you have to react to this."

This is also his stated reason for wanting the **Vital Log** in the export at all
(→ refutes the "Vital Log not needed" conclusion, C2):

> "this is why I wanted to have this in the logs, because this is the time even
> when this starts to lowering, like maybe five minutes after the scenario
> starts — then the students or even the graduated physicians should start to
> react."

> "this is the reason we want the player to have a closer look to the vital
> parameters all the time. […] when you recognize that the vital parameter
> changes to any pathological measurements, then you should react to this."

## R10 — ReCap > 2 s means severely ill; full-flow oxygen is then justified

**Direct.**

> "the normal is two seconds. When the recap time takes longer than two seconds,
> this is a sign of your capillary … blood circulation in your hand doesn't work
> anymore. So all your blood and all your circulation works near your heart at
> the thoracic or abdominal part of your body but not at the extremities and the
> hand. So this is a real severe sign of an ill patient."

> "when you have any idea of a real severely ill patient you can go with a full
> flow of oxygen over the mask. […] **every time you do this, this is right.**"

> "You can lower the rate of oxygen given to the patient in the next minutes
> when you get the idea that the patient isn't unstable."

⚠ **Tension with the NBA flow**, which lists *"Sauerstoffgabe ohne Indikation bei
SpO₂ über 96 %"* as a negative. Both can hold — a prolonged ReCap *is* an
indication — but the tool must check the indication, not just the SpO₂ number.

## R11 — New chest pain → 12-lead ECG within 10 minutes

**Direct.** Also confirmed by the S8 annotation.

> "the patient is maybe feeling some chest pain. And when the patient is talking
> to you and you really get the idea the patient has a severe chest pain, for
> example, the guideline says that you have to do an ECG in the next 10 minutes
> and a doctor should check this ECG in the next 10 minutes. When you go to an
> emergency room at any time and you say you have some pain in your chest, an
> ECG should be done in 10 minutes."

This is his example of why the **Patient Talk Log** is useful:

> "this is why the patient log would be great."

⚠ Note the NBA flow calls a 12-lead ECG **before** shock diagnostics a negative.
R11 is triggered by *chest pain*, not by instability — they are different
triggers, and the tool must keep them apart.

## R12 — Hypoglycaemia: normal range, and why "insufficient" is "wrong"

**Direct on the range, hedged on the dose.**

> "when you have such a low blood sugar like 18 — normally it should be **80 to
> 120**, this is the normal range — then you can't take some juice. So this
> would be, that wouldn't be the correct answer."

> "you start with like **eight to sixteen milligrams** of sugar, this is the
> normal dose … for the first step, the first approach … these are **two to four
> small ampoules of G40**, and then you get some G20 or G10, 500 millilitres over
> half an hour."

⚠ He said "milligrams" but describes ampoules of G40 — the unit is almost
certainly **grams**. Treat the *number* as sourced and the *unit* as a
transcription/slip artefact.

Why G5/G10 and juice are insufficient:

> "G stands for glucose, five or 10 stands … it's like a percentage of sugar in
> it. And five is a real low percentage. […] when you have a blood sugar of 18,
> you normally can't speak anymore. Some of the patients have seizures … So the
> patient when you have 18 milligrams per decilitre really needs lots of sugar."

The verdict rule (R14) comes from exactly this case:

> "the idea of giving some glucose in this context is right. You had the right
> idea of giving some glucose … **but it was not sufficient. And because it
> wasn't sufficient, it's wrong.** So I would prefer to say, yeah, it wasn't
> sufficient and because it wasn't sufficient, it was wrong."

And the feedback he wants alongside that verdict:

> "it would be really nice to have something like: yeah, you had the right idea,
> but normally you shouldn't take the G5 or G10, you should take G20 or even
> G40."

The correct therapy, seen in the log:

> "glucose lösung 20%, 500 millilitres … **this is the right therapy for such a
> low blood sugar**."

## R13 — Keep measuring BZ until it stabilises, and beyond

**Assent** — formulated by a student, confirmed by Dr. Adams.

His setup:

> "what's even more important is the continuous measurement of the blood sugar,
> because every patient needs another dose of sugar … when you have too much
> insulin in your body the insulin is still working, so you can get the patient
> some sugar and it's maybe rising a little bit because the insulin is still
> working. So you have to do a continuous measurement … when it's rising to 80
> or to 100 then it's fine for the first minutes, but then you have to do some
> more measurements over the next 10 or 20 minutes."

Student: *"so I'm hearing here a new rule like you have to continue measuring
until the blood sugar stabilizes and then even some more minutes after that, and
if this monitoring is not taking place then there is also a penalization"* —

> "No, it should have continued being monitored until it got to normal levels
> and even to stabilization afterwards. Right."

⚠ The transcript has no speaker labels here and the two turns run together, so
where exactly the student's sentence ends and his answer begins is a judgement.
The "No" reads as a discourse marker agreeing with "this is not good", not as
disagreement — but if R13 ever becomes contentious, this is the passage to
re-check against the recording.

## R14 — Insufficient = incorrect (binary verdict), nuance in the feedback text

**Direct**, but the final call was deferred until he sees the prototype (Q-N3).
Source quote is under R12 above ("because it wasn't sufficient, it was wrong").

## R15 — The healthy scenario uses the same rubric

**Direct.**

> "the healthy scenario is just for our students to have a look around, to get to
> know how the patient and the virtual reality is working … I think we should do
> it in the same manner, because they have some time to check if the patient is
> awake, if he's breathing properly, if the lungs sound good, if he has some
> problems with the abdominal part or whatever, do some neurological checks. So
> yeah, I think we should do it in the same manner."

---

## R16 — After a successful resuscitation (ROSC): ERC post-resuscitation care

**Source.** Not a meeting quote. Asked for "the steps after a successful
resuscitation" (Q-N25, e-mail of 29 Nov 2026), Dr. Adams replied on 7 Dec 2026 by
sending the **post-resuscitation care algorithm of the ERC Guidelines 2025**
(one flowchart image, kept in Sciebo, not in this repo). He added no comment of
his own, so the guideline is the source and what it says counts as **Direct**.
Summary in our words (the figure itself is the reference):

| Phase in the flowchart | Content | In the VR log? |
|---|---|---|
| Immediate treatment: airway and breathing | SpO₂ target 94–98 %; advanced airway; waveform capnography; ventilation to normocapnia | SpO₂ (Vital Log), oxygen, intubation: **yes**. Capnometry: logged by the game itself after every intubation, so not a student decision. Normocapnia: **no** (no etCO₂) |
| Immediate treatment: circulation | 12-lead ECG; reliable IV access; systolic target above 100 mmHg via crystalloid fluids, invasive arterial pressure monitoring and, if needed, a vasopressor or inotrope | ECG, IV line, fluids, noradrenaline, systolic pressure: **yes**. Arterial line: **no action in the game** |
| Immediate treatment | Prevent fever | Temperature measurement only, no cooling action |
| Diagnosis | Cardiac cause and ST elevation or instability → coronary angiography ± PCI; otherwise consider head-to-pelvis CT; treat non-cardiac causes | **No** (no such actions; CT only in the voice log) |
| Optimising recovery | ICU admission and care (MAP above 60–65 mmHg, normoxia, normoglycaemia, seizures, prognosis after 72 h), secondary prevention, follow-up, rehabilitation | **No** — outside the VR session |

**What the tool encodes** (`app/models/resuscitation.py`, `evaluate_post_rosc`):
after the ROSC a 12-lead ECG, IV access, oxygen when SpO₂ is below 94 %, fluids
or noradrenaline when the systolic pressure is 100 mmHg or lower. The arrest
phase ends at the ROSC, so adrenaline is wrong again and noradrenaline needs
fluids first again.

**Hypotheses** (team, marked in code and config):
- The ROSC is read from the Vital Log: no arrest sign from some reading to the
  end of the log, for at least 2 readings (`ROSC_MIN_READINGS`).
- Missing steps are judged only if the log goes on at least 3 minutes after the
  ROSC (`POST_ROSC_MIN_OBSERVATION_S`).
- The advanced airway is expected only while the GCS is 8 or lower — the
  flowchart does not say whether it applies to a conscious patient.
- "Prevent fever" is read as: the temperature has to be measured after the ROSC.

**No time targets.** The flowchart gives none, so a step is only missing or not,
never late.

**Data.** None of the logs in `data/clean_logs/` contains a ROSC (the only real
arrest, haemorrhage K_1, lasts until the log ends). The rules are tested on
synthetic data and on that log with circulation added back
(`tests/controllers/test_post_rosc_end_to_end.py`).

---

## Amelie Becker's annotations (14 Dec 2026) — a second annotator

**Source.** E-mail of 14 Dec 2026 to the case-study group, Dr. Adams in CC,
with five logs she annotated in red (Blutung, Hypoglykämie ×2,
Lungenarterienembolie ×2, played 9/10 Nov). Her role at the Uni Köln is not
stated in the mail. The PDFs and the mail are in Sciebo; her 94 comments are in
`data/clean_logs/annotations_becker.csv`, verbatim, and the quotes below come
from there. Unlike the meeting transcript these are **written** comments, so
they are quoted as written (one PDF line-break artefact: "hättegeholt").

**Confidence.** Her comments are direct statements and the tool encodes them as
**Direct** where Dr. Adams says the same or does not contradict her, and as a
**hypothesis** where only she says it. Where the two disagree, it is noted.

Guidelines she points to in the mail (AWMF register):

- S3-Leitlinie *Sauerstoff in der Akuttherapie beim Erwachsenen* (020-021,
  2021, listed by AWMF as expired) — the SpO₂ target **92–96 %** for adults
  without a risk of hypercapnia, which she cites in four comments
- S2k-Leitlinie *Diagnostik und Therapie der Venenthrombose und Lungenembolie*
  (065-002, 2023) — point-of-care echocardiography in the unstable PE
- S3-Leitlinie *Therapie des Typ-1-Diabetes* (057-013, 2023)

### B1 — ABCDE order by phase; "vertretbar" for pulse and ReCap → R2

Every early C/D/E action is commented against the **B assessment as a whole**,
not against the previous action:

> "Falsche Reihenfolge: „Blutdruckmanschette“ ist C-Maßnahme und erfolgte hier
> vor Beendigung des B-Assessment" (Blutung, 3:12)

> "Falsche Reihenfolge: „Palpation Abdomen“ ist C-Maßnahme und erfolgte hier vor
> Beendigung des B-Assessment (zuvor sollte z.B. Palpation des Thorax,
> Auskultation oder Pulsoxymetrie erfolgen)" (Hypoglykämie 2, 4:30)

That sentence also names what the B assessment is: thorax palpation,
auscultation, pulse oximetry (`B_ASSESSMENT`). A C exam that only comes after D
is wrong too:

> "Falsche Reihenfolge: „EKG 3-Kanal“ ist C-Maßnahme und erfolgte hier zu spät,
> d.h. erst im D-Assessment" (Hypoglykämie 2, 12:04)

Pulse and ReCap before B is finished: wrong in principle, acceptable here —

> "Falsche Reihenfolge: „Puls messen“ ist C-Maßnahme und erfolgte hier vor
> Beendigung des B-Assessment (in diesem Fall vertretbar, da weitere Gegenstände
> für das B-Assessment fehlten – zum Beispiel Stethoskop, Pulsoxymetrie -, jedoch
> wurde noch kein NPC mit dem Holen der Gegenstände beauftragt)" (Blutung, 1:23)

Dr. Adams on the same situation: *"Korrekt (kann entweder direkt am anfang oder
unter C des ABCDE-Schemas erfolgen)"* (Gesund). Both accept it, so the tool shows a
note without points (`ALLOWED_AT_START`). Her reason ("weil Gegenstände fehlten")
cannot be read from a log, so the tool accepts pulse and ReCap at the start in
general. She also counts heart and abdominal auscultation as C:

> "Falsche Reihenfolge: „Auskultation Herz“ sollte als C-Maßnahme erst nach
> abgeschlossenem B-Assessment erfolgen" (Hypoglykämie 1, 3:44)

### B2 — A cancelled action did not happen

> "Falsch: Gegenstand hättegeholt werden müssen, um die Maßnahme zeitnah
> durchzuführen" (Lungenarterienembolie 2, 3:44, on "Sauerstoffgabe | Abbrechen")

> "Falsch: Sauerstoffgabe war in diesem Fall klar indiziert bei spO2 von 82% […]
> → Sauerstoffmaske war nicht vorhanden und wurde im weiteren Verlauf nicht
> geholt" (Lungenarterienembolie 1, 2:29)

**Direct.** Encoded: a Start the game cancels ("Abbrechen") counts as not done
(`cancelled` in the parser); a cancelled action never repeated is shown without
points, and what it means for the patient is judged by the rule it belongs to
(e.g. oxygen not given → R8).

### B3 — Hypoglycaemia: route by consciousness, the right infusion, recheck → R12, R13

Oral glucose is wrong **because the patient is not awake**, not per se:

> "CAVE: Pat. mit quantitativer Bewusstseinsstörung (→ mögliche Schluckstörung,
> Fehlen von Schutzreflexen) und kritisch niedrigem Blutzucker → in diesem Fall
> ist eher eine intravenöse Glukose-Gabe indiziert mit Glukose-haltigen
> Infusionslösungen (z.B. G20% oder G40%)" (Hypoglykämie 2, 12:55)

> "(alternativ zur oralen Glukosegabe bei wachen, schluckfähigen Pat.)"
> (Hypoglykämie 2, 14:22)

Dr. Adams, Hypoglykämie Test 1: *"jetzt bei GCS 15 kann auch die orale Gabe
verwendet werden"*.
Encoded: oral glucose is INCORRECT only below GCS 15 (`wrong_route_below_gcs`),
once per session. Her wording is hedged ("eher"), his R12 quote is not; the GCS
cut-off at 15 is the team's reading of both.

An infusion without glucose first is the wrong solution:

> "Falsche Infusionslösung ausgewählt: korrekt wäre in diesem Fall G20%- oder
> G40%-Infusionslösung" (Hypoglykämie 1, 6:00)

> "Falsch: „Infusion“ vor kausaler Therapie der Hypoglykämie" (Hypoglykämie 1, 6:03)

**Direct** → `rule_infusion_before_glucose`. The BZ recheck (R13, so far only
**Assent**) is now also written down by her:

> "Fehlend: erneute Blutzuckermessungen zur Kontrolle eines möglichen
> Therapieerfolgs nach Glukosegabe" (Hypoglykämie 2, 14:22)

→ `rule_bz_recheck`.

### B4 — The decision at the end

> Blutung, "Entscheidung: OP": "korrekte Entscheidung"

> Lungenarterienembolie 1, "Entscheidung: Übergabe Arzt": "Falsche Entscheidung:
> bei dringendem V.a. Lungenarterienembolie muss hier notfallmäßig eine
> CT-Angiographie durchgeführt werden und sollte nicht verzögert werden"

> Hypoglykämie 1, "Entscheidung: Auf Station belassen": "Korrekte Entscheidung,
> da Hypoglykämie behoben ist und Pat. wieder GCS 15 hat"

> Hypoglykämie 2, same decision: "Falsche Entscheidung: Pat. mit persistierender
> quantitativer Bewusstseinsstörung (GCS < 15) muss überwacht werden → darf nicht
> auf Normalstation belassen werden"

**Direct.** Dr. Adams marked "CT-Angiographie" "korrekt" in both of his PE logs; the NBA
target flow ends in a re-operation for the bleeding. Encoded per scenario
(`decision_check`): bleeding — OP is right, anything else wrong; PE — CT
angiography right, anything else wrong; hypoglycaemia — "Auf Station belassen"
right only at a last GCS of 15, other decisions not judged (she does not say
which other one would be right; Dr. Adams left "Intensivstation" uncommented
twice).

### B5 — Blood draw and BGA before the infusion

> "Falsche Reihenfolge: Blutentnahme & BGA so früh wie möglich nach pVK-Anlage
> und vor Infusionsbeginn (CAVE: Verdünnungseffekte mit Verfälschung von
> Parametern)" (Blutung, 6:24)

**Hypothesis as a rule:** Dr. Adams called both blood gases after the infusion
in his PE logs right: "Sehr wichtig bei Luftnot, korrekt entscheidung"
(Lungenembolie, 5:15) and "Korrekt, BGA bei Luftnot und Brustschmerz wichtig"
(Lungenembolie 2, 5:58). So it is only a note without points (MISORDERED,
`no_deduction`), as for the pulse at the start (C22) —
`BLOOD_DRAW_BEFORE_INFUSION`.

### Not encoded (yet)

| Her comment | Why not |
|---|---|
| "Fehlend: Messung von Herzenzymen inklusive Troponin sowie D-Dimere" (LAE 1) | The log does not say which values were ordered with a blood draw in a form the tool can rely on |
| "Fehlend: transthorakale (point-of-care) Echokardiographie" (LAE 2), S2k guideline | Absence of an action that the game may not offer; needs a scenario-level "expected actions" list |
| "Fehlend: Einleitung einer Transfusion nach vorherigem Bedside-Test" (Blutung) | Same: an expected action, conditional on the ultrasound finding |
| "Falsch / Falsche Reihenfolge: fehlende Indikation für Abdomen-/FAST-Sonographie" (Hypo 2, LAE 1) | Ultrasound is low-value in the bleeding config only; in other scenarios it would need its own decision |
| SpO₂ target 92–96 % (S3 guideline) vs. the tool's thresholds (< 94 / < 90) | A threshold change affects every scenario: C7, for Dr. Adams |
| "Fehlend: D-Assessment (mindestens GCS-Bestimmung)" (LAE 2) | Supports Q-N23 (a step never examined), no deduction until decided |

## Team working assumptions from the same meeting

Not clinical rules, but numbers the team agreed to work with.

**Infusion rate — 100 ml/min.** Hedged, and explicitly provisional:

> "normally it's like, let's say, **60 to 100 millilitres a minute**. It depends
> on the intravenous access you have … it goes from maybe 15 ml/min for small
> children up to three or 400 ml/min for bigger patients that are losing lots of
> blood. So normally it's like 60 to 100 and **I think we should go with 100**
> … for now we can work with 100 millilitres per minute."

**Scenario duration is not a quality signal on its own** — see
`nba_target_flow.md` §1.

## Gaps in the log export, raised by Dr. Adams himself

These are requests to the vendor (through UKK), not rules. They are the reason
several judgements cannot currently be made from a log at all.

| Missing from the export | Why it matters | His words |
|---|---|---|
| **Dose/volume of glucose given** | Without it, "enough sugar?" cannot be judged | "we have to add something like an amount of sugar" |
| **Perfusor rate — the time base** | "2.5 mg adrenaline" alone is meaningless; over 10 min it is a normal order, as a bolus it is a lethal one | "when you say it's 2.5 milligram, this is way too much. And you also need the time in … '2.5 milligram of adrenaline running inside the patient in the next 10 minutes' — that would be the right showing in these logs" |
| **PVK gauge / colour** | Determines the achievable infusion rate | "this is a peripheral venous catheter and we don't have any colour or size, so this is missing" |

He also offered to annotate the **Vital Log** itself in future exports, which the
current six logs do not have:

> "Maybe I can do this a little bit more in my next text that I put to the log."

> "I can add this to my comments." (asked for normal ranges of GCS, HR, RR)

And to supply more annotated logs:

> "I can provide you with some more logs, and you will get, for every scenario,
> in different levels. I think that won't be a problem. […] we will start to
> collect them right now."

---

## Other reference material (kept in Sciebo, not in this repo)

| Source | What survives from it | Where it is used |
|---|---|---|
| `Hardware_Characteristics.pdf` — e-mail from Dr. Adams, 15 Jul 2026 | The UKK VR PC specs, which set the ceiling for anything running locally (e.g. Whisper on an RTX 3080) | PROJECT_OVERVIEW §5.6 |
| `AI_in_MedicalTraining.pptx` — kick-off slides, Prof. Algorri, 30 Jul 2026 | Goal 1 = logs → timeline → rubric. Goal 2 = audio. **Direction only** | PROJECT_OVERVIEW §3 |
| `Entwicklung eines standardisierten Bewertungsmodells für VR.docx` — technical concept, ≤ 30 Jul | An event taxonomy and an example log, both **invented**. Not a real export — do not derive parser facts from it | PROJECT_OVERVIEW §0, §5.3 |
| `Ablauf_Notfall auf Normalstation_NBA.docx` | Extracted in full → `docs/nba_target_flow.md` | §6.4 |
