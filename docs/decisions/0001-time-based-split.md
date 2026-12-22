# 0001: Split by time, never at random

**Status:** accepted

**Context.** Fraud arrives in bursts on one card. A random split puts parts of the same
burst in both training and test, and lets the model learn from the future.

**Decision.** Train on the earliest 60% of rows, validate on the next 20%, test on the
last 20%, with boundaries between timestamps. The Kaggle train and test files are
combined first. Features use only strictly earlier transactions.

**Consequences.** Scores will likely be lower than random-split results, and are closer to
what a deployed model would see. Fraud labels are still assumed known immediately; real
chargebacks arrive late, so any tool that uses past outcomes must account for that.
