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
from casefile.similar import CaseIndex
from casefile.tools import Evidence, Toolbox

ALERT_BUDGET = 20


@dataclass
class Workspace:
    history: pd.DataFrame  # train and validation; the test period stays out of reach
    scored: pd.DataFrame  # every validation transaction with its scores
    cases: pd.DataFrame  # the ones inside the daily alert budget
    model: FraudModel
    matrix: pd.DataFrame
    index: CaseIndex

    def toolbox(self, trans_num: str) -> Toolbox:
        return Toolbox(self.history, trans_num, self.index)

    def row_of(self, trans_num: str):
        found = self.scored.index[self.scored["trans_num"] == trans_num]
        if not len(found):
            raise KeyError(f"{trans_num} is not in the validation period")
        return found[0]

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


def load_workspace(raw: Path = Path("data/raw"), model_path: str = "artifacts/model.pkl"):
    train, validation, _ = time_split(load_transactions(sorted(raw.glob("*.csv"))))
    history = pd.concat([train, validation])
    features = build_features(history)
    # Only load a model file that casefile-train made on this machine.
    with open(model_path, "rb") as handle:
        model = pickle.load(handle)
    matrix = model.matrix(features.loc[validation.index], validation["category"])
    score = model.raw_score(matrix)
    scored = validation.assign(
        probability=model.probability(matrix),
        rules=rule_score(features.loc[validation.index]),
        score=score,
    )
    flagged = scored[alerts(score, validation["ts"], ALERT_BUDGET)]
    return Workspace(history, scored, flagged, model, matrix, CaseIndex(history, features))
