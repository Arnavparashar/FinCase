"""The few statistics we need, in numpy.

scikit-learn is not used: a Windows Application Control policy blocked one of its DLLs.
"""

import numpy as np


def average_precision(label: np.ndarray, score: np.ndarray) -> float:
    """Sum of precision times recall gained, one step per distinct score."""
    order = np.argsort(-score, kind="stable")
    label, score = label[order], score[order]
    ends = np.append(np.flatnonzero(np.diff(score)), len(score) - 1)
    caught = np.cumsum(label)[ends]
    if caught[-1] == 0:
        return float("nan")
    precision = caught / (ends + 1)
    return float(np.sum(np.diff(caught, prepend=0) / caught[-1] * precision))


def brier(label: np.ndarray, probability: np.ndarray) -> float:
    return float(np.mean((probability - label) ** 2))


class Isotonic:
    """Non-decreasing map from score to probability (pool adjacent violators)."""

    def fit(self, score: np.ndarray, label: np.ndarray) -> "Isotonic":
        values, inverse, counts = np.unique(score, return_inverse=True, return_counts=True)
        sums = np.bincount(inverse, weights=label)
        blocks: list[list[float]] = []  # [label sum, row count, distinct scores]
        for total, count in zip(sums, counts, strict=True):
            blocks.append([total, count, 1])
            while len(blocks) > 1 and blocks[-2][0] * blocks[-1][1] >= (
                blocks[-1][0] * blocks[-2][1]
            ):
                total, count, width = blocks.pop()
                blocks[-1][0] += total
                blocks[-1][1] += count
                blocks[-1][2] += width
        self.x = values
        self.y = np.repeat([b[0] / b[1] for b in blocks], [b[2] for b in blocks])
        return self

    def predict(self, score: np.ndarray) -> np.ndarray:
        """Interpolates between fitted scores and clips outside their range."""
        return np.interp(score, self.x, self.y)
