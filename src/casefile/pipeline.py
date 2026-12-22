"""Shared setup: the validation period, the trained model and its alerts."""

import pickle
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from casefile.data.load import load_transactions, time_split
from casefile.features import build_features
from casefile.model.metrics import alerts
from casefile.model.rules import rule_score
from casefile.model.train import FraudModel
from casefile.tools import Evidence

ALERT_BUDGET = 20


@dataclass
class Workspace:
    history: pd.DataFrame  # train and validation; the test period stays out of reach
    cases: pd.DataFrame  # validation alerts with their scores
    model: FraudModel
    matrix: pd.DataFrame

    def explanation(self, row) -> Evidence:
        one = self.matrix.loc[[row]]
        return Evidence(
            "M1",
            "model_explanation",
            {
                "fraud_probability": round(float(self.model.probability(one)[0]), 4),
                "top_drivers_log_odds": {k: round(v, 3) for k, v in self.model.drivers(one)},
            },
        )


def load_workspace(raw: Path = Path("data/raw")) -> Workspace:
    train, validation, _ = time_split(load_transactions(sorted(raw.glob("*.csv"))))
    history = pd.concat([train, validation])
    features = build_features(history).loc[validation.index]
    # Only load a model file that casefile-train made on this machine.
    with open("artifacts/model.pkl", "rb") as handle:
        model = pickle.load(handle)
    matrix = model.matrix(features, validation["category"])
    score = model.raw_score(matrix)
    flagged = alerts(score, validation["ts"], ALERT_BUDGET)
    cases = validation.assign(
        probability=model.probability(matrix), rules=rule_score(features), score=score
    )[flagged]
    return Workspace(history, cases, model, matrix)
