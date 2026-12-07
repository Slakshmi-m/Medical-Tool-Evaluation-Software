"""Compare the tool's verdicts with Dr. Adams' annotations, line by line.

This is the validation harness behind the evaluation section of the report
(report/sections/06_evaluation.tex). For every comment in
data/clean_logs/annotations.csv it looks up the tool's output on the same log
line and prints the outcome table, the agreement metrics and the timing
findings on lines without a comment.

    python tools/validation/compare_annotations.py

Protocol (as described in the report):

- A comment is "critical" if it contains one of CRITICAL_KEYWORDS, otherwise
  "non-critical". This is a rough keyword split, not a clinical judgement.
- The tool's output on the commented line falls into one of five categories:
  flagged (any finding, including "korrekt" with a note), korrekt, no verdict
  (Stop lines and the NPC's execution line of an order), not evaluated
  (unmapped action), or no line (the comment is not on an action line, e.g.
  on the header or the Vital Log).
- TP = critical + flagged, FN = critical + korrekt, FP = non-critical +
  flagged, TN = non-critical + korrekt.
- A missed critical comment is a near miss if the tool flagged the same
  action on another line within NEAR_MISS_WINDOW_S seconds.
"""

import csv
import math
import re
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from app.controllers.evaluation_controller import _run_upload_pipeline  # noqa: E402
from app.services.txt_ingest import extract_text  # noqa: E402

CLEAN_LOGS = REPO / "data" / "clean_logs"
CRITICAL_KEYWORDS = (
    "falsch",
    "besser",
    "hätte",
    "sollte",
    "früher",
    "nicht notwendig",
    "nachrangig",
    "später",
    "erst nach",
)
NEAR_MISS_WINDOW_S = 60
CATEGORIES = ("flagged", "korrekt", "no verdict", "not evaluated", "no line")
CATEGORY_OF_ROW = {
    "flagged": "flagged",
    "korrekt": "korrekt",
    "none": "no verdict",
    "not_evaluated": "not evaluated",
}
# Scenario expected for each file, from the scenario name in the file name
EXPECTED_SCENARIO = {
    "Gesund": "healthy_l1",
    "Hypoglykämie": "hypoglycemia_l1",
    "Lungenembolie": "pe_l2",
    "Mediainfarkt": "stroke_l2",
    "Myokardinfarkt": "myocardial_infarction_l2",
    "Blutung": "hemorrhage_l3",
}
LOG_LINE_RE = re.compile(r"^\d+:\d\d:\d\d \| (\d+):(\d\d) \| ([^|]*) \| ([^|]*) \| ([^|]*) \|")


def is_critical(comment: str) -> bool:
    text = comment.lower()
    return any(keyword in text for keyword in CRITICAL_KEYWORDS)


def find_row(log_line: str, annotated_log: list[dict]) -> dict | None:
    """The annotated-log row of a commented line: same elapsed time, actor,
    raw action and status. None if the line is not an action line."""
    m = LOG_LINE_RE.match(log_line)
    if not m:
        return None
    time_s = int(m[1]) * 60 + int(m[2])
    actor, action_raw, status = m[3].strip(), m[4].strip(), m[5].strip().lower()
    for row in annotated_log:
        if (
            row.get("time_s") == time_s
            and row.get("actor") == actor
            and row.get("action_raw") == action_raw
            and row.get("status") == status
        ):
            return row
    return None


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def cohen_kappa(tp: int, fn: int, fp: int, tn: int) -> float:
    n = tp + fn + fp + tn
    observed = (tp + tn) / n
    expected = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / (n * n)
    return (observed - expected) / (1 - expected)


def evaluate_session(name: str) -> dict:
    raw = extract_text((CLEAN_LOGS / f"{name}_clean.txt").read_bytes())
    response, status = _run_upload_pipeline(raw, None)
    if status != 200:
        raise RuntimeError(f"{name}: {response.get('error')}")
    return response


