"""Train the detection model and compare it with rules on the validation period."""

import argparse
import pickle
from dataclasses import dataclass
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from casefile.data.load import load_transactions, time_split
from casefile.features import build_features
from casefile.model.metrics import (
    alerts,
    best_possible_recall,
    evaluate,
    paired_difference,
    recall_precision,
)
from casefile.model.rules import rule_score
from casefile.model.stats import Isotonic, brier


@dataclass
class FraudModel:
    booster: lgb.Booster
    calibrator: Isotonic
    categories: list[str]

    def matrix(self, features: pd.DataFrame, category: pd.Series) -> pd.DataFrame:
        codes = pd.Categorical(category, categories=self.categories).codes
        return features.assign(category=codes)

    def raw_score(self, matrix: pd.DataFrame) -> np.ndarray:
        """Uncalibrated score. Use for ranking: calibration creates ties."""
        return self.booster.predict(matrix)

    def probability(self, matrix: pd.DataFrame) -> np.ndarray:
        return self.calibrator.predict(self.raw_score(matrix))

    def drivers(self, matrix: pd.DataFrame, top: int = 3) -> list[tuple[str, float]]:
        """Largest SHAP contributions (log-odds) for a single row."""
        values = self.booster.predict(matrix, pred_contrib=True)[0][:-1]
        order = np.argsort(-np.abs(values))[:top]
        return [(str(matrix.columns[i]), float(values[i])) for i in order]


def fit(features: pd.DataFrame, frame: pd.DataFrame, calibration_share: float = 0.15) -> FraudModel:
    """Fit on the earlier part of `frame`, calibrate on the latest part."""
    cut = frame["ts"].iloc[int(len(frame) * (1 - calibration_share))]
    early = (frame["ts"] < cut).to_numpy()
    model = FraudModel(None, None, sorted(frame["category"].unique()))
    matrix = model.matrix(features, frame["category"])
    label = frame["is_fraud"].to_numpy()

    model.booster = lgb.train(
        {
            "objective": "binary",
            "learning_rate": 0.03,
            "num_leaves": 31,
            "min_data_in_leaf": 100,
            "lambda_l2": 1.0,
            "seed": 0,
            "deterministic": True,
            "verbosity": -1,
        },
        lgb.Dataset(matrix[early], label[early], categorical_feature=["category"]),
        num_boost_round=400,
    )
    model.calibrator = Isotonic().fit(model.raw_score(matrix[~early]), label[~early])
    return model


def report(
    results: dict[str, dict], gain: dict, error: float, budget: int, rows: int, frauds: int
) -> str:
    lines = [
        "# Baselines (validation period)",
        "",
        f"{rows:,} transactions, {frauds:,} frauds. Alert budget: {budget} per day.",
        "Intervals are 95%, from resampling whole days. The test period was not used.",
        "",
        "| System | PR-AUC | Recall at budget | Precision at budget |",
        "|---|---|---|---|",
    ]
    for name, r in results.items():
        lines.append(
            f"| {name} | {r['pr_auc']:.3f} ({r['pr_auc_ci'][0]:.3f} to {r['pr_auc_ci'][1]:.3f})"
            f" | {r['recall']:.3f} ({r['recall_ci'][0]:.3f} to {r['recall_ci'][1]:.3f})"
            f" | {r['precision']:.3f} |"
        )
    lines += [
        "",
        "## LightGBM minus rules (paired, same days)",
        "",
        f"- PR-AUC: {gain['pr_auc']:+.3f} ({gain['pr_auc_ci'][0]:+.3f} to "
        f"{gain['pr_auc_ci'][1]:+.3f})",
        f"- Recall at budget: {gain['recall']:+.3f} ({gain['recall_ci'][0]:+.3f} to "
        f"{gain['recall_ci'][1]:+.3f})",
        "",
        f"Model Brier score after calibration: {error:.5f}. Predicting the validation fraud",
        f"rate for every row would score {frauds / rows * (1 - frauds / rows):.5f}.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--budget", type=int, default=20)
    parser.add_argument("--out", type=Path, default=Path("docs/baselines.md"))
    args = parser.parse_args()

    train, validation, _ = time_split(load_transactions(sorted(args.raw.glob("*.csv"))))
    seen = pd.concat([train, validation])  # test rows never enter feature building
    features = build_features(seen)
    model = fit(features.loc[train.index], train)

    held_out = features.loc[validation.index]
    matrix = model.matrix(held_out, validation["category"])
    label = validation["is_fraud"].to_numpy()
    ts = validation["ts"]
    results = {
        "Rules only": evaluate(rule_score(held_out), label, ts, args.budget),
        "LightGBM": evaluate(model.raw_score(matrix), label, ts, args.budget),
    }
    gain = paired_difference(model.raw_score(matrix), rule_score(held_out), label, ts, args.budget)
    error = brier(label, model.probability(matrix))
    sweep = [
        "",
        "## Recall by alert budget",
        "",
        "| Alerts per day | Best possible | Rules only | LightGBM |",
        "|---|---|---|---|",
    ]
    for budget in (10, 15, 20, 30, 50):
        recalls = [
            recall_precision(alerts(score, ts, budget), label)[0]
            for score in (rule_score(held_out), model.raw_score(matrix))
        ]
        ceiling = best_possible_recall(label, ts, budget)
        sweep.append(f"| {budget} | {ceiling:.3f} | {recalls[0]:.3f} | {recalls[1]:.3f} |")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        report(results, gain, error, args.budget, len(validation), int(label.sum()))
        + "\n".join(sweep)
        + "\n",
        encoding="utf-8",
    )
    Path("artifacts").mkdir(exist_ok=True)
    with open("artifacts/model.pkl", "wb") as handle:
        pickle.dump(model, handle)
    print(f"wrote {args.out} and artifacts/model.pkl")


if __name__ == "__main__":
    # Import by module path so the pickled class is not recorded as __main__.
    from casefile.model.train import main as run

    run()
