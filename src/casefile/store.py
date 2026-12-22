"""Cases and an append-only audit log in SQLite.

A case's decision is whatever the latest human event says; nothing is ever edited.
"""

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from casefile.agents.graph import Result

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,
    case_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    kind TEXT NOT NULL,
    body TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
"""


class Store:
    def __init__(self, path: Path | str = "artifacts/cases.db", threaded: bool = False):
        """`threaded` allows use from other threads; the caller must then serialise access."""
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=not threaded)
        self.db.executescript(SCHEMA)

    def _append(self, case_id: str, actor: str, kind: str, body: dict) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO events (at, case_id, actor, kind, body) VALUES (?, ?, ?, ?, ?)",
                (datetime.now(UTC).isoformat(), case_id, actor, kind, json.dumps(body)),
            )

    def record_investigation(self, case_id: str, model: str, result: Result) -> None:
        self._append(case_id, model, "investigation", asdict(result))

    def record_decision(self, case_id: str, analyst: str, verdict: str, comment: str) -> None:
        if self.latest(case_id, "investigation") is None:
            raise KeyError(f"no investigation for case {case_id}")
        if not analyst.strip():
            raise ValueError("analyst is required")
        if verdict not in ("fraud", "legitimate"):
            raise ValueError("verdict must be 'fraud' or 'legitimate'")
        proposed = self.latest(case_id, "investigation")["verdict"]
        # With no proposal there is nothing to override.
        override = verdict != proposed if proposed else None
        self._append(
            case_id,
            analyst,
            "decision",
            {"verdict": verdict, "override": override, "comment": comment},
        )

    def latest(self, case_id: str, kind: str) -> dict | None:
        row = self.db.execute(
            "SELECT body FROM events WHERE case_id = ? AND kind = ? ORDER BY id DESC LIMIT 1",
            (case_id, kind),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def opened(self, case_id: str) -> tuple[str, str]:
        """When the case was first investigated, and by which model most recently."""
        first = self.db.execute(
            "SELECT at FROM events WHERE case_id = ? AND kind = 'investigation' ORDER BY id",
            (case_id,),
        ).fetchone()
        last = self.db.execute(
            "SELECT actor FROM events WHERE case_id = ? AND kind = 'investigation' "
            "ORDER BY id DESC",
            (case_id,),
        ).fetchone()
        return first[0], last[0]

    def case_ids(self) -> set[str]:
        return {row[0] for row in self.db.execute("SELECT DISTINCT case_id FROM events")}

    def queue(self) -> list[str]:
        """Investigated cases with no human decision yet, oldest first."""
        rows = self.db.execute(
            "SELECT case_id FROM events WHERE kind = 'investigation' AND case_id NOT IN "
            "(SELECT case_id FROM events WHERE kind = 'decision') GROUP BY case_id ORDER BY MIN(id)"
        )
        return [row[0] for row in rows]

    def override_rate(self) -> float | None:
        """How often the latest human verdict differs from the agent's, where it gave one."""
        rows = self.db.execute("SELECT DISTINCT case_id FROM events WHERE kind = 'decision'")
        decided = [self.latest(row[0], "decision")["override"] for row in rows.fetchall()]
        judged = [override for override in decided if override is not None]
        return sum(judged) / len(judged) if judged else None
