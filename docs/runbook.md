# Runbook

All commands run from the repository root with `.venv` active.

## First run

```powershell
pip install -e ".[dev]"        # also registers the casefile-* commands
casefile-data-check            # docs/data.md
casefile-train                 # docs/baselines.md, artifacts/model.pkl
casefile-golden build          # only if evals/golden/cases.jsonl is missing
```

## Live console

```powershell
cd web; npm ci; npm run build; cd ..
casefile-api                   # http://127.0.0.1:8000
```

The model comes from `--model` or `CASEFILE_LLM`, for example `ollama:qwen2.5:7b` or
`anthropic:claude-haiku-5-5` (which needs `ANTHROPIC_API_KEY` and costs money).

Stop ends a run and saves nothing. Closing the page does not stop it: open the case again to
see it or stop it.

## Testing with a real model

```powershell
casefile investigate --limit 3
casefile queue
casefile show <case_id>
casefile-eval --limit 20       # docs/evaluation.md
casefile-gates --accept        # after you have read the report
casefile-gates                 # on later runs
```

A full `casefile-eval` makes roughly ten model calls per case. Time a `--limit 20` run first.

## Publishing the demo

```powershell
casefile-export                # web/public/cases.json from your recorded cases
```

Commit the file, enable Pages (source: GitHub Actions) and run the `pages` workflow.
Read the exported file before committing it: it is public.

## Final test-period score

`casefile-train --final` scores the untouched test period. Do it once, when nothing else
will change.

## When something fails

| Symptom | Check |
|---|---|
| `model backend failed` | Is Ollama running? Is the model in `ollama list`? Is the key set? |
| Cases end as `needs_human` | `casefile show <id>`: read `problems` and the trace |
| `no such table` or odd log state | `artifacts/cases.db` is the log; back it up before moving it |
| Slow first call | A local model loads into memory on first use |
