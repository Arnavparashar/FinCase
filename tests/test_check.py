import pandas as pd
import pytest

from casefile.data.check import auc, report, verdict
from casefile.data.load import load_transactions


def test_auc_known_values():
    label = pd.Series([0, 0, 1, 1])
    assert auc(pd.Series([1, 2, 3, 4]), label) == 1.0
    assert auc(pd.Series([4, 3, 2, 1]), label) == 0.0
    assert auc(pd.Series([5, 5, 5, 5]), label) == pytest.approx(0.5)


def test_auc_needs_both_classes():
    assert verdict(auc(pd.Series([1, 2]), pd.Series([0, 0]))) == "not measurable"


def test_report_runs_end_to_end(csv_path):
    text = report(load_transactions([csv_path]))
    assert "Transactions: 60" in text
    assert "| spend_24h |" in text
