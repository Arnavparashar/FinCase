"""Take one validation-period alert through the flow built so far and print its evidence."""

import argparse
import json
import pickle
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from casefile.data.load import load_transactions, time_split
from casefile.features import build_features
from casefile.tools import Evidence, Toolbox


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--trans-num", help="default: the highest-scoring validation transaction")
    args = parser.parse_args()

    train, validation, _ = time_split(load_transactions(sorted(args.raw.glob("*.csv"))))
    seen = pd.concat([train, validation])  # the test period stays out of reach
    features = build_features(seen).loc[validation.index]
    # Only load a model file that casefile-train made on this machine.
    with open("artifacts/model.pkl", "rb") as handle:
        model = pickle.load(handle)
    matrix = model.matrix(features, validation["category"])

    if args.trans_num:
        matches = validation.index[validation["trans_num"] == args.trans_num]
        if not len(matches):
            parser.error("that transaction is not in the validation period")
        row = matches[0]
    else:
        row = matrix.index[model.raw_score(matrix).argmax()]

    one = matrix.loc[[row]]
    box = Toolbox(seen, validation.at[row, "trans_num"])
    evidence = [
        box.alert(),
        box.velocity(),
        box.customer_profile(),
        box.transaction_history(limit=5),
        box.merchant_risk(),
        Evidence(
            "M1",
            "model_explanation",
            {
                "fraud_probability": round(float(model.probability(one)[0]), 4),
                "top_drivers_log_odds": {k: round(v, 3) for k, v in model.drivers(one)},
            },
        ),
    ]
    print(json.dumps([asdict(item) for item in evidence], indent=2))


if __name__ == "__main__":
    main()
