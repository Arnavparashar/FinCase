"""The console's API, on the standard library's HTTP server.

It binds to this machine only and has no authentication (a non-goal for v1). Two checks
stop other websites from driving it through the analyst's browser: the Host header must be
local (DNS rebinding) and writes must be JSON, which needs a preflight we never grant.
"""

import argparse
import json
import mimetypes
import re
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from casefile.agents.graph import investigate
from casefile.agents.llm import make_llm
from casefile.config import load_env, log
from casefile.export import export
from casefile.pipeline import load_workspace
from casefile.store import Store
from casefile.triage import triage

LOCAL_HOSTS = ("127.0.0.1", "localhost")
MAX_BODY = 10_000
CASE_PATH = re.compile(r"^/cases/([A-Za-z0-9_-]{1,64})(/investigate|/decision)?$")
METRICS = Path("artifacts/eval_metrics.json")


class Problem(Exception):
    def __init__(self, status: HTTPStatus, message: str):
        super().__init__(message)
        self.status = status


class App:
    """Request handling without sockets, so it can be tested directly."""

    def __init__(self, work, store: Store, llm_spec: str | None = None):
        self.work, self.store, self.llm_spec = work, store, llm_spec
        self.queue = triage(work.cases)
        self.lock = threading.Lock()

    def health(self) -> dict:
        return {"status": "ok", "model_features": list(self.work.matrix.columns)}

    def alerts(self) -> list[dict]:
        out = []
        for case in self.queue[:200]:
            found = self.store.latest(case["case_id"], "investigation")
            decision = self.store.latest(case["case_id"], "decision")
            status, opened = "new", case["opened"]
            if found:
                status = "decided" if decision else found["status"]
                opened = self.store.opened(case["case_id"])[0]
            out.append({**case, "status": status, "opened": opened})
        return out

    def case(self, case_id: str) -> dict:
        for item in export(self.store):
            if item["id"] == case_id:
                return item
        raise Problem(HTTPStatus.NOT_FOUND, "case has not been investigated")

    def investigate(self, case_id: str) -> dict:
        if not any(case_id == c["case_id"] for c in self.queue):
            raise Problem(HTTPStatus.NOT_FOUND, "not an open alert")
        try:
            llm = make_llm(self.llm_spec)
            box = self.work.toolbox(case_id)
            extra = [self.work.explanation(self.work.row_of(case_id))]
            result = investigate(llm, box, box.alert(), extra)
        except (OSError, ValueError) as error:  # backend unreachable or not configured
            raise Problem(HTTPStatus.BAD_GATEWAY, f"model backend failed: {error}") from error
        self.store.record_investigation(case_id, llm.name, result)
        log("investigated", case=case_id, status=result.status, tokens=result.tokens)
        return self.case(case_id)

    def decide(self, case_id: str, body: dict) -> dict:
        analyst = str(body.get("analyst", "")).strip()[:80]
        if not analyst:
            raise Problem(HTTPStatus.BAD_REQUEST, "analyst is required")
        try:
            self.store.record_decision(
                case_id, analyst, body.get("verdict"), str(body.get("comment", ""))[:2000]
            )
        except KeyError as error:
            raise Problem(HTTPStatus.NOT_FOUND, "case has not been investigated") from error
        except ValueError as error:
            raise Problem(HTTPStatus.BAD_REQUEST, str(error)) from error
        log("decided", case=case_id)
        return self.case(case_id)

    def metrics(self) -> dict:
        return {
            "queue": len(self.queue),
            "awaiting_human": len(self.store.queue()),
            "override_rate": self.store.override_rate(),
        }

    def latest_eval(self) -> dict:
        if not METRICS.exists():
            raise Problem(HTTPStatus.NOT_FOUND, "no evaluation has been run")
        return json.loads(METRICS.read_text(encoding="utf-8"))

    def handle(self, method: str, path: str, body: dict) -> object:
        routes = {
            "/health": self.health,
            "/alerts": self.alerts,
            "/metrics": self.metrics,
            "/evals/latest": self.latest_eval,
        }
        match = CASE_PATH.match(path)
        # One SQLite connection is shared, so requests are served one at a time.
        with self.lock:
            if method == "GET" and path in routes:
                return routes[path]()
            if match:
                case_id, action = match.groups()
                if method == "GET" and not action:
                    return self.case(case_id)
                if method == "POST" and action == "/investigate":
                    return self.investigate(case_id)
                if method == "POST" and action == "/decision":
                    return self.decide(case_id, body)
        raise Problem(HTTPStatus.NOT_FOUND, "no such route")


def make_handler(app: App, static: Path):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, content: bytes, kind: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(content)

        def _json(self, status: int, data: object) -> None:
            self._send(status, json.dumps(data).encode(), "application/json")

        def _static(self, path: str) -> bool:
            root = static.resolve()
            target = (root / (path.lstrip("/") or "index.html")).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                return False
            kind = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            self._send(200, target.read_bytes(), kind)
            return True

        def _serve(self, method: str) -> None:
            path = self.path.split("?")[0]
            try:
                if self.headers.get("Host", "").rsplit(":", 1)[0] not in LOCAL_HOSTS:
                    raise Problem(HTTPStatus.FORBIDDEN, "local requests only")
                body = {}
                if method == "POST":
                    if self.headers.get_content_type() != "application/json":
                        raise Problem(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "send JSON")
                    length = int(self.headers.get("Content-Length") or 0)
                    if not 0 <= length <= MAX_BODY:
                        raise Problem(HTTPStatus.BAD_REQUEST, "bad body length")
                    body = json.loads(self.rfile.read(length) or b"{}")
                    if not isinstance(body, dict):
                        raise Problem(HTTPStatus.BAD_REQUEST, "body must be an object")
                elif self._static(path):
                    return
                self._json(200, app.handle(method, path, body))
            except Problem as problem:
                self._json(problem.status, {"error": str(problem)})
            except ValueError:
                self._json(400, {"error": "malformed request"})
            except Exception as error:  # keep the server up; details stay in the log
                log("error", path=path, error=repr(error))
                self._json(500, {"error": "internal error"})

        def do_GET(self):
            self._serve("GET")

        def do_POST(self):
            self._serve("POST")

        def log_message(self, format, *args):
            log("request", line=format % args)

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1", help="0.0.0.0 only inside a container")
    parser.add_argument("--model", help="ollama:<model> or anthropic:<model>")
    args = parser.parse_args()
    load_env()
    app = App(load_workspace(), Store(threaded=True), args.model)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(app, Path("web/dist")))
    log("listening", url=f"http://127.0.0.1:{args.port}")
    server.serve_forever()


if __name__ == "__main__":
    main()
