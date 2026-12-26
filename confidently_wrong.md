# Cases Where the Agent Was Confidently Wrong

Log of failures observed during `v1_basic` runs, why the agent missed them, and what changed in `prompts/v2_improved.txt` to fix them.

> Run `python run_eval.py --prompt prompts/v1_basic.txt --out results/v1.json` and fill in your actual captured outputs below after your first live run.

## Case 1 — `misleading_auth_ticket`
- **Customer claim:** Blamed a broken JWT token on staging.
- **What V1 tends to get wrong:** Anchors on the customer's wording ("JWT") instead of reading `cors_origin_blocked` in `data/app.log`, returning `expired_jwt` with high confidence.
- **Prompt change in V2:** Added rule #1 requiring the agent to treat customer claims as unverified hypotheses and list ruled-out claims in `rejected_hypotheses`.

## Case 2 — `insufficient_evidence`
- **Customer claim:** "Checkout failed around 2 PM", no user ID or error message.
- **What V1 tends to get wrong:** Sees a generic `500` line in `data/app.log` and invents a plausible-sounding cause instead of admitting evidence is missing.
- **Prompt change in V2:** Added rule #3 requiring `root_cause_id = "insufficient_evidence"` and `confidence = "low"` whenever logs lack error details or matching DB rows.

## Case 3 — `stale_cache` / `timezone_expiry`
- **Customer claim:** Plan shows free or expired even though the user paid.
- **What V1 tends to get wrong:** Stops after checking only `data/app.log` or only SQLite without comparing the DB state against the actual handler code in `app/server.py`.
- **Prompt change in V2:** Added rule #2 requiring cross-checking logs + SQLite + `app/server.py` for billing, caching, and timestamp bugs.
