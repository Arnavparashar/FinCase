import pytest

from casefile.data.load import load_transactions, time_split


def test_load_cleans_names_and_keeps_card_numbers_as_text(csv_path):
    df = load_transactions([csv_path])
    assert not df["merchant"].str.startswith("fraud_").any()
    assert df["cc_num"].iloc[0] == "000"
    assert df["ts"].is_monotonic_increasing


def test_loading_a_file_twice_is_rejected(csv_path):
    with pytest.raises(ValueError, match="duplicate"):
        load_transactions([csv_path, csv_path])


def test_splits_do_not_overlap_in_time(csv_path):
    df = load_transactions([csv_path])
    train, validation, test = time_split(df)
    assert train["ts"].max() < validation["ts"].min()
    assert validation["ts"].max() < test["ts"].min()
    assert len(train) + len(validation) + len(test) == len(df)
