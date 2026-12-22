"""Step 0: does the data hold enough signal for the planned investigation tools?"""

import argparse
from pathlib import Path

import pandas as pd

from casefile.data.load import load_transactions, time_split
from casefile.features import build_features

# A single feature this close to AUC 0.5 tells an investigator almost nothing.
WEAK_MARGIN = 0.05


def auc(score: pd.Series, label: pd.Series) -> float:
    """ROC-AUC by the rank method. Rows with a missing score are dropped."""
    known = score.notna()
    score, label = score[known], label[known]
    positives = int(label.sum())
    negatives = len(label) - positives
    if positives == 0 or negatives == 0:
        return float("nan")
    rank_sum = score.rank()[label == 1].sum()
    return float((rank_sum - positives * (positives + 1) / 2) / (positives * negatives))


def verdict(value: float) -> str:
    if pd.isna(value):
        return "not measurable"
    if abs(value - 0.5) < WEAK_MARGIN:
        return "weak"
    return "higher means riskier" if value > 0.5 else "lower means riskier"


def report(df: pd.DataFrame) -> str:
    """Markdown report. Signal figures come from the training period only."""
    train, validation, test = time_split(df)
    # The training period is the earliest, so its features need no later rows.
    features = build_features(train)

    lines = [
        "# Data check",
        "",
        f"- Transactions: {len(df):,}",
        f"- Cards: {df['cc_num'].nunique():,}",
        f"- Dates: {df['ts'].min()} to {df['ts'].max()}",
        f"- Fraud rate: {df['is_fraud'].mean():.3%}",
        "",
        "## Time split",
        "",
        "| Split | Rows | Frauds | Starts |",
        "|---|---|---|---|",
    ]
    for name, part in (("train", train), ("validation", validation), ("test", test)):
        lines.append(
            f"| {name} | {len(part):,} | {int(part['is_fraud'].sum()):,} | {part['ts'].min()} |"
        )

    lines += [
        "",
        "## Single-feature signal (training period)",
        "",
        "AUC 0.5 means no ordering signal. A weak single feature can still help in",
        "combination, so treat this as a screen and not as proof.",
        "",
        "| Feature | ROC-AUC | Reading |",
        "|---|---|---|",
    ]
    for column in features.columns:
        value = auc(features[column], train["is_fraud"])
        lines.append(f"| {column} | {value:.3f} | {verdict(value)} |")

    lines += ["", "## Fraud rate by category (training period)", "", "| Category | Rate |"]
    lines.append("|---|---|")
    rates = train.groupby("category")["is_fraud"].mean().sort_values(ascending=False)
    lines += [f"| {category} | {rate:.3%} |" for category, rate in rates.items()]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path("data/raw"))
    parser.add_argument("--out", type=Path, default=Path("docs/data.md"))
    args = parser.parse_args()

    paths = sorted(args.raw.glob("*.csv"))
    if not paths:
        parser.error(f"no CSV files in {args.raw.resolve()} (see README)")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report(load_transactions(paths)), encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
