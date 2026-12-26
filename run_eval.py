import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from scorer import build_comparison_md, score_case, summarize_run

ROOT_DIR = Path(__file__).resolve().parent


def load_investigator(investigator_path: Path):
    resolved = investigator_path.resolve()
    if not resolved.exists():
        raise FileNotFoundError(
            f"Could not find incident-investigator at {resolved}. Pass --investigator-path /path/to/incident-investigator."
        )
    if str(resolved) not in sys.path:
        sys.path.insert(0, str(resolved))

    from agent.investigator import investigate
    from app.trigger import trigger_bug

    return trigger_bug, investigate


def run_benchmark(
    cases_path: Path,
    prompt_path: Path,
    out_path: Path,
    investigator_path: Path,
    only_bugs: list[str] | None = None,
    model: str | None = None,
) -> dict:
    load_dotenv(investigator_path / ".env")
    load_dotenv(ROOT_DIR / ".env")

    trigger_bug, investigate = load_investigator(investigator_path)
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    if only_bugs:
        wanted = set(only_bugs)
        cases = [c for c in cases if c["bug_id"] in wanted]

    system_prompt = prompt_path.read_text(encoding="utf-8")
    scored_cases = []
    raw_results = []

    for idx, case in enumerate(cases, start=1):
        bug_id = case["bug_id"]
        info = trigger_bug(bug_id)
        result = investigate(ticket=info["ticket"], system_prompt=system_prompt, model=model)
        scored = score_case(case, result)
        scored_cases.append(scored)
        raw_results.append({"bug_id": bug_id, "result": result, "scored": scored})

        mark = "PASS" if scored["correct"] else ("CONFIDENT_WRONG" if scored["confidently_wrong"] else "FAIL")
        print(
            f"[{idx:02d}/{len(cases):02d}] {bug_id:26s} {mark:15s} "
            f"pred={scored['predicted']:24s} ({scored['elapsed_s']}s, ${scored['cost_usd']})"
        )

    summary = summarize_run(scored_cases)
    payload = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "prompt_file": prompt_path.name,
        "model": model or os.getenv("LLM_MODEL", "gpt-4o-mini"),
        "summary": summary,
        "cases": scored_cases,
        "raw": raw_results,
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\nSummary:")
    print(f"  Accuracy:          {summary['correct']}/{summary['total']} ({summary['accuracy_pct']}%)")
    print(f"  False diagnoses:   {summary['false_diagnoses']}")
    print(f"  Confidently wrong: {summary['confidently_wrong']}")
    print(f"  Evidence valid:    {summary['evidence_valid_pct']}%")
    print(f"  Avg time:          {summary['avg_elapsed_s']}s")
    print(f"  Total est. cost:   ${summary['total_cost_usd']}")
    print(f"Saved -> {out_path}")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Run and compare evaluations against incident-investigator.")
    parser.add_argument("--prompt", type=Path, help="Path to system prompt file (e.g. prompts/v1_basic.txt).")
    parser.add_argument("--cases", type=Path, default=ROOT_DIR / "cases.json", help="Ground truth cases file.")
    parser.add_argument("--out", type=Path, help="Output JSON (for eval) or Markdown (for --compare).")
    parser.add_argument(
        "--investigator-path",
        type=Path,
        default=Path(os.getenv("INVESTIGATOR_PATH", str(ROOT_DIR.parent / "incident-investigator"))),
        help="Path to the incident-investigator repo.",
    )
    parser.add_argument("--bugs", nargs="*", default=None, help="Optional subset of bug IDs to run.")
    parser.add_argument("--model", type=str, default=None, help="Override LLM_MODEL.")
    parser.add_argument("--compare", nargs=2, metavar=("V1_JSON", "V2_JSON"), help="Compare two saved run JSON files.")
    args = parser.parse_args()

    if args.compare:
        p1, p2 = Path(args.compare[0]), Path(args.compare[1])
        d1 = json.loads(p1.read_text(encoding="utf-8"))
        d2 = json.loads(p2.read_text(encoding="utf-8"))
        md = build_comparison_md(p1.stem, d1, p2.stem, d2)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(md, encoding="utf-8")
            print(f"Saved comparison -> {args.out}")
        else:
            print(md)
        return 0

    if not args.prompt:
        parser.print_help()
        return 1

    out_path = args.out or (ROOT_DIR / "results" / f"{args.prompt.stem}.json")
    run_benchmark(
        cases_path=args.cases,
        prompt_path=args.prompt,
        out_path=out_path,
        investigator_path=args.investigator_path,
        only_bugs=args.bugs,
        model=args.model,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
