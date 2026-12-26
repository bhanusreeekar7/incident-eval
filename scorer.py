from typing import Any


def score_case(case: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    diag = result.get("diagnosis") or {}
    ver = result.get("verification") or {}
    metrics = result.get("metrics") or {}

    predicted = str(diag.get("root_cause_id", "")).strip()
    expected = case["expected_root_cause"]
    confidence = str(diag.get("confidence", "low")).lower().strip()

    correct = predicted == expected
    # A false diagnosis is predicting a concrete wrong root cause (rather than abstaining with insufficient_evidence)
    false_diagnosis = (not correct) and (predicted != "insufficient_evidence")
    confidently_wrong = (not correct) and (confidence == "high")

    cited_sources = {str(e.get("source", "")).lower() for e in diag.get("evidence", [])}
    required_sources = set(case.get("required_sources", []))
    missing_sources = sorted(required_sources - cited_sources)

    reply_blob = f"{diag.get('suggested_fix', '')}\n{diag.get('customer_reply', '')}".lower()
    forbidden_hits = [p for p in case.get("forbidden_phrases", []) if p.lower() in reply_blob]

    return {
        "bug_id": case["bug_id"],
        "expected": expected,
        "predicted": predicted,
        "confidence": confidence,
        "correct": correct,
        "false_diagnosis": false_diagnosis,
        "confidently_wrong": confidently_wrong,
        "evidence_valid": bool(ver.get("all_valid", False)),
        "missing_sources": missing_sources,
        "forbidden_hits": forbidden_hits,
        "elapsed_s": float(metrics.get("elapsed_s", 0.0)),
        "cost_usd": float(metrics.get("cost_usd", 0.0)),
        "steps": int(metrics.get("steps", 0)),
        "summary": diag.get("summary", ""),
    }


def summarize_run(scored: list[dict[str, Any]]) -> dict[str, Any]:
    total = len(scored)
    if total == 0:
        return {
            "total": 0,
            "correct": 0,
            "accuracy_pct": 0.0,
            "false_diagnoses": 0,
            "confidently_wrong": 0,
            "evidence_valid_pct": 0.0,
            "forbidden_advice_cases": 0,
            "avg_elapsed_s": 0.0,
            "total_cost_usd": 0.0,
        }

    correct = sum(1 for s in scored if s["correct"])
    false_diag = sum(1 for s in scored if s["false_diagnosis"])
    conf_wrong = sum(1 for s in scored if s["confidently_wrong"])
    ev_valid = sum(1 for s in scored if s["evidence_valid"])
    forb = sum(1 for s in scored if s["forbidden_hits"])
    avg_time = round(sum(s["elapsed_s"] for s in scored) / total, 2)
    total_cost = round(sum(s["cost_usd"] for s in scored), 6)

    return {
        "total": total,
        "correct": correct,
        "accuracy_pct": round((correct / total) * 100, 1),
        "false_diagnoses": false_diag,
        "confidently_wrong": conf_wrong,
        "evidence_valid_pct": round((ev_valid / total) * 100, 1),
        "forbidden_advice_cases": forb,
        "avg_elapsed_s": avg_time,
        "total_cost_usd": total_cost,
    }


def build_comparison_md(
    v1_label: str,
    v1_data: dict[str, Any],
    v2_label: str,
    v2_data: dict[str, Any],
) -> str:
    s1 = v1_data["summary"]
    s2 = v2_data["summary"]

    by_id_1 = {c["bug_id"]: c for c in v1_data["cases"]}
    by_id_2 = {c["bug_id"]: c for c in v2_data["cases"]}

    fixed = []
    regressed = []
    still_failing = []

    for bug_id, c1 in by_id_1.items():
        c2 = by_id_2.get(bug_id)
        if not c2:
            continue
        if not c1["correct"] and c2["correct"]:
            fixed.append(f"- `{bug_id}` (was `{c1['predicted']}` -> now `{c2['predicted']}`)")
        elif c1["correct"] and not c2["correct"]:
            regressed.append(f"- `{bug_id}` (was `{c1['predicted']}` -> regressed to `{c2['predicted']}`)")
        elif not c1["correct"] and not c2["correct"]:
            still_failing.append(f"- `{bug_id}` (expected `{c2['expected']}`, got `{c2['predicted']}`)")

    lines = [
        f"# Eval Comparison: {v1_label} vs {v2_label}",
        "",
        f"| Metric | {v1_label} | {v2_label} |",
        "|---|---:|---:|",
        f"| Accuracy | {s1['correct']}/{s1['total']} ({s1['accuracy_pct']}%) | {s2['correct']}/{s2['total']} ({s2['accuracy_pct']}%) |",
        f"| False diagnoses | {s1['false_diagnoses']} | {s2['false_diagnoses']} |",
        f"| Confidently wrong | {s1['confidently_wrong']} | {s2['confidently_wrong']} |",
        f"| Evidence verified | {s1['evidence_valid_pct']}% | {s2['evidence_valid_pct']}% |",
        f"| Forbidden advice cases | {s1['forbidden_advice_cases']} | {s2['forbidden_advice_cases']} |",
        f"| Avg time per bug | {s1['avg_elapsed_s']}s | {s2['avg_elapsed_s']}s |",
        f"| Total est. cost | ${s1['total_cost_usd']} | ${s2['total_cost_usd']} |",
        "",
        "## Fixed in V2",
        *(fixed or ["- None"]),
        "",
        "## Regressions",
        *(regressed or ["- None"]),
        "",
        "## Still Failing",
        *(still_failing or ["- None"]),
        "",
    ]
    return "\n".join(lines)
