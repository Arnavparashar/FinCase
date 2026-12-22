import pandas as pd

from casefile.claims import Claim, check
from casefile.data.load import load_transactions
from casefile.features import build_features
from casefile.masking import card_token
from casefile.similar import CaseIndex
from casefile.tools import Evidence, Toolbox
from casefile.triage import triage


def gather(box):
    return [
        box.alert(),
        box.transaction_history(),
        box.customer_profile(),
        box.velocity(),
        box.merchant_risk(),
    ]


def test_tools_ignore_the_future_and_the_alerts_own_label(csv_path):
    df = load_transactions([csv_path])
    case = df.iloc[30]
    changed = df.copy()
    changed.loc[changed["ts"] > case["ts"], ["amt", "is_fraud"]] = [99999.0, 1]
    changed.loc[changed["trans_num"] == case["trans_num"], "is_fraud"] = 1 - case["is_fraud"]
    assert gather(Toolbox(df, case["trans_num"])) == gather(Toolbox(changed, case["trans_num"]))


def test_card_number_is_masked(csv_path):
    df = load_transactions([csv_path])
    alert = Toolbox(df, "t030").alert()
    assert alert.data["card"] == card_token(df.set_index("trans_num").loc["t030", "cc_num"])
    assert alert.data["card"].startswith("card_")


def test_claim_checker():
    evidence = [Evidence("E1", "velocity", {"count_24h": 7, "spend_24h": 1234.5})]
    assert check([Claim("7 transactions in 24 hours, $1,234.50", ("E1",))], evidence) == []
    assert len(check([Claim("9 transactions", ("E1",))], evidence)) == 1
    assert len(check([Claim("Busy card", ("E9",))], evidence)) == 1
    assert len(check([Claim("Busy card", ())], evidence)) == 1


def test_similar_cases_only_use_outcomes_already_known(csv_path):
    df = load_transactions([csv_path])
    df["ts"] = pd.Timestamp("2020-01-01") + pd.to_timedelta(range(len(df)), unit="D")
    df["amt"] = 2000.0
    index = CaseIndex(df, build_features(df))
    found = Toolbox(df, "t050", index).similar_cases().data
    assert found["total"] == 5
    early = Toolbox(df, "t020", index).similar_cases().data
    assert early["total"] == 0  # nothing is older than the 30-day label delay yet


def test_triage_groups_bursts_and_ranks_by_expected_loss():
    frame = pd.DataFrame(
        {
            "trans_num": ["a", "b", "c", "d"],
            "cc_num": ["1", "1", "1", "2"],
            "ts": pd.to_datetime(
                ["2020-01-01 00:00", "2020-01-01 05:00", "2020-01-09 00:00", "2020-01-01 00:00"]
            ),
            "amt": [100.0, 200.0, 50.0, 900.0],
            "probability": [0.5, 0.9, 0.9, 0.9],
        }
    )
    cases = triage(frame)
    assert [c["alerts"] for c in cases] == [["d"], ["a", "b"], ["c"]]
    assert cases[1]["case_id"] == "b"


def test_wrong_citation_feedback_names_the_right_evidence():
    evidence = [Evidence("E1", "alert", {"amount": 50.5}), Evidence("E3", "velocity", {})]
    (problem,) = check([Claim("Amount was 50.5", ("E3",))], evidence)
    assert "it is in E1: add that ID" in problem
    (problem,) = check([Claim("Amount was 77", ("E1",))], evidence)
    assert "it is in" not in problem


def test_a_share_may_be_written_as_a_percentage():
    evidence = [Evidence("E3", "customer_profile", {"night_share": 0.244, "median_amount": 40.0})]
    assert check([Claim("24.4% of payments are at night", ("E3",))], evidence) == []
    assert check([Claim("24.4 payments are at night", ("E3",))], evidence)
    assert check([Claim("24.5% of payments are at night", ("E3",))], evidence)
