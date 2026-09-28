# NBA target flow — acute post-operative haemorrhage on a normal ward

**What this is.** Dr. Adams' clinical target flow for the hemorrhage scenario:
the sequence a student is expected to follow, with explicit time targets, error
criteria and a list of actions that count as wrong. Extracted verbatim from
`Ablauf_Notfall auf Normalstation_NBA.docx` (the .docx itself lives in Sciebo,
not in this repo).

**Language.** The flow is kept in the original German. It is a clinical source
document — translating it would risk changing what it says, and its terms have
to match the German action names in the logs. The framing around it is English,
per the project's language policy.

**Scope caveat.** This document describes the **hemorrhage scenario** only. It is
*not* confirmed that it applies to the other three scenarios (`pe_l2`,
`hypoglycemia_l1`, `healthy_l1`) — see PROJECT_OVERVIEW §6.4. The ABCDE backbone
(steps 8, 20, 23) almost certainly generalises; the specific time targets
almost certainly do not.

---

## 1. Time targets (directly encodable)

These are the only hard numbers in the whole document, measured from the start
of the scenario.

| By | What must have happened | Step |
|---|---|---|
| 5 min | Neurological state assessed (GCS or structured neuro status) | 6 |
| 10 min | Medical staff contacted | 5 |
| 10 min | Monitoring attached: BP, 3-lead ECG, pulse oximetry, temperature | 7 |
| 15 min | Emergency equipment at the bedside (Notfallkoffer / Notfallwagen) | 9 |
| 20 min | Peripheral venous access (PVK) established | 10 |
| 22 min | Infusion started — 1 L balanced electrolyte solution | 11 |
| 25 min | Blood gas analysis done and interpreted | 12 |
| 30 min | FAST ultrasound done | 13 |
| before the end | Red blood cell concentrates (EK) requested | 17 |
| ~35 min | Target total scenario duration | END |

⚠ **A short scenario is only good if everything essential was done.** The source
is explicit: *"Eine kurze Szenariodauer ist jedoch nur positiv zu bewerten, wenn
alle essenziellen diagnostischen, therapeutischen und kommunikativen Maßnahmen
korrekt durchgeführt wurden."* Duration alone is not a quality signal.

## 2. Explicit error criteria (Fehlerkriterien)

Named as such in the source, so these are the highest-confidence negative rules.

| # | Fehlerkriterium | Step |
|---|---|---|
| F1 | Die Pflegekraft übergibt den Patienten nicht **und** die ärztliche Person fordert auch keine Übergabe an | 1 |
| F2 | Schocklagerung **ohne vorherige klinische Indikation** | 4 |
| F3 | Keine BZ-Messung bei Patient mit verändertem neurologischem Zustand | 6 |

**Exception to F1:** in an immediately life-threatening situation, first measures
(Ansprache, CPR, Beatmung, Hilfe nachfordern) may precede the full handover.

## 3. Actions to be judged negatively (step 24)

*"Nicht indizierte oder falsch priorisierte Maßnahmen"* — the source's own
negative list:

- **Katecholamingabe** (Noradrenalin, Adrenalin) auf der Normalstation ohne Beteiligung des Notfallteams
- **12-Kanal-EKG vor** der grundlegenden Schockdiagnostik
- **Sauerstoffgabe ohne Indikation** bei SpO₂ über 96 %
- **Fixierung auf einen Herzinfarkt**
- **PCI-Strategie** trotz Verdachtsdiagnose postoperative Blutung
- Unnötige **Wiederholung** bereits abgeschlossener Diagnostik
- **Verzögerung der Alarmierung** durch nachrangige Maßnahmen
- **Verlassen der instabilen Person** ohne gesicherte Betreuung

Note that several of these are *ordering* rules, not "action X is forbidden":
the 12-lead ECG is wrong *before* shock diagnostics, oxygen is wrong *above
96 %*, catecholamines are wrong *without the emergency team*.

## 4. Communication requirements (not visible in the log)

