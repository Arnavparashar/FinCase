# Data check

- Transactions: 1,852,394
- Cards: 999
- Dates: 2019-01-01 00:00:18 to 2020-12-31 23:59:34
- Fraud rate: 0.521%

## Time split

| Split | Rows | Frauds | Starts |
|---|---|---|---|
| train | 1,111,436 | 6,401 | 2019-01-01 00:00:18 |
| validation | 370,479 | 1,901 | 2020-04-07 07:00:36 |
| test | 370,479 | 1,349 | 2020-08-25 01:31:59 |

## Single-feature signal (training period)

AUC 0.5 means no ordering signal. A weak single feature can still help in
combination, so treat this as a screen and not as proof.

| Feature | ROC-AUC | Reading |
|---|---|---|
| amt_vs_prior_mean | 0.807 | higher means riskier |
| count_24h | 0.568 | higher means riskier |
| spend_24h | 0.864 | higher means riskier |
| speed_kmh | 0.644 | higher means riskier |
| first_time_merchant | 0.575 | higher means riskier |
| amt | 0.834 | higher means riskier |
| km_from_home | 0.500 | weak |
| is_night | 0.808 | higher means riskier |

## Fraud rate by category (training period)

| Category | Rate |
|---|---|
| shopping_net | 1.759% |
| misc_net | 1.441% |
| grocery_pos | 1.410% |
| shopping_pos | 0.710% |
| gas_transport | 0.468% |
| misc_pos | 0.307% |
| grocery_net | 0.304% |
| travel | 0.296% |
| entertainment | 0.249% |
| personal_care | 0.235% |
| kids_pets | 0.213% |
| food_dining | 0.162% |
| home | 0.156% |
| health_fitness | 0.145% |
