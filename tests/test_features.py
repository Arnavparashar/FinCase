import pandas as pd
import pytest

from casefile.data.load import load_transactions
from casefile.features import build_features


def rows(*items):
    return pd.DataFrame(
        [
            {
                "trans_num": f"t{i}",
                "ts": pd.Timestamp(ts),
                "cc_num": "1",
                "merchant": merchant,
                "amt": amt,
            }
            for i, (ts, amt, merchant) in enumerate(items)
        ]
    )


def test_history_features_use_only_earlier_rows():
    df = rows(
        ("2020-01-01 00:00", 10.0, "a"),
        ("2020-01-01 12:00", 30.0, "a"),
        ("2020-01-03 00:00", 40.0, "b"),
    )
    out = build_features(df)
    assert pd.isna(out["amt_vs_prior_mean"].iloc[0])
    assert out["amt_vs_prior_mean"].iloc[1] == pytest.approx(3.0)
    assert out["amt_vs_prior_mean"].iloc[2] == pytest.approx(2.0)
    assert out["count_24h"].tolist() == [0, 1, 0]
    assert out["spend_24h"].tolist() == [0.0, 10.0, 0.0]
    assert out["hours_since_prev"].tolist()[1:] == [12.0, 36.0]
    assert out["first_time_merchant"].tolist() == [1, 0, 1]


def test_simultaneous_transactions_do_not_see_each_other():
    out = build_features(rows(("2020-01-01", 10.0, "a"), ("2020-01-01", 20.0, "b")))
    assert out["count_24h"].tolist() == [0, 0]
    assert out["hours_since_prev"].isna().all()


def test_adding_future_rows_does_not_change_past_features(csv_path):
    """The leakage test: features for a prefix must match the full-data features."""
    df = load_transactions([csv_path])
    cut = len(df) // 2
    pd.testing.assert_frame_equal(build_features(df).iloc[:cut], build_features(df.iloc[:cut]))
