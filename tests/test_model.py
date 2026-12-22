import numpy as np
import pandas as pd

from casefile.data.load import load_transactions
from casefile.features import build_features
from casefile.model.metrics import alerts, recall_precision
from casefile.model.rules import rule_score
from casefile.model.train import fit


def test_alert_budget_applies_per_day():
    ts = pd.Series(pd.to_datetime(["2020-01-01"] * 3 + ["2020-01-02"] * 2))
    score = np.array([0.1, 0.9, 0.5, 0.2, 0.3])
    assert alerts(score, ts, 1).tolist() == [False, True, False, False, True]


def test_recall_and_precision():
    flagged = np.array([True, True, False])
    assert recall_precision(flagged, np.array([1, 0, 1])) == (0.5, 0.5)


def test_model_and_rules_run_on_small_data(csv_path):
    df = load_transactions([csv_path])
    features = build_features(df)
    model = fit(features, df)
    matrix = model.matrix(features, df["category"])
    probability = model.probability(matrix)
    assert ((probability >= 0) & (probability <= 1)).all()
    assert len(model.drivers(matrix.iloc[[0]])) == 3
    assert len(rule_score(features)) == len(df)
