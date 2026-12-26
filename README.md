# incident-eval

Evaluation harness for [incident-investigator](https://github.com/bhanusreeekar7/incident-investigator).

Runs the troubleshooting agent across all 15 injected bugs and scores it deterministically on root-cause accuracy, false diagnoses, confidently wrong guesses, evidence validity, latency, and estimated token cost.

## Why I built this

Checking an agent on one or two examples makes it look much better than it actually is. This repo replays all 15 bugs against two prompt versions (`prompts/v1_basic.txt` and `prompts/v2_improved.txt`) so I can see where the agent guesses wrong, check for regressions after prompt edits, and track cost and speed.

## Files

- `cases.json` — ground truth for all 15 bugs (expected root cause, required evidence sources, and bad advice to avoid)
- `prompts/v1_basic.txt` — simple baseline instructions
- `prompts/v2_improved.txt` — updated instructions with stricter verification and escalation rules
- `scorer.py` — plain Python scoring and comparison table generator (no LLM-as-judge)
- `run_eval.py` — triggers each bug in `incident-investigator`, runs the agent, and saves results to `results/`
- `confidently_wrong.md` — notes on the three failure patterns used to refine V1 into V2

## Setup

Clone both repos side by side:

```bash
git clone https://github.com/bhanusreeekar7/incident-investigator.git
git clone https://github.com/bhanusreeekar7/incident-eval.git
cd incident-eval
pip install -r requirements.txt
```

Make sure `../incident-investigator/.env` has your `LLM_API_KEY` configured (or pass `--investigator-path`).

## Usage

Run baseline (V1):
```bash
python run_eval.py --prompt prompts/v1_basic.txt --out results/v1.json
```

Run improved prompt (V2):
```bash
python run_eval.py --prompt prompts/v2_improved.txt --out results/v2.json
```

Compare both runs:
```bash
python run_eval.py --compare results/v1.json results/v2.json --out results/comparison.md
```

Re-run just a few failing cases while editing a prompt:
```bash
python run_eval.py --prompt prompts/v2_improved.txt --bugs misleading_auth_ticket insufficient_evidence stale_cache
```

Run unit tests for the scorer:
```bash
pytest -q
```
