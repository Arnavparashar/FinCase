"""Contract tests: the shapes the console depends on, over a real socket."""

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from test_evals import Fixed, workspace  # noqa: F401

from casefile import api
from casefile.store import Store


@pytest.fixture
def server(workspace, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(api, "make_llm", lambda spec: Fixed())
    monkeypatch.setattr(api, "METRICS", tmp_path / "none.json")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "index.html").write_text("<p>console</p>")
    (tmp_path / "secret.txt").write_text("secret")
    app = api.App(workspace, Store(":memory:", threaded=True))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), api.make_handler(app, tmp_path / "web"))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


def call(url, body=None, headers=None):
    headers = {"Content-Type": "application/json", **(headers or {})}
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data, headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def test_queue_investigate_and_decide(server):
    status, body = call(f"{server}/alerts")
    alert = json.loads(body)[0]
    assert status == 200 and alert["status"] == "new"
    assert {"case_id", "amount", "probability", "expected_loss", "alerts"} <= set(alert)

    case_url = f"{server}/cases/{alert['case_id']}"
    assert call(case_url)[0] == 404
    status, body = call(f"{case_url}/investigate", {})
    case = json.loads(body)
    assert status == 200 and case["investigation"]["steps"] and case["opened"]
    listed = json.loads(call(f"{server}/alerts")[1])[0]
    assert listed["opened"] == case["opened"]  # the SLA clock, not the transaction date

    assert call(f"{case_url}/decision", {"verdict": "fraud"})[0] == 400
    status, body = call(f"{case_url}/decision", {"verdict": "legitimate", "analyst": "a"})
    assert json.loads(body)["decision"]["override"] is True
    assert json.loads(call(f"{server}/metrics")[1])["override_rate"] == 1.0
    assert call(f"{server}/health")[0] == 200
    assert call(f"{server}/evals/latest")[0] == 404


def test_other_sites_cannot_drive_the_api(server):
    assert call(f"{server}/alerts", headers={"Host": "evil.example"})[0] == 403
    status, _ = call(f"{server}/cases/x/decision", {}, {"Content-Type": "text/plain"})
    assert status == 415


def test_static_files_stay_inside_their_folder(server):
    assert call(f"{server}/")[1] == b"<p>console</p>"
    assert b"secret" not in call(f"{server}/../secret.txt")[1]
