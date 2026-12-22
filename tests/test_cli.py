import sys

import pytest

from casefile import cli


def run(monkeypatch, tmp_path, *args):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["casefile", *args])
    cli.main()


@pytest.mark.parametrize("args", [["show", "x"], ["decide", "x", "fraud", "--analyst", "a"]])
def test_an_unknown_case_is_explained(monkeypatch, tmp_path, capsys, args):
    with pytest.raises(SystemExit) as stop:
        run(monkeypatch, tmp_path, *args)
    assert stop.value.code == 1
    assert "no investigation for case x" in capsys.readouterr().err
