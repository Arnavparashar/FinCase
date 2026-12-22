"""Read-only investigation tools. Each result is evidence with an ID a note can cite.

Every tool works "as of" the alerted transaction and never returns later data or the
alerted row's label.
"""

import itertools
from dataclasses import dataclass

import pandas as pd

from casefile.masking import card_token
from casefile.similar import LABEL_DELAY, CaseIndex


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    tool: str
    data: dict


class Toolbox:
    """Tools bound to one case."""

    def __init__(self, transactions: pd.DataFrame, trans_num: str, index: CaseIndex | None = None):
        match = transactions[transactions["trans_num"] == trans_num]
        if len(match) != 1:
            raise KeyError(f"unknown transaction {trans_num}")
        self.case = match.iloc[0]
        self._row = match.index[0]
        self._index = index
        before = transactions[transactions["ts"] < self.case["ts"]]
        self._card = before[before["cc_num"] == self.case["cc_num"]].sort_values("ts")
        self._merchant = before[before["merchant"] == self.case["merchant"]]
        self._ids = itertools.count(1)

    def _evidence(self, tool: str, data: dict) -> Evidence:
        return Evidence(f"E{next(self._ids)}", tool, data)

    def alert(self) -> Evidence:
        # `merchant` is untrusted text: callers must pass it to an LLM as data only.
        return self._evidence(
            "alert",
            {
                "card": card_token(self.case["cc_num"]),
                "time": str(self.case["ts"]),
                "hour": int(self.case["ts"].hour),
                "amount": round(float(self.case["amt"]), 2),
                "merchant": str(self.case["merchant"]),
                "category": str(self.case["category"]),
            },
        )

    def transaction_history(self, limit: int = 10) -> Evidence:
        recent = self._card.tail(limit)
        rows = [
            {
                "time": str(r.ts),
                "amount": round(float(r.amt), 2),
                "merchant": str(r.merchant),
                "category": str(r.category),
            }
            for r in recent.itertuples()
        ]
        return self._evidence("transaction_history", {"recent": rows})

    def customer_profile(self) -> Evidence:
        history = self._card
        data: dict = {"prior_transactions": len(history)}
        if len(history):
            night = (history["ts"].dt.hour >= 22) | (history["ts"].dt.hour < 4)
            data |= {
                "median_amount": round(float(history["amt"].median()), 2),
                "amount_95th_percentile": round(float(history["amt"].quantile(0.95)), 2),
                "night_share": round(float(night.mean()), 3),
                "top_categories": history["category"].value_counts().head(3).index.tolist(),
                "used_this_merchant_before": bool(
                    (history["merchant"] == self.case["merchant"]).any()
                ),
            }
        return self._evidence("customer_profile", data)

    def velocity(self) -> Evidence:
        now, history = self.case["ts"], self._card
        data: dict = {}
        for hours in (1, 24):
            window = history[history["ts"] >= now - pd.Timedelta(hours=hours)]
            data[f"count_{hours}h"] = len(window)
            data[f"spend_{hours}h"] = round(float(window["amt"].sum()), 2)
        if len(history):
            gap = now - history["ts"].iloc[-1]
            data["hours_since_previous"] = round(gap.total_seconds() / 3600, 2)
            days = max((now - history["ts"].iloc[0]).total_seconds() / 86400, 1.0)
            data["usual_count_per_day"] = round(len(history) / days, 2)
        return self._evidence("velocity", data)

    def merchant_risk(self) -> Evidence:
        known = self._merchant[self._merchant["ts"] < self.case["ts"] - LABEL_DELAY]
        data: dict = {"transactions_with_known_outcome": len(known)}
        if len(known):
            data["fraud_percent"] = round(float(known["is_fraud"].mean()) * 100, 2)
        return self._evidence("merchant_risk", data)

    def similar_cases(self) -> Evidence:
        found = []
        if self._index is not None:
            found = self._index.search(self._row, self.case["category"], self.case["ts"])
        frauds = sum(c["outcome"] == "fraud" for c in found)
        return self._evidence(
            "similar_cases", {"cases": found, "fraud_count": frauds, "total": len(found)}
        )
