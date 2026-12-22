"""Contract tests: the shapes the console depends on, over a real socket."""

import json
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from test_evals import Fixed, workspace  # noqa: F401

from casefile import api
from casefile.agents.llm import Stopped
from casefile.store import Store


@pytest.fixture
def server(workspace, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(api, "make_llm", lambda spec, stop: Fixed())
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


class Waiting(Fixed):
    """Holds the first model call until stopped or released."""

    def __init__(self, stop, release):
        self.stop, self.release = stop, release

    def complete(self, system, user, schema):
        for _ in range(1000):
            if self.stop.stopped:
                raise Stopped
            if self.release.is_set():
                return super().complete(system, user, schema)
            time.sleep(0.01)
        raise AssertionError("neither stopped nor released")


@pytest.fixture
def slow_run(server, monkeypatch):
    """Starts an investigation that waits. Yields the server, case ID, release and replies."""
    release, replies = threading.Event(), []
    monkeypatch.setattr(api, "make_llm", lambda spec, stop: Waiting(stop, release))
    case_id = json.loads(call(f"{server}/alerts")[1])[0]["case_id"]
    url = f"{server}/cases/{case_id}/investigate"
    thread = threading.Thread(target=lambda: replies.append(call(url, {})), daemon=True)
    thread.start()
    for _ in range(500):
        if json.loads(call(f"{server}/investigation")[1])["case_id"] == case_id:
            break
        time.sleep(0.01)
    yield server, case_id, release, replies, thread
    release.set()
    thread.join(5)


def test_stopping_saves_nothing_and_frees_the_server(slow_run):
    server, case_id, release, replies, thread = slow_run
    assert call(f"{server}/cases/{case_id}/stop", {})[0] == 200
    thread.join(5)
    assert [json.loads(body) for _, body in replies] == [{"stopped": True}]
    assert call(f"{server}/cases/{case_id}")[0] == 404
    assert json.loads(call(f"{server}/alerts")[1])[0]["status"] == "new"
    assert json.loads(call(f"{server}/investigation")[1])["case_id"] is None
    release.set()
    assert call(f"{server}/cases/{case_id}/investigate", {})[0] == 200  # it can run again


def test_the_console_stays_usable_during_a_run(slow_run):
    server, case_id, release, replies, thread = slow_run
    assert call(f"{server}/alerts")[0] == 200
    assert call(f"{server}/cases/{case_id}/investigate", {})[0] == 409  # one at a time
    assert call(f"{server}/cases/other/stop", {})[0] == 409
    release.set()
    thread.join(5)
    assert replies[0][0] == 200 and call(f"{server}/cases/{case_id}")[0] == 200
    assert call(f"{server}/cases/{case_id}/stop", {})[0] == 409  # too late to stop


def test_a_failed_run_frees_the_server(server, monkeypatch):
    def broken(spec, stop):
        raise OSError("backend is down")

    monkeypatch.setattr(api, "make_llm", broken)
    case_id = json.loads(call(f"{server}/alerts")[1])[0]["case_id"]
    assert call(f"{server}/cases/{case_id}/investigate", {})[0] == 502
    assert json.loads(call(f"{server}/investigation")[1])["case_id"] is None


def test_a_decision_needs_a_real_name_and_locks_the_evidence(server):
    case_id = json.loads(call(f"{server}/alerts")[1])[0]["case_id"]
    url = f"{server}/cases/{case_id}"
    call(f"{url}/investigate", {})
    for name in (None, "  ", 7, ["a"]):
        assert call(f"{url}/decision", {"verdict": "fraud", "analyst": name})[0] == 400
    assert call(f"{url}/decision", {"verdict": "fraud", "analyst": "a", "comment": 5})[0] == 400
    status, body = call(f"{url}/decision", {"verdict": "fraud", "analyst": "a", "comment": None})
    assert status == 200 and json.loads(body)["decision"]["comment"] == ""
    assert call(f"{url}/investigate", {})[0] == 409
