# Baselines (validation period)

370,479 transactions, 1,901 frauds. Alert budget: 20 per day.
Intervals are 95%, from resampling whole days. The test period was not used.

| System | PR-AUC | Recall at budget | Precision at budget |
|---|---|---|---|
| Rules only | 0.316 (0.295 to 0.340) | 0.477 (0.453 to 0.505) | 0.321 |
| LightGBM | 0.969 (0.961 to 0.977) | 0.874 (0.836 to 0.916) | 0.589 |

## LightGBM minus rules (paired, same days)

- PR-AUC: +0.653 (+0.631 to +0.672)
- Recall at budget: +0.397 (+0.367 to +0.425)

Model Brier score after calibration: 0.00063. Predicting the validation fraud
rate for every row would score 0.00510.

## Recall by alert budget

| Alerts per day | Best possible | Rules only | LightGBM |
|---|---|---|---|
| 10 | 0.618 | 0.340 | 0.605 |
| 15 | 0.796 | 0.418 | 0.769 |
| 20 | 0.897 | 0.477 | 0.874 |
| 30 | 0.976 | 0.568 | 0.960 |
| 50 | 1.000 | 0.685 | 0.992 |

## Calibration

| Predicted band | Rows | Mean predicted | Observed |
|---|---|---|---|
| 0.00 to 0.01 | 366,658 | 0.000 | 0.000 |
| 0.01 to 0.10 | 1,503 | 0.035 | 0.031 |
| 0.10 to 0.30 | 431 | 0.140 | 0.167 |
| 0.30 to 0.50 | 20 | 0.416 | 0.800 |
| 0.50 to 0.70 | 162 | 0.574 | 0.586 |
| 0.70 to 0.90 | 67 | 0.803 | 0.672 |
| 0.90 to 1.00 | 1,638 | 0.988 | 0.974 |

## Triage ranking

Share of alerted fraud money in the first N cases per day.

| Cases per day | By expected loss | By probability |
|---|---|---|
| 3 | 0.927 | 0.930 |
| 5 | 0.997 | 0.997 |
| 10 | 1.000 | 1.000 |
