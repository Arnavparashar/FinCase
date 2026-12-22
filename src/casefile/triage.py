"""Group related alerts into cases and order them. Plain code, no LLM."""

import pandas as pd

BURST_GAP = pd.Timedelta(hours=24)


def triage(alerts: pd.DataFrame) -> list[dict]:
    """Alerts on one card less than `BURST_GAP` apart form a case.

    Cases are ordered by expected loss: probability times amount, summed over the case.
    """
    cases = []
    for _, card in alerts.sort_values("ts").groupby("cc_num", sort=False):
        burst = (card["ts"].diff() > BURST_GAP).cumsum()
        for _, group in card.groupby(burst):
            lead = group.sort_values(["probability", "amt"], ascending=False).iloc[0]
            cases.append(
                {
                    "case_id": str(lead["trans_num"]),
                    "alerts": [str(t) for t in group["trans_num"]],
                    "opened": str(group["ts"].iloc[0]),
                    "amount": round(float(group["amt"].sum()), 2),
                    "probability": round(float(group["probability"].max()), 4),
                    "expected_loss": round(float((group["probability"] * group["amt"]).sum()), 2),
                }
            )
    return sorted(cases, key=lambda c: (-c["expected_loss"], c["case_id"]))