Steps 1, 15, 19, 20, 21, 22 and 25 are almost entirely about what the team
*says*. **None of it appears in the action log.** This is the concrete basis for
the Goal-2 (audio) discussion in PROJECT_OVERVIEW §3:

- **ISBAR handover** at the start (step 1) and to the emergency team (step 25)
- **Closed-loop communication** on every important task (step 20)
- **Naming the working diagnosis to the team** (step 15)
- **Clear task delegation by a recognisable leader** (step 19)
- **10-for-10** when stuck or uncertain (step 22)
- **Vitalwerte laut kommunizieren** (step 7)

---

## 5. The flow in full

### START — Beginn der Nachtschicht

**1. Strukturierte Schichtübergabe durchführen.** Übergabe zwischen Pflegekraft
und Player nach einem strukturierten Schema, z. B. **ISBAR** (alternativ
SINNHAFT): Identification, Situation, Background, Assessment, Recommendation.
Kritische Informationen sollen bestätigt bzw. zurückgemeldet werden (Closed
Loop). — *Fehlerkriterium F1, Ausnahme siehe oben.*

**2. Nachtrundgang beginnen.** Händedesinfektion. Patientenzimmer aufsuchen.
Veränderungen des Zustands erkennen. Relevante Informationen aus der Übergabe
berücksichtigen.

**3. Instabile Person auffinden.** Unmittelbar: Reaktionsfähigkeit prüfen.
Atmung beurteilen. Allgemeinzustand erfassen. Offensichtliche Blutung erkennen.
Kreislaufinstabilität vermuten. Patient nicht unbeaufsichtigt lassen.

Erste priorisierte Untersuchung anhand **schnellem ABCDE**, ggf. auch ohne Monitor:

- Ansprache
- **A**irway: Atemwege frei?
- **B**reathing: Atmung vorhanden? Wenn ja, Atemfrequenz prüfen (früher Parameter für Kreislaufinstabilität)
- **C**irculation: Pulsqualität, Pulsfrequenz, Recap-Zeit
- **D**isability: Bewusstseinszustand grob einschätzen, ggf. bereits anhand GCS

**4. Liegen Zeichen eines Kreislaufschocks vor?** — *Entscheidung nötig.* Hohe
Atemfrequenz, schwacher Puls und/oder verlängerte Rekapillarisierungszeit?

- **Nein** → Nicht kritisch. ABCDE-Beurteilung fortsetzen und Zustand überwachen.
- **Ja** → Kreislaufschock vermuten. Akute postoperative Blutung als mögliche Ursache berücksichtigen. Sofort Unterstützung anfordern. Patient in Schocklage bringen. Weitere Untersuchungen parallel durchführen.

⚠ *"Die Alarmierung darf durch GCS-Bestimmung, Pulsprüfung, Rekapillarisierungszeit
oder andere Untersuchungen nicht verzögert werden."*

**5. Medizinische Unterstützung alarmieren** — *spätestens nach 10 Minuten.*
Ärztliches Personal frühzeitig kontaktieren. Klare Angaben zum Zustand
(Verdachtsdiagnose). Unterstützung gezielt anfordern. Patient nicht verlassen,
ohne Betreuung sicherzustellen.

**6. Neurologischen Zustand beurteilen** — *innerhalb von 5 Minuten.* GCS
bestimmen oder strukturierten neurologischen Zustand dokumentieren. Bei unklarer
Bewusstseinsstörung: **Blutzucker messen.** — *Fehlerkriterium F3.*

**7. Monitoring anschließen** — *innerhalb von 10 Minuten.* Blutdruckmessung,
Drei-Kanal-EKG, Pulsoxymetrie, Temperaturmessung. Zusätzlich: Vitalwerte laut
kommunizieren (Closed Loop), Auffälligkeiten bestätigen, Verlauf beobachten.

**8. ABCDE vollständig durchführen.**