def main() -> None:
    with open(CLEAN_LOGS / "annotations.csv", encoding="utf-8-sig") as f:
        comments = list(csv.DictReader(f, delimiter=";"))
    sessions = sorted({c["file"] for c in comments})

    outcome: Counter = Counter()
    near_misses = 0
    print(f"{'Session':<45} {'scenario':<26} {'ok':<3} {'unmapped':>8} {'score':>6}")
    for name in sessions:
        response = evaluate_session(name)
        log = response["annotated_log"]
        expected = next(v for k, v in EXPECTED_SCENARIO.items() if k in name)
        print(
            f"{name:<45} {response['scenario_id_used']:<26} "
            f"{'yes' if response['scenario_id_used'] == expected else 'NO':<3} "
            f"{len(response['unmapped_actions']):>8} {response['overall_score']:>6}"
        )
        flagged_rows = [r for r in log if r.get("category") == "flagged"]
        for c in (c for c in comments if c["file"] == name):
            critical = is_critical(c["comment_de"])
            row = find_row(c["log_line"], log)
            category = CATEGORY_OF_ROW[row["category"]] if row else "no line"
            outcome[(critical, category)] += 1
            if critical and category != "flagged" and row is not None:
                if any(
                    r is not row
                    and r["action"] == row["action"]
                    and abs(r["time_s"] - row["time_s"]) <= NEAR_MISS_WINDOW_S
                    for r in flagged_rows
                ):
                    near_misses += 1

    print("\nTool output on the annotated lines (Table 1)")
    print(f"{'Clinician':<14}" + "".join(f"{c:>15}" for c in CATEGORIES) + f"{'total':>8}")
    for critical, label in ((True, "critical"), (False, "non-critical")):
        counts = [outcome[(critical, c)] for c in CATEGORIES]
        print(f"{label:<14}" + "".join(f"{n:>15}" for n in counts) + f"{sum(counts):>8}")

    tp, fn = outcome[(True, "flagged")], outcome[(True, "korrekt")]
    fp, tn = outcome[(False, "flagged")], outcome[(False, "korrekt")]
    n_critical = sum(outcome[(True, c)] for c in CATEGORIES)
    n = tp + fn + fp + tn

    def line(label: str, num: int, den: int, ci: bool = True) -> None:
        low, high = wilson(num, den)
        interval = f"{low:.2f}-{high:.2f}" if ci else "-"
        print(f"{label:<38} {num:>3}/{den:<4} {num / den:>5.2f}   {interval}")

    print("\nAgreement (Table 2)")
    line("Recall, all critical comments", tp, n_critical)
    line(f"Recall incl. near misses (<= {NEAR_MISS_WINDOW_S} s)", tp + near_misses, n_critical)
    line("Recall, lines with a verdict", tp, tp + fn)
    line("Precision, annotated lines", tp, tp + fp)
    line("Specificity, annotated lines", tn, tn + fp)
    line("Agreement, lines with a verdict", tp + tn, n, ci=False)
    line("Baseline 'all korrekt', agreement", fp + tn, n, ci=False)
    print(f"{'Cohen kappa':<38} n={n:<7} {cohen_kappa(tp, fn, fp, tn):>5.2f}")
    print(f"Near misses: {near_misses}")

    print("\nLate reactions to vital signs (per action line)")
    for name in sessions:
        response = evaluate_session(name)
        commented = {
            c["log_line"]
            for c in comments
            if c["file"] == name and LOG_LINE_RE.match(c["log_line"])
        }
        lines: dict = {}
        for finding in response["findings"]:
            if finding["msg"] in ("vital_treated_late", "vital_not_treated"):
                lines.setdefault((finding["time_s"], finding["action"]), []).append(finding)
        for (time_s, action), found in sorted(lines.items(), key=lambda x: x[0][0] or 0):
            row_comments = [
                c["comment_de"]
                for c in comments
                if c["file"] == name
                and c["log_line"] in commented
                and (m := LOG_LINE_RE.match(c["log_line"]))
                and int(m[1]) * 60 + int(m[2]) == time_s
            ]
            vitals = ", ".join(f["params"]["vital"] for f in found)
            delay = found[0]["params"].get("delay_s", "-")
            comment = row_comments[0][:50] if row_comments else "(no comment)"
            print(
                f"  {name[17:47]:<30} {time_s // 60}:{time_s % 60:02d} {action:<10} {vitals:<9} "
                f"delay {delay!s:>4} s  {comment}"
            )


if __name__ == "__main__":
    main()
