"""Read `.env` into the environment and write structured logs."""

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path


def load_env(path: Path = Path(".env")) -> None:
    """Set variables from KEY=value lines. Existing variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        key, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#") and value.strip():
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def log(event: str, **fields) -> None:
    """One JSON object per line on stderr. Never pass raw card numbers or prompts."""
    record = {"at": datetime.now(UTC).isoformat(), "event": event, **fields}
    print(json.dumps(record, default=str), file=sys.stderr, flush=True)