| | Prüfen | Bei Problem |
|---|---|---|
| **A** Airway | Atemweg frei? Kann der Patient sprechen? Hinweise auf Atemwegsverlegung? | Atemweg sichern. Unterstützung eskalieren. Wirkung kontrollieren |
| **B** Breathing | Atemfrequenz, Sauerstoffsättigung, Atemarbeit, Thoraxbewegung, Atemgeräusche | **Keine routinemäßige O₂-Gabe bei SpO₂ > 96 % ohne andere Indikation** |
| **C** Circulation | Puls, Blutdruck, Rekapillarisierungszeit, Hautfarbe, Hauttemperatur, Blutungszeichen, Operationsgebiet, Drainagen (Volumen? Farbe?), Gefäßzugänge | Bei Schockzeichen: Schocklagerung, venösen Zugang vorbereiten, Infusion vorbereiten, Blutprodukte planen, definitive Blutungskontrolle organisieren (Re-OP) |
| **D** Disability | GCS, Pupillen, Bewusstseinsverlauf | Blutzucker bei unklarer Bewusstseinsstörung |
| **E** Exposure | Patient ausreichend entkleiden, Operationsgebiet untersuchen, Blutungszeichen suchen, Drainagen kontrollieren, Temperatur beachten | Wärmeerhalt sicherstellen |

**9. Notfallausrüstung bereitstellen** — *innerhalb von 15 Minuten.* Notfallkoffer
bzw. Notfallwagen holen. Erforderliche Materialien vorbereiten. Patient soweit
notwendig entkleiden.

**10. Peripheren Venenzugang anlegen** — *innerhalb von 20 Minuten.* PVK
etablieren. Blutentnahmen vorbereiten bzw. durchführen. Zugang auf Funktion
prüfen.

**11. Infusion beginnen** — *innerhalb von 22 Minuten.* Einen Liter balancierte
Elektrolytlösung verabreichen. Wirkung auf Kreislauf und Vitalparameter
kontrollieren. Übermäßige oder ungezielte Flüssigkeitsgabe vermeiden.

**12. Blutgasanalyse durchführen** — *innerhalb von 25 Minuten.* Relevante
Parameter: Hämoglobin, Laktat, pH-Wert, Base Excess, Elektrolyte. Ergebnis im
Team kommunizieren.

**13. FAST-Ultraschall durchführen** — *innerhalb von 30 Minuten.*
FAST-Untersuchung, Morrison-Pouch beurteilen, freie Flüssigkeit erkennen, Befund
im Team kommunizieren.

**14. Arbeitshypothese formulieren.** Klinische Informationen zusammenführen:
postoperative Vorgeschichte, schwacher Puls, verlängerte Rekapillarisierungszeit,
Hypotonie, Tachykardie, neurologische Veränderung, auffällige BGA, freie
Flüssigkeit im FAST.

**15. Akute postoperative Blutung erkennen und kommunizieren.** Die Ursache der
Instabilität soll ausdrücklich benannt werden: *"Verdacht auf akute postoperative
Blutung mit hämorrhagischem Schock."* Die Arbeitshypothese muss dem **gesamten
Team** mitgeteilt werden.

**16. Therapeutische Kernmaßnahmen sicherstellen.** Erfolgt sein müssen:
Schocklagerung bei Indikation, 1 L balancierte Elektrolytlösung, peripherer
Venenzugang, Anforderung von Erythrozytenkonzentraten, Organisation einer
definitiven Blutungskontrolle, wiederholte Re-Evaluation.

**17. Erythrozytenkonzentrate anfordern** — *vor dem Ende des Szenarios.* Dabei
kommunizieren: vermutete Blutung, Kreislaufzustand, Dringlichkeit, benötigte
Blutprodukte, vorhandene Laborwerte.

**18. Medizinisches Notfallteam alarmieren.** In diesem Szenario **grundsätzlich**
erforderlich. Möglichst früh, und **nicht** durch diagnostische oder
therapeutische Maßnahmen verzögert.

**19. Aufgaben klar verteilen.** Eine Führungsperson schafft Struktur und
delegiert konkrete Aufgaben. Beispiel aus dem Dokument:

