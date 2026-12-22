"""Point-in-time features: each row sees only strictly earlier transactions.

There are no location features; see docs/decisions/0002-drop-geography-tool.md.
"""

import numpy as np
import pandas as pd

DAY = np.timedelta64(24, "h")


def _card_features(card: pd.DataFrame) -> pd.DataFrame:
    ts = card["ts"].to_numpy()
    amt = card["amt"].to_numpy(dtype=float)

    # For row i, rows [0, prior[i]) are strictly earlier. Ties are excluded.
    prior = np.searchsorted(ts, ts, side="left")
    day_start = np.searchsorted(ts, ts - DAY, side="left")

    totals = np.concatenate([[0.0], np.cumsum(amt)])
    has_history = prior > 0
    prior_mean = np.divide(totals[prior], prior, out=np.full(len(card), np.nan), where=has_history)
    since = (ts - ts[np.maximum(prior - 1, 0)]) / np.timedelta64(1, "h")

    return pd.DataFrame(
        {
            "amt_vs_prior_mean": amt / prior_mean,
            "count_24h": prior - day_start,
            "spend_24h": totals[prior] - totals[day_start],
            "hours_since_prev": np.where(has_history, since, np.nan),
            "first_time_merchant": (~card["merchant"].duplicated()).astype(int),
            "account_age_days": (ts - ts[0]) / np.timedelta64(1, "D"),
        },
        index=card.index,
    )


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Return one row of features per transaction, aligned to `df`'s index."""
    if not df.index.is_unique:
        raise ValueError("df index must be unique")
    ordered = df.sort_values(["ts", "trans_num"])
    per_card = [_card_features(card) for _, card in ordered.groupby("cc_num", sort=False)]
    features = pd.concat(per_card).loc[df.index]

    features["amt"] = df["amt"]
    features["round_amount"] = (df["amt"] % 1 == 0).astype(int)
    if "dob" in df:
        years = (df["ts"] - pd.to_datetime(df["dob"])).dt.days // 365
        features["age_band"] = np.searchsorted([25, 35, 45, 55, 65], years, side="right")
    features["hour"] = df["ts"].dt.hour
    features["is_night"] = ((df["ts"].dt.hour >= 22) | (df["ts"].dt.hour < 4)).astype(int)
    return features
