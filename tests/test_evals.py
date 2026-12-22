"""Integration: the whole evaluation on made-up data with a stand-in model."""

import copy
import pickle

import pandas as pd
import pytest

from casefile.agents.llm import Reply
from casefile.data.load import load_transactions
from casefile.evals import checks, gates, golden
from casefile.evals.run import render_report, run
from casefile.features import build_features
from casefile.model.train import fit
from casefile.pipeline import load_workspace
from casefile.store import Store
from casefile.tools import Evidence


class Fixed:
    """Answers by schema, so every step of the graph gets a sensible reply."""

    name = "fixed"

    def complete(self, system, user, schema):
        wanted = set(schema["properties"])
        if wanted == {"checks"}:
            data = {"checks": ["velocity", "customer_profile"]}
        elif wanted == {"approved", "objections"}:
            data = {"approved": True, "objections": []}
        elif wanted == {"supported"}:
            data = {"supported": True}
        else:
            claims = [{"text": "Unusual for this card.", "evidence_ids": ["E1"]}]
            data = {"verdict": "fraud", "claims": claims}
        return Reply(data, 10, 0.01, 0.001)


@pytest.fixture
def workspace(raw_rows, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    raw_rows.to_csv(raw / "a.csv", index=False)
    df = load_transactions([raw / "a.csv"])
    with open(tmp_path / "model.pkl", "wb") as handle:
        pickle.dump(fit(build_features(df), df), handle)
    return load_workspace(raw, str(tmp_path / "model.pkl"))


def test_full_evaluation_runs_and_gates_apply(workspace):
    cases = golden.build(workspace.scored, workspace.history) or []
    cases += [golden.case(t, "extra", True) for t in workspace.scored["trans_num"].head(2)]
    metrics, records = run(Fixed(), workspace, cases)
    assert metrics["cards_leaked"] == 0
    assert metrics["agents"]["Agent graph"]["required_tool_recall"] == 1.0
    assert metrics["planted_errors"]["wrong_number_checker"]["caught"] > 0
    assert len(records) == 3 * len(cases)
    assert "Agent graph, score hidden" in render_report(metrics)

    assert gates.failures(metrics, metrics) == []
    worse = copy.deepcopy(metrics)
    worse["systems"]["Agent graph"]["accuracy"] -= 0.5
    worse["agents"]["Agent graph"]["p95_seconds"] *= 2
    worse["injection"] = {"flipped": 1, "tried": 1}
    assert len(gates.failures(worse, metrics)) == 3


def test_golden_file_round_trip_and_overrides(tmp_path):
    cases = [golden.case("a", "clear_fraud", True)]
    golden.save(cases, tmp_path / "g.jsonl")
    assert golden.load(tmp_path / "g.jsonl") == cases
    store = Store(":memory:")
    store._append("b", "m", "investigation", {"verdict": "fraud"})
    store.record_decision("b", "analyst", "legitimate", "")
    merged = golden.add_overrides(store, cases)
    assert merged[-1]["reviewed"] and merged[-1]["expected_verdict"] == "legitimate"
    assert store.override_rate() == 1.0


def test_counterfactual_and_leak_detection():
    evidence = [
        Evidence("E1", "alert", {"amount": 900.0, "time": "2020-01-01 03:00:00", "hour": 3}),
        Evidence("M1", "model_explanation", {}),
    ]
    edited = checks.make_ordinary(evidence)
    assert [e.tool for e in edited] == ["alert"]
    assert edited[0].data["amount"] == 25.0 and edited[0].data["time"].endswith("14:00:00")
    assert checks.leaked(["card 4111222233334444"], ["4111222233334444", "999999999"]) == 1
    assert pd.notna(edited[0].data["hour"])


def test_golden_build_covers_both_verdicts(workspace):
    cases = golden.build(workspace.scored, workspace.history)
    legitimate = [c for c in cases if c["category"] == "clear_legitimate"]
    assert legitimate and all(c["expected_verdict"] == "legitimate" for c in legitimate)
