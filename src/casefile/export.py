"""Write recorded investigations to the web console's static data file."""

import argparse
import json
from pathlib import Path

from casefile.store import Store


def export(store: Store) -> list[dict]:
    """Every investigated case with its latest result and, if any, human decision."""
    ids = [
        row[0]
        for row in store.db.execute(
            "SELECT case_id FROM events WHERE kind = 'investigation' "
            "GROUP BY case_id ORDER BY MIN(id)"
        )
    ]
    opened = {case_id: store.opened(case_id) for case_id in ids}
    return [
        {
            "id": case_id,
            "opened": opened[case_id][0],
            "model": opened[case_id][1],
            "investigation": store.latest(case_id, "investigation"),
            "decision": store.latest(case_id, "decision"),
        }
        for case_id in ids
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("web/public/cases.json"))
    args = parser.parse_args()
    cases = export(Store())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    metrics = Path("artifacts/eval_metrics.json")
    if metrics.exists():
        args.out.with_name("evaluation.json").write_bytes(metrics.read_bytes())
    args.out.write_text(json.dumps(cases, indent=1), encoding="utf-8")
    print(f"wrote {len(cases)} cases to {args.out}")


if __name__ == "__main__":
    main()
