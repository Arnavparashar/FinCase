"""Load Sparkov CSV files and split them by time."""

from pathlib import Path

import pandas as pd

COLUMNS = [
    "trans_num",
    "trans_date_trans_time",
    "cc_num",
    "merchant",
    "category",
    "amt",
    "lat",
    "long",
    "merch_lat",
    "merch_long",
    "is_fraud",
    "dob",  # only used for the age band; no tool returns it
]


def load_transactions(paths: list[Path]) -> pd.DataFrame:
    """Read and combine raw files, oldest transaction first.

    Only the columns we use are read, so names and addresses never enter memory.
    """
    frames = [pd.read_csv(p, usecols=COLUMNS, dtype={"cc_num": str}) for p in paths]
    df = pd.concat(frames, ignore_index=True)

    # `unix_time` is ignored on purpose: the readable timestamp is the reference.
    df["ts"] = pd.to_datetime(df.pop("trans_date_trans_time"))
    # Every Sparkov merchant name starts with "fraud_", legitimate ones included.
    df["merchant"] = df["merchant"].str.removeprefix("fraud_")

    if df["trans_num"].duplicated().any():
        raise ValueError("duplicate trans_num values: was a file loaded twice?")
    return df.sort_values(["ts", "trans_num"], ignore_index=True)


def time_split(
    df: pd.DataFrame, train: float = 0.6, validation: float = 0.2
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split into train, validation and test periods.

    Fractions are of rows, but boundaries fall between timestamps, so no instant
    appears in two splits.
    """
    if train <= 0 or validation <= 0 or train + validation >= 1:
        raise ValueError("train and validation must be positive and sum to less than 1")
    ordered = df.sort_values("ts", kind="stable")
    first_cut = ordered["ts"].iloc[int(len(ordered) * train)]
    second_cut = ordered["ts"].iloc[int(len(ordered) * (train + validation))]
    return (
        ordered[ordered["ts"] < first_cut],
        ordered[(ordered["ts"] >= first_cut) & (ordered["ts"] < second_cut)],
        ordered[ordered["ts"] >= second_cut],
    )
