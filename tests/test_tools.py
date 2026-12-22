from casefile.claims import Claim, check
from casefile.data.load import load_transactions
from casefile.masking import card_token
from casefile.tools import Evidence, Toolbox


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
