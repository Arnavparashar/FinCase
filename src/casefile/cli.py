"""Investigate alerts, then approve or override them."""

import argparse
import json

from casefile.agents.graph import investigate
from casefile.agents.llm import OllamaLLM
from casefile.pipeline import load_workspace
from casefile.store import Store
from casefile.tools import Toolbox


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("investigate", help="run the agents on alerts")
    run.add_argument("--limit", type=int, default=5)
    run.add_argument("--model", default="qwen2.5:7b")
    commands.add_parser("queue", help="cases waiting for a human")
    commands.add_parser("show", help="one case").add_argument("case_id")
    decide = commands.add_parser("decide", help="record your verdict")
    decide.add_argument("case_id")
    decide.add_argument("verdict", choices=["fraud", "legitimate"])
    decide.add_argument("--analyst", required=True)
    decide.add_argument("--comment", default="")
    args = parser.parse_args()
    store = Store()

    if args.command == "investigate":
        work = load_workspace()
        llm = OllamaLLM(args.model)
        top = work.cases.sort_values("score", ascending=False).head(args.limit)
        for row, case in top.iterrows():
            box = Toolbox(work.history, case["trans_num"])
            result = investigate(llm, box, box.alert(), [work.explanation(row)])
            store.record_investigation(case["trans_num"], llm.name, result)
            print(f"{case['trans_num']}  {result.verdict}  {result.status}")
    elif args.command == "queue":
        for case_id in store.queue():
            found = store.latest(case_id, "investigation")
            print(f"{case_id}  {found['verdict']}  {found['status']}")
    elif args.command == "show":
        print(json.dumps(store.latest(args.case_id, "investigation"), indent=2))
    else:
        store.record_decision(args.case_id, args.analyst, args.verdict, args.comment)
        print("recorded")


if __name__ == "__main__":
    main()
