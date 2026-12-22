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
from casefile.triage import triage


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


def calibration_table(probability: np.ndarray, label: np.ndarray) -> list[str]:
    """Predicted against observed fraud rate, by probability band."""
    lines = ["", "## Calibration", "", "| Predicted band | Rows | Mean predicted | Observed |"]
    lines.append("|---|---|---|---|")
    edges = [0.0, 0.01, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0 + 1e-9]
    for low, high in zip(edges, edges[1:], strict=False):
        band = (probability >= low) & (probability < high)
        if band.any():
            lines.append(
                f"| {low:.2f} to {min(high, 1):.2f} | {int(band.sum()):,} |"
                f" {probability[band].mean():.3f} | {label[band].mean():.3f} |"
            )
    return lines


def triage_table(scored: pd.DataFrame, probability: np.ndarray) -> list[str]:
    """Fraud money reached when an analyst works the top N cases of each day."""
    frame = scored.assign(probability=probability)
    flagged = frame[alerts(scored["score"].to_numpy(), scored["ts"], 20)]
    days = flagged["ts"].dt.normalize()
    total = float(flagged.loc[flagged["is_fraud"] == 1, "amt"].sum())
    lines = [
        "",
        "## Triage ranking",
        "",
        "Share of alerted fraud money in the first N cases per day.",
    ]
    lines += ["", "| Cases per day | By expected loss | By probability |", "|---|---|---|"]
    ranked: dict[str, list] = {"loss": [], "probability": []}
    amounts = dict(zip(flagged["trans_num"], flagged["amt"] * flagged["is_fraud"], strict=True))
    for _, day in flagged.groupby(days):
        cases = triage(day)
        ranked["loss"].append(cases)
        ranked["probability"].append(sorted(cases, key=lambda c: -c["probability"]))
    for top in (3, 5, 10):
        shares = [
            sum(amounts[t] for day in ranked[key] for c in day[:top] for t in c["alerts"]) / total
            for key in ("loss", "probability")
        ]
        lines.append(f"| {top} | {shares[0]:.3f} | {shares[1]:.3f} |")
    return lines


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
    parser.add_argument(
        "--final", action="store_true", help="also score the untouched test period (do this once)"
    )
    args = parser.parse_args()

    train, validation, test = time_split(load_transactions(sorted(args.raw.glob("*.csv"))))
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

    scored = validation.assign(score=model.raw_score(matrix))
    probability = model.probability(matrix)
    sweep += calibration_table(probability, label) + triage_table(scored, probability)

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
    if args.final:
        everything = build_features(pd.concat([train, validation, test])).loc[test.index]
        final = evaluate(
            model.raw_score(model.matrix(everything, test["category"])),
            test["is_fraud"].to_numpy(),
            test["ts"],
            args.budget,
        )
        args.out.with_name("test-results.md").write_text(
            "# Final test-period result\n\n"
            f"PR-AUC {final['pr_auc']:.3f}, recall {final['recall']:.3f}, precision "
            f"{final['precision']:.3f} at {args.budget} alerts per day.\n",
            encoding="utf-8",
        )
        print("wrote test-results.md")


if __name__ == "__main__":
    # Import by module path so the pickled class is not recorded as __main__.
    from casefile.model.train import main as run

    run()
