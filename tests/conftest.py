import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def raw_rows() -> pd.DataFrame:
    """Made-up rows in the Sparkov column layout. Not real or sampled data."""
    n = 60
    rng = np.random.default_rng(0)
    start = pd.Timestamp("2020-01-01")
    return pd.DataFrame(
        {
            "trans_num": [f"t{i:03d}" for i in range(n)],
            "trans_date_trans_time": [str(start + pd.Timedelta(hours=7 * i)) for i in range(n)],
            "cc_num": [f"00{i % 3}" for i in range(n)],
            "merchant": [f"fraud_shop{i % 5}" for i in range(n)],
            "category": [("travel", "grocery")[i % 2] for i in range(n)],
            "amt": rng.uniform(1, 500, n).round(2),
            "lat": 40.0,
            "long": -75.0,
            "dob": "1980-05-17",
            "merch_lat": 40.0 + rng.uniform(-1, 1, n),
            "merch_long": -75.0 + rng.uniform(-1, 1, n),
            "is_fraud": [int(i % 10 == 0) for i in range(n)],
        }
    )


@pytest.fixture
def csv_path(raw_rows, tmp_path):
    path = tmp_path / "sample.csv"
    raw_rows.to_csv(path, index=False)
    return path
