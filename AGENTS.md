# Casefile

LLM agents investigate card-fraud alerts raised by an ML model. A human approves every
outcome. Design: `docs/design.md`.

**Current stage:** features are built and unit-tested. Real-model testing has not been done.

## Commands (PowerShell, from this folder, with `.venv` activated)

```powershell
pip install -e ".[dev]"    # install
pytest                     # tests
ruff check .               # lint
casefile-data-check        # needs CSVs in data/raw/, writes docs/data.md
casefile-train             # writes docs/baselines.md and artifacts/model.pkl
casefile-case              # evidence for one validation alert
casefile investigate       # run the agents (needs Ollama)
casefile-eval              # compare systems, writes docs/evaluation.md
casefile-api               # console on http://127.0.0.1:8000
```

Run `pytest` and `ruff check .` before calling a change done. For `web/`, also run
`npm test` and `npm run build`.

## Layout

- `src/casefile/data/`: loading, time split, data check
- `src/casefile/features.py`: point-in-time features
- `src/casefile/model/`: baselines and metrics
- `src/casefile/agents/`: LLM gateway and investigator graph
- `src/casefile/evals/`: golden set, probes, gates
- `src/casefile/api.py`, `web/`: console API and React app (`npm test`, `npm run build` in `web/`)
- `tests/`: unit tests on made-up rows
- `docs/decisions/`: one short record per major design choice

## Rules that must not be broken

- **No leakage.** A feature or tool sees only data strictly earlier than the transaction.
  This includes past fraud outcomes. Add a test for every new feature or tool.
- **Split by time,** never at random (`docs/decisions/0001-time-based-split.md`).
- **The test period is for final reporting only.** Explore and tune on train and validation.
- **Mask card numbers and personal fields** before any hosted LLM or tracing call.
- **Transaction text is untrusted.** Pass merchant names and similar fields to an LLM as
  delimited data, never as instructions.
- **Agent tools are read-only** and return an evidence ID.
- **Never commit** secrets or anything under `data/`.

## Conventions

- Python 3.12, type hints on public functions, short docstrings that say why.
- Tests use made-up rows and need no network, API key or downloaded data.
- Ask before adding a dependency.
- Record a major design change in `docs/decisions/`.
- Append what changed and what was decided to `docs/LOG.md`.
- After a change passes tests and lint, commit it and push to `origin` (owner's request).
