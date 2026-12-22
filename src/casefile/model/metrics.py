"""Scoring under a daily alert budget, with intervals resampled by whole days."""

from collections.abc import Callable

import numpy as np
import pandas as pd

from casefile.model.stats import average_precision


def alerts(score: np.ndarray, ts: pd.Series, budget: int) -> np.ndarray:
    """Boolean mask of the `budget` highest-scoring transactions on each day."""
    frame = pd.DataFrame({"day": ts.dt.normalize().to_numpy(), "score": score})
    top = frame.sort_values("score", ascending=False, kind="stable").groupby("day").head(budget)
    mask = np.zeros(len(frame), dtype=bool)
    mask[top.index.to_numpy()] = True
    return mask


def recall_precision(flagged: np.ndarray, label: np.ndarray) -> tuple[float, float]:
    caught = int((flagged & (label == 1)).sum())
    return caught / max(int((label == 1).sum()), 1), caught / max(int(flagged.sum()), 1)


def day_bootstrap(
    metric: Callable[[np.ndarray], float],
    ts: pd.Series,
    rounds: int = 200,
    seed: int = 0,
) -> tuple[float, float]:
    """95% interval of `metric(row_positions)` over resampled days."""
    days = ts.dt.normalize().to_numpy()
    groups = list(pd.Series(np.arange(len(days))).groupby(days).indices.values())
    rng = np.random.default_rng(seed)
    values = [
        metric(np.concatenate([groups[i] for i in rng.integers(0, len(groups), len(groups))]))
        for _ in range(rounds)
    ]
    low, high = np.percentile(values, [2.5, 97.5])
    return float(low), float(high)


def evaluate(score: np.ndarray, label: np.ndarray, ts: pd.Series, budget: int) -> dict:
    flagged = alerts(score, ts, budget)
    recall, precision = recall_precision(flagged, label)
    return {
        "pr_auc": average_precision(label, score),
        "pr_auc_ci": day_bootstrap(lambda i: average_precision(label[i], score[i]), ts),
        "recall": recall,
        "recall_ci": day_bootstrap(lambda i: recall_precision(flagged[i], label[i])[0], ts),
        "precision": precision,
    }


def paired_difference(
    first: np.ndarray, second: np.ndarray, label: np.ndarray, ts: pd.Series, budget: int
) -> dict:
    """How much more `first` achieves than `second`, on the same resampled days."""
    a, b = alerts(first, ts, budget), alerts(second, ts, budget)

    def pr_auc(i):
        return average_precision(label[i], first[i]) - average_precision(label[i], second[i])

    def recall(i):
        return recall_precision(a[i], label[i])[0] - recall_precision(b[i], label[i])[0]

    every = np.arange(len(label))
    return {
        "pr_auc": pr_auc(every),
        "pr_auc_ci": day_bootstrap(pr_auc, ts),
        "recall": recall(every),
        "recall_ci": day_bootstrap(recall, ts),
    }


def best_possible_recall(label: np.ndarray, ts: pd.Series, budget: int) -> float:
    """Recall of a perfect ranker: days with more frauds than the budget cap it."""
    return recall_precision(alerts(label, ts, budget), label)[0]
