"""Find past resolved cases that looked like the current alert.

A "case" is an earlier transaction that at least two rules flagged, so it would have been
investigated. Plain nearest-neighbour search: the pool is small enough to scan.
"""

import numpy as np
import pandas as pd

from casefile.model.rules import rule_score

LABEL_DELAY = pd.Timedelta(days=30)


def _vectors(features: pd.DataFrame) -> np.ndarray:
    angle = 2 * np.pi * features["hour"] / 24
    return np.column_stack(
        [
            np.log1p(features["amt"]),
            np.log1p(features["amt_vs_prior_mean"].fillna(1)),
            np.log1p(features["spend_24h"]),
            np.log1p(features["count_24h"]),
            np.sin(angle),
            np.cos(angle),
        ]
    )


class CaseIndex:
    def __init__(self, history: pd.DataFrame, features: pd.DataFrame):
        flagged = rule_score(features) >= 2
        self._rows = history.loc[features.index[flagged]]
        vectors = _vectors(features[flagged])
        self._mean = vectors.mean(axis=0) if len(vectors) else 0.0
        self._scale = (
            np.where(vectors.std(axis=0) > 0, vectors.std(axis=0), 1.0) if len(vectors) else 1.0
        )
        self._vectors = (vectors - self._mean) / self._scale
        self._features = features

    def search(self, row, category: str, when: pd.Timestamp, k: int = 5) -> list[dict]:
        """Nearest resolved cases whose outcome was known at `when`."""
        known = (self._rows["ts"] < when - LABEL_DELAY).to_numpy()
        if not known.any():
            return []
        query = (_vectors(self._features.loc[[row]]) - self._mean) / self._scale
        distance = np.linalg.norm(self._vectors - query, axis=1)
        distance += np.where(self._rows["category"].to_numpy() == category, 0.0, 1.0)
        distance = np.where(known, distance, np.inf)
        nearest = np.argsort(distance, kind="stable")[: min(k, int(known.sum()))]
        return [
            {
                "amount": round(float(case["amt"]), 2),
                "category": str(case["category"]),
                "hour": int(case["ts"].hour),
                "outcome": "fraud" if case["is_fraud"] else "legitimate",
            }
            for _, case in self._rows.iloc[nearest].iterrows()
        ]
