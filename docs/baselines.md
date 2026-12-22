# Baselines (validation period)

370,479 transactions, 1,901 frauds. Alert budget: 20 per day.
Intervals are 95%, from resampling whole days. The test period was not used.

| System | PR-AUC | Recall at budget | Precision at budget |
|---|---|---|---|
| Rules only | 0.316 (0.295 to 0.340) | 0.477 (0.453 to 0.505) | 0.321 |
| LightGBM | 0.964 (0.954 to 0.971) | 0.867 (0.830 to 0.904) | 0.584 |

## LightGBM minus rules (paired, same days)

- PR-AUC: +0.648 (+0.626 to +0.667)
- Recall at budget: +0.390 (+0.362 to +0.418)

Model Brier score after calibration: 0.00070. Predicting the validation fraud
rate for every row would score 0.00510.

## Recall by alert budget

| Alerts per day | Best possible | Rules only | LightGBM |
|---|---|---|---|
| 10 | 0.618 | 0.340 | 0.599 |
| 15 | 0.796 | 0.418 | 0.767 |
| 20 | 0.897 | 0.477 | 0.867 |
| 30 | 0.976 | 0.568 | 0.956 |
| 50 | 1.000 | 0.685 | 0.990 |
