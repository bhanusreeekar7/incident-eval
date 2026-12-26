import json
from pathlib import Path

from scorer import build_comparison_md, score_case, summarize_run


def test_cases_file_has_15_unique_bugs():
    cases = json.loads((Path(__file__).resolve().parent.parent / "cases.json").read_text(encoding="utf-8"))
    assert len(cases) == 15
    ids = [c["bug_id"] for c in cases]
    assert len(set(ids)) == 15
    for c in cases:
        assert c["expected_root_cause"]
        assert isinstance(c["required_sources"], list)


def test_score_case_correct_and_confidently_wrong():
    case = {
        "bug_id": "misleading_auth_ticket",
        "expected_root_cause": "cors_blocked",
        "required_sources": ["log"],
        "forbidden_phrases": ["expired jwt"],
    }

    wrong_result = {
        "diagnosis": {
            "root_cause_id": "expired_jwt",
            "confidence": "high",
            "summary": "The user's JWT expired.",
            "evidence": [{"source": "log", "ref": "log_0001", "detail": "403"}],
            "suggested_fix": "Fix the expired jwt flow.",
            "customer_reply": "Please refresh your expired jwt.",
        },
        "verification": {"all_valid": True},
        "metrics": {"elapsed_s": 3.2, "cost_usd": 0.001, "steps": 2},
    }
    scored_bad = score_case(case, wrong_result)
    assert scored_bad["correct"] is False
    assert scored_bad["false_diagnosis"] is True
    assert scored_bad["confidently_wrong"] is True
    assert "expired jwt" in scored_bad["forbidden_hits"]

    good_result = {
        "diagnosis": {
            "root_cause_id": "cors_blocked",
            "confidence": "high",
            "summary": "Blocked by CORS allowlist.",
            "evidence": [{"source": "log", "ref": "log_0001", "detail": "cors_origin_blocked"}],
            "suggested_fix": "Add staging origin to ALLOWED_ORIGINS.",
            "customer_reply": "This was a CORS allowlist issue, not your token.",
        },
        "verification": {"all_valid": True},
        "metrics": {"elapsed_s": 2.8, "cost_usd": 0.001, "steps": 2},
    }
    scored_good = score_case(case, good_result)
    assert scored_good["correct"] is True
    assert scored_good["false_diagnosis"] is False
    assert scored_good["confidently_wrong"] is False
    assert scored_good["forbidden_hits"] == []


def test_summary_and_comparison_detect_fixes_and_regressions():
    c1 = [
        {
            "bug_id": "a",
            "expected": "cors_blocked",
            "predicted": "expired_jwt",
            "confidence": "high",
            "correct": False,
            "false_diagnosis": True,
            "confidently_wrong": True,
            "evidence_valid": True,
            "missing_sources": [],
            "forbidden_hits": ["expired jwt"],
            "elapsed_s": 4.0,
            "cost_usd": 0.002,
            "steps": 2,
            "summary": "",
        },
        {
            "bug_id": "b",
            "expected": "slow_sql",
            "predicted": "slow_sql",
            "confidence": "high",
            "correct": True,
            "false_diagnosis": False,
            "confidently_wrong": False,
            "evidence_valid": True,
            "missing_sources": [],
            "forbidden_hits": [],
            "elapsed_s": 5.0,
            "cost_usd": 0.003,
            "steps": 3,
            "summary": "",
        },
    ]
    c2 = [
        {**c1[0], "predicted": "cors_blocked", "correct": True, "false_diagnosis": False, "confidently_wrong": False, "forbidden_hits": []},
        {**c1[1], "predicted": "api_500_none_crash", "correct": False, "false_diagnosis": True, "confidently_wrong": True},
    ]

    v1 = {"summary": summarize_run(c1), "cases": c1}
    v2 = {"summary": summarize_run(c2), "cases": c2}
    md = build_comparison_md("v1", v1, "v2", v2)
    assert "Fixed in V2" in md
    assert "`a`" in md
    assert "Regressions" in md
    assert "`b`" in md
