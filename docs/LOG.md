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

## 2026-12-22: remaining features

The owner asked for every feature to be completed before testing, with no downloads.

- **Added:** Claude backend, similar-case tool, triage, traces and token cap, golden set (143
  cases, unreviewed), behaviour probes, quality gates, calibration and triage tables, local
  API, console (filters, SLA timers, trace, dashboard, live and demo modes), Docker files,
  secret scan and Pages workflow, architecture and runbook.
- **Features added to the model:** round amount, account age, age band. Validation PR-AUC
  went from 0.964 to 0.969. Age is a protected characteristic in real lending and fraud work;
  revisit before using anything like this on real customers.
- **Triage finding:** ranking by expected loss was no better than ranking by probability.
- **Golden set:** the first build had no legitimate "clear" cases because of a wrong filter.
  Fixed.
- **One unplanned real-model run** happened while checking the API. The note cited the wrong
  evidence ID three times. The claim checker's feedback now says where a number is.
- **CI** runs unit and contract tests with stand-in models. Real-model gates are run by hand.
- **Not verified:** the Docker files (no Docker here), the Claude backend against the real
  service, the Pages workflow.

## 2026-12-23: console redesign

- First look in a browser found three faults: the SLA timer counted from the transaction date,
  the whole page scrolled with the queue, and a case's grouped total was unexplained.
- Fixed, and laid out as an analyst screen: top bar, independent panes, summary figures,
  evidence beside the note. Checked at desktop width only.

## 2026-12-23: console rebuilt on the owner's design

- **Look:** theme taken from the owner's Headroom site, with Casefile's own logo. All colours,
  fonts and sizes are in `web/src/tokens.css`.
- **Pages:** Cases, Quality and Method. The verdict comes first, with one main action. The open
  page, case, search and filters are kept in the address.
- **Rupees:** amounts show a rupee sign without conversion. The Method page and footer say so.
  The agent trace keeps the original text.
- **Risk** reads "Over 99%" where the model rounds to 100%.
- **Tests:** `npm test` covers logic and each screen's states, with no new package. It also
  fails if the Quality page and `docs/baselines.md` disagree. CI runs it.
- **Checked in Chrome** at desktop, 768 and 360 px: no sideways scroll, text contrast of 4.5:1
  or more, search by keyboard, Back button, and failure messages using faked replies.
- **Known gaps:** the theme's own fonts are not
  bundled, so a system font shows unless they are installed. No agent evaluation has been run.

## 2026-12-23: stop button and flow testing

The owner asked for a way to stop an investigation, then for flow tests to find gaps. Tests ran
the real API and data on a scratch log, with a fake model giving good, slow, broken and hostile
replies, plus short runs on the local model.

- **Stop:** `POST /cases/{id}/stop` cuts the model connection and saves nothing. Ollama stopped
  generating at once. `GET /investigation` lets a refreshed page pick a run back up.
- **The server no longer blocks** during an investigation. One runs at a time.
- **Found and fixed:**
  - Every real note had failed its check, with true facts but the wrong citation. The prompt now
    says when to cite two sources, and a rewrite sees the rejected draft. On six validation
    cases outside the golden set, notes passing went from 0 to 5. **Correct verdicts stayed at
    4 of 6**, with two legitimate payments called fraud both times. Six cases is a debugging
    check, not an evaluation.
  - "24.4%" was rejected when the evidence said 0.244.
  - A double click saved a decision twice.
  - A missing name or comment was logged as "None". Blank names are now refused everywhere.
  - A decided case could be investigated again under the old decision. This is now refused.
  - Deciding a case with no proposed verdict counted as overriding the agent.
  - Only 200 of 1,206 cases could be reached.
  - An Ollama error reply showed as "internal error"; an unknown case crashed the command line.
- **Still open:** the check cannot see a wrong comparison ("679.63 is within 161.37"), so a note
  can pass and still be wrong. The full evaluation has not been run.
