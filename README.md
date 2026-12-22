# Casefile

Fraud alerts investigated by LLM agents, approved by a human, and measured against simple
baselines. Design: `docs/design.md`.

**Status:** data check, baselines and investigation tools are built. The agents are not.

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
    I --> J["Investigator agent (not built)"]
    J --> K[Claim check]
    K --> L["Human approval (not built)"]
```

| Step | Command or module | Output |
|---|---|---|
| 1. Check the data | `casefile-data-check` | `docs/data.md` |
| 2. Train and compare baselines | `casefile-train` | `docs/baselines.md`, `artifacts/model.pkl` |
| 3. Gather evidence for one alert | `casefile-case` | score, drivers and evidence with IDs |
| 4. Check a case note | `casefile.claims.check` | list of problems |

## Setup (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest
ruff check .
```

## Data

Download the Kaggle dataset `kartik2112/fraud-detection` and put `fraudTrain.csv` and
`fraudTest.csv` in `data/raw/`. Nothing under `data/` is committed.

The test period is kept for final reporting only.

## Records

- `docs/LOG.md`: what changed and why
- `docs/decisions/`: major design choices
- `docs/research.md`: similar projects
