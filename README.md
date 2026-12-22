# Casefile

Fraud alerts investigated by LLM agents, approved by a human, and measured against simple
baselines. Design: `docs/design.md`.

**Status:** the features are built and unit-tested. Testing with a real model, reviewing the
golden labels and publishing the demo are still to do.

## Results so far

Validation period, 20 alerts a day ([details](docs/baselines.md)):

| System | PR-AUC | Frauds caught | Alerts that were fraud |
|---|---|---|---|
| Rules | 0.316 | 47.7% | 32.1% |
| LightGBM | 0.969 | 87.4% | 58.9% |

The data is synthetic. No agent results are reported yet.

## Flow

```mermaid
flowchart LR
    A[Raw CSVs] --> B[Load and split by time]
    B --> C[Data check]
    B --> D[Point-in-time features]
    D --> E[Rules baseline]
    D --> F[LightGBM + calibration]
    E --> G[Validation report]
    F --> G
    F --> H[Alerts]
    H --> I[Read-only tools]
    I --> J[Investigator agent]
    J --> K[Claim check]
    K -- rejected --> J
    K --> R[Reviewer agent]
    R -- objections --> J
    R --> L[Human approval]
    L --> M[(Audit log)]
```

| Step | Command | Output |
|---|---|---|
| Check the data | `casefile-data-check` | `docs/data.md` |
| Train, compare, calibrate | `casefile-train` | `docs/baselines.md` |
| Evidence for one alert | `casefile-case` | score, drivers, evidence |
| Investigate and decide | `casefile investigate`, `queue`, `show`, `decide` | audit log |
| Console | `casefile-api` | http://127.0.0.1:8000 |
| Evaluate and gate | `casefile-golden`, `casefile-eval`, `casefile-gates` | `docs/evaluation.md` |

## Setup (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
ruff check .
```

Download the Kaggle dataset `kartik2112/fraud-detection` into `data/raw/` (never committed).
The test period is kept for final reporting only. Full instructions: [runbook](docs/runbook.md).

## Documents

- [Architecture](docs/architecture.md), and how it differs from the [design](docs/design.md)
- [Decisions](docs/decisions/) and [build log](docs/LOG.md)
- [Similar projects](docs/research.md)
