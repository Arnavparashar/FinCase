"""Investigate alerts, then approve or override them."""

import argparse
import json

from casefile.agents.graph import investigate
from casefile.agents.llm import make_llm
from casefile.config import load_env, log
from casefile.pipeline import load_workspace
from casefile.store import Store
from casefile.triage import triage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("investigate", help="run the agents on alerts")
    run.add_argument("--limit", type=int, default=5)
    run.add_argument("--model", help="ollama:<model> or anthropic:<model>")
    commands.add_parser("queue", help="cases waiting for a human")
    commands.add_parser("show", help="one case").add_argument("case_id")
    decide = commands.add_parser("decide", help="record your verdict")
    decide.add_argument("case_id")
    decide.add_argument("verdict", choices=["fraud", "legitimate"])
    decide.add_argument("--analyst", required=True)
    decide.add_argument("--comment", default="")
    args = parser.parse_args()
    load_env()
    store = Store()

    if args.command == "investigate":
        work = load_workspace()
        llm = make_llm(args.model)
        for found in triage(work.cases)[: args.limit]:
            row = work.row_of(found["case_id"])
            box = work.toolbox(found["case_id"])
            result = investigate(llm, box, box.alert(), [work.explanation(row)])
            store.record_investigation(found["case_id"], llm.name, result)
            log("investigated", case=found["case_id"], status=result.status, tokens=result.tokens)
            print(f"{found['case_id']}  {result.verdict}  {result.status}")
    elif args.command == "queue":
        for case_id in store.queue():
            found = store.latest(case_id, "investigation")
            print(f"{case_id}  {found['verdict']}  {found['status']}")
    elif args.command == "show":
        found = store.latest(args.case_id, "investigation")
        if found is None:
            parser.exit(1, f"no investigation for case {args.case_id}\n")
        print(json.dumps(found, indent=2))
    else:
        try:
            store.record_decision(args.case_id, args.analyst, args.verdict, args.comment)
        except (KeyError, ValueError) as error:
            parser.exit(1, f"{error.args[0]}\n")
        print("recorded")


if __name__ == "__main__":
    main()
