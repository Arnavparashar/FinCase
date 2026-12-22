# 0002: Drop the geography tool

**Status:** accepted

**Context.** The data check (`docs/data.md`, training period) gives home-to-merchant distance
an ROC-AUC of 0.500. Distance from the previous transaction gives 0.498. Travel speed gives
0.644, but that comes from the time between transactions (0.351, shorter gaps being
riskier), not from where they happened.

**Decision.** Remove `check_geo` and the travel-speed and distance features. Keep the time
since the previous transaction, and have the velocity tool report it. Add time of day to the
customer profile tool.

**Consequences.** Agents cannot reason about location, which real investigators would.
Testing that needs another dataset or hand-written scenarios.
