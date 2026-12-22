"""Rules-only baseline: what a team could do without a model.

Thresholds are round numbers chosen after looking at training-period signal only.
Do not tune them on validation or test.
"""

import numpy as np
import pandas as pd


def rule_score(features: pd.DataFrame) -> np.ndarray:
    """Number of rules fired; larger amounts break ties."""
    fired = (
        (features["amt_vs_prior_mean"] > 3).astype(int)
        + (features["spend_24h"] + features["amt"] > 1000).astype(int)
        + ((features["is_night"] == 1) & (features["amt"] > 100)).astype(int)
        + (features["amt"] > 500).astype(int)
    )
    return (fired + features["amt"] / (features["amt"] + 1000)).to_numpy()