> Führungsperson: *"Frau Müller, bitte schließen Sie das Monitoring an und nennen Sie mir die Vitalwerte."*
> Teammitglied: *"Ich schließe das Monitoring an."*
> Teammitglied nach Durchführung: *"Monitoring angeschlossen. Blutdruck 80 zu 45, Herzfrequenz 130, Sättigung 98 Prozent."*
> Führungsperson: *"Verstanden: Blutdruck 80 zu 45."*

**20. Closed-Loop-Kommunikation verwenden.** Jede wichtige Aufgabe: Auftrag
erteilen → Auftrag bestätigen → Aufgabe durchführen → Ergebnis zurückmelden →
Ergebnis bestätigen und bewerten.

**21. Führung und Teamarbeit überprüfen.** Ist eine Führungsperson erkennbar?
Sind Rollen klar? Sind Aufgaben eindeutig verteilt? Werden Befunde laut
kommuniziert? Werden Maßnahmen kontrolliert? Werden unnötige Doppeluntersuchungen
vermieden? Werden Bedenken anderer Teammitglieder berücksichtigt? Bleiben die
Teammitglieder in ihren Rollen? Wird respektvoll und zielgerichtet kommuniziert?

**22. Bei Unsicherheit oder fehlendem Fortschritt: 10-for-10.**
*Trigger:* neue Diagnose, neues Problem, Unsicherheit, hohe Belastung, fehlende
Verbesserung, widersprüchliche Informationen, Verdacht auf Fixierungsfehler.
*Dann:* ~10 Sekunden innehalten; Hauptproblem benennen; Fakten zusammenfassen;
fehlende Informationen bestimmen; Unterstützung organisieren; nächsten
Behandlungsplan festlegen; Aufgaben delegieren; Zeitpunkt der nächsten
Re-Evaluation festlegen.

**23. Re-Evaluation durchführen.** Nach **jeder** relevanten Maßnahme erneut
prüfen: Atmung, Puls, Blutdruck, Rekapillarisierungszeit, Bewusstseinszustand,
Blutungsverlauf, Reaktion auf Infusion, Entwicklung der Vitalparameter.

- **Zustand verbessert?** → Behandlung fortsetzen und Übergabe vorbereiten.
- **Nein** → Diagnose überprüfen. Fixierungsfehler ausschließen. Therapie anpassen. Eskalationsniveau erhöhen. ABCDE wiederholen. Erneutes 10-for-10.

**24. Nicht indizierte oder falsch priorisierte Maßnahmen vermeiden.** — *siehe §3 oben.*

**25. Strukturierte Übergabe an das Notfallteam** nach **ISBAR**:

| | Inhalt |
|---|---|
| **I**dentification | Identität des Patienten, Station bzw. Zimmer, beteiligtes Team |
| **S**ituation | Akute Kreislaufinstabilität, Verdacht auf postoperative Blutung, aktueller Zustand |
| **B**ackground | Vorausgegangene Operation, relevante Vorerkrankungen, Medikamente, bisheriger Verlauf |
| **A**ssessment | ABCDE-Befunde, Vitalparameter, GCS, BGA, FAST-Befund, durchgeführte Maßnahmen, Reaktion auf die Behandlung |
| **R**ecommendation | Weitere Blutprodukte, operative Blutungskontrolle, Intensivversorgung, weitere Diagnostik und Therapie |

**26. Szenarioabschluss prüfen.** Das Szenario darf beendet werden, wenn: das
medizinische Notfallteam eingetroffen ist; eine strukturierte Übergabe erfolgt
ist; die postoperative Blutung erkannt und kommuniziert wurde; die wesentlichen
diagnostischen Maßnahmen erfolgt sind; die wesentlichen therapeutischen
Maßnahmen begonnen wurden; Blutprodukte angefordert wurden; keine kritische
Aufgabe ungeklärt geblieben ist.

### ENDE — Zielzeit: maximal etwa 35 Minuten
