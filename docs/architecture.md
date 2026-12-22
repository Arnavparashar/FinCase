# Architecture

```mermaid
flowchart LR
    subgraph Offline
        A[Sparkov CSVs] --> B[Time split] --> C[Point-in-time features]
        C --> D[LightGBM + isotonic]
        C --> E[Rules baseline]
    end
    D --> F[Alerts: top 20 per day] --> G[Triage in code]
    G --> H[Investigator]
    H <--> T[Read-only tools]
    H --> K[Claim check] --> R[Reviewer]
    K -- rejected --> H
    R -- objections --> H
    R --> Q[Human decision] --> S[(Append-only log)]
    H -.-> L[LLM gateway: Ollama or Claude]
    R -.-> L
    S --> W[Console and evaluation]
```

| Part | Module | Notes |
|---|---|---|
| Data | `data/`, `features.py` | A row sees only strictly earlier rows |
| Detection | `model/` | Scores rank alerts; calibrated probability is shown |
| Triage | `triage.py` | Same card within 24 hours; ordered by expected loss |
| Tools | `tools.py`, `similar.py` | Evidence with IDs; outcomes visible after 30 days |
| Agents | `agents/` | Plan, gather, decide, check, review |
| Guardrails | `agents/graph.py`, `claims.py`, `masking.py` | 3 drafts, token cap, schema, masking |
| Log | `store.py` | SQLite; updates and deletes are blocked by triggers |
| API | `api.py` | Local only |
| Console | `web/` | Live against the API, or static demo |
| Evaluation | `evals/` | Golden set, probes, gates |

## Differences from the design

| Design | Built | Why |
|---|---|---|
| Geography tool | Removed | No signal in this data (decision 0002) |
| Triage agent | Plain code | Grouping and ranking need no model (0003) |
| Postgres, vector database | SQLite, numpy | Small data, one user (0003) |
| Hosted API for the demo | Static replay | Free and repeatable (0004) |
| Pydantic schemas | JSON schema and a parser | No extra code needed |
| LangSmith tracing | Trace stored with each case | Nothing leaves the machine |

## Known limits

- Synthetic data, so scores are far higher than real fraud work would give.
- The claim check covers citations and numbers, not wording or invented facts.
- Merchant names reach the model. Delimiting reduces prompt injection; only the
  evaluation shows how often it still works.
- Thin-history golden cases are all fraud: validation has no legitimate ones.
- Golden labels come from the dataset until a person reviews them.
