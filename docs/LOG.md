# Build log

What changed and what was decided, newest last. Major design choices also get a record in
`decisions/`.

## 2026-12-22: setup, research, data check (summary of earlier work)

- Project scaffold, loader, time split, first features, tests, CI file, agent instruction files.
- Research notes in `research.md`.
- Data check run on 1,852,394 transactions (`data.md`): spend, amount and time of day carry
  signal; home-to-merchant distance carries none.

## 2026-12-22: baselines and agent foundations

The owner delegated the decisions for this run.

- **Accepted 0002:** geography tool and location features removed.
- **New dependency:** `lightgbm`. `scikit-learn` was tried, but Windows Application Control
  blocked one of its DLLs, so the three statistics needed are written in `model/stats.py`.
- **No class weighting** (the design proposed it). Calibrated probabilities are the goal, and
  heavy weighting distorts them.
- **Calibration data:** the last 15% of the training period. Validation stays clean for scoring.
- **Alert budget:** 20 per day (validation has roughly 13 frauds a day). The design's 200 was
  an example and would cover nearly everything.
- **Intervals:** bootstrap over whole days, because fraud comes in bursts.
- **Merchant history tool:** a fraud outcome counts only 30 days after the transaction, to
  mimic late chargebacks. The 30 days is an assumption, not from the data.
- **Left out for now:** similar-case search, customer age band.
- **Results** (`baselines.md`): LightGBM PR-AUC 0.964 against 0.316 for the hand-written
  rules on validation. The rules were not tuned, so the gap overstates what a well-kept
  rule set would concede.
- **Added** `casefile-case`, which shows the evidence for one alert.
- **Repository:** the owner asked for commits and pushes to
  `github.com/Arnavparashar/FinCase`. The design doc was copied to `design.md` so links work.

## 2026-12-22: agents, approval and evaluation

- **LangGraph** graph: plan, gather, decide, claim check, review; at most 3 drafts, then the
  case goes to a human.
- **Local model:** Ollama with `qwen2.5:7b`, chosen to fit a 6 GB GPU. No data leaves the
  machine.
- **Audit log:** SQLite, append-only by trigger. An override is a new event.
- **Evaluation:** random sample of validation alerts. The rules verdict is "two or more rules
  fired", fixed before the first run. Unusable model output counts as wrong.
- **Git history** rebuilt as logical commits for the new `FinCase` repository.
