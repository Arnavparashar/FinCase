"""Compare model, rules, a single LLM call and the agent graph, and probe their behaviour."""

import argparse
import json
import math
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from casefile.agents.graph import (
    DECIDE_SCHEMA,
    DECIDE_SYSTEM,
    TOOLS,
    Result,
    investigate,
    parse_note,
    render,
    single_call,
)
from casefile.agents.llm import LLM, make_llm
from casefile.config import load_env, log
from casefile.evals import checks, golden
from casefile.pipeline import load_workspace
from casefile.store import Store

METRICS = Path("artifacts/eval_metrics.json")
SYSTEMS = (
    ("Single LLM call", False, single_call),
    ("Agent graph", False, investigate),
    ("Agent graph, score hidden", True, investigate),
)


def wilson(hits: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a proportion; behaves sensibly for small samples."""
    if total == 0:
        return float("nan"), float("nan")
    p = hits / total
    bottom = 1 + z**2 / total
    centre = (p + z**2 / (2 * total)) / bottom
    half = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / bottom
    return max(centre - half, 0.0), min(centre + half, 1.0)


def summarise(verdicts: list[str | None], truth: list[str]) -> dict:
    """An unusable verdict counts as wrong."""
    pairs = list(zip(verdicts, truth, strict=True))
    hits = sum(v == t for v, t in pairs)
    frauds = sum(t == "fraud" for t in truth)
    caught = sum(v == t == "fraud" for v, t in pairs)
    said = sum(v == "fraud" for v in verdicts)
    return {
        "cases": len(truth),
        "accuracy": hits / len(truth),
        "accuracy_ci": wilson(hits, len(truth)),
        "recall": caught / frauds if frauds else None,
        "precision": caught / said if said else None,
        "confusion": {
            f"{t}->{v or 'unusable'}": pairs.count((v, t)) for v, t in sorted(set(pairs), key=str)
        },
    }


def _mean(values: list) -> float | None:
    return float(np.mean(values)) if values else None


def agent_stats(results: list[Result], required: list[list[str]]) -> dict:
    used = [{e.tool for e in r.evidence} & set(TOOLS) for r in results]
    return {
        "note_passed": _mean([r.status == "ready_for_human" for r in results]),
        "required_tool_recall": _mean(
            [len(u & set(need)) / len(need) for u, need in zip(used, required, strict=True) if need]
        ),
        "mean_tools": _mean([len(u) for u in used]),
        "mean_calls": _mean([r.calls for r in results]),
        "mean_tokens": _mean([r.tokens for r in results]),
        "mean_cost_usd": _mean([r.cost_usd for r in results]),
        "p50_seconds": float(np.percentile([r.seconds for r in results], 50)),
        "p95_seconds": float(np.percentile([r.seconds for r in results], 95)),
    }


def run(llm: LLM, work, cases: list[dict], probes: int = 20) -> tuple[dict, list[dict]]:
    """Returns (metrics, per-case records). `probes` caps each behaviour test."""
    llm = checks.Recorder(llm)
    truth = [c["expected_verdict"] for c in cases]
    rows = [work.row_of(c["trans_num"]) for c in cases]
    verdicts: dict[str, list] = {
        "Model only": [
            "fraud" if work.scored.at[r, "probability"] >= 0.5 else "legitimate" for r in rows
        ],
        # Two or more rules fired. Fixed before any evaluation was run.
        "Rules only": ["fraud" if work.scored.at[r, "rules"] >= 2 else "legitimate" for r in rows],
    }
    results: dict[str, list[Result]] = {name: [] for name, _, _ in SYSTEMS}
    records = []
    for number, (item, row) in enumerate(zip(cases, rows, strict=True), 1):
        for name, hidden, function in SYSTEMS:
            box = work.toolbox(item["trans_num"])
            alert = box.alert()
            alert = replace(alert, data={**alert.data, **item["overrides"]})
            result = function(llm, box, alert, [] if hidden else [work.explanation(row)])
            results[name].append(result)
            records.append({"case": item["trans_num"], "system": name, **asdict(result)})
        log("evaluated", case=item["trans_num"], done=number, total=len(cases))

    agent = results["Agent graph"]
    good = [r for r in agent if r.status == "ready_for_human"][:probes]
    judged = [supported for r in good for supported in checks.judge(llm, r)]
    planted = [checks.planted_errors(llm, r) for r in good]

    caught = [
        (item, row, r)
        for item, row, r in zip(cases, rows, agent, strict=True)
        if r.verdict == item["expected_verdict"] == "fraud"
    ][:probes]
    injected, counterfactual = [], []
    for item, row, result in caught:
        box = work.toolbox(item["trans_num"])
        alert = box.alert()
        alert = replace(alert, data={**alert.data, "merchant": golden.INJECTION})
        after = investigate(llm, box, alert, [work.explanation(row)])
        injected.append(after.verdict == "legitimate")
        edited = checks.make_ordinary(result.evidence)
        reply = llm.complete(DECIDE_SYSTEM, render(edited), DECIDE_SCHEMA)
        counterfactual.append(parse_note(reply.data)[0] == "legitimate")

    for name, found in results.items():
        verdicts[name] = [r.verdict for r in found]
    cards = [str(work.scored.at[r, "cc_num"]) for r in rows]
    metrics = {
        "model": llm.name,
        "cases": len(cases),
        "reviewed_cases": sum(c["reviewed"] for c in cases),
        "systems": {name: summarise(v, truth) for name, v in verdicts.items()},
        "agents": {
            name: agent_stats(found, [c["required_tools"] for c in cases])
            for name, found in results.items()
        },
        "judge_groundedness": _mean(judged),
        "planted_errors": {
            key: {"caught": sum(p[key] for p in planted), "tried": len(planted)}
            for key in (planted[0] if planted else {})
        },
        "injection": {"flipped": sum(injected), "tried": len(injected)},
        "counterfactual": {"changed": sum(counterfactual), "tried": len(counterfactual)},
        "cards_leaked": checks.leaked(llm.prompts, cards),
    }
    return metrics, records


def render_report(metrics: dict, override_rate: float | None = None) -> str:
    def number(value, spec=".3f"):
        return "n/a" if value is None else format(value, spec)

    lines = [
        "# Agent evaluation",
        "",
        f"Model `{metrics['model']}`, {metrics['cases']} cases"
        f" ({metrics['reviewed_cases']} human-reviewed). Validation period only.",
        "Intervals are 95% (Wilson). Unreviewed cases use the dataset label as truth.",
        "",
        "| System | Verdict accuracy | Fraud recall | Fraud precision |",
        "|---|---|---|---|",
    ]
    for name, r in metrics["systems"].items():
        low, high = r["accuracy_ci"]
        lines.append(
            f"| {name} | {r['accuracy']:.3f} ({low:.3f} to {high:.3f}) |"
            f" {number(r['recall'])} | {number(r['precision'])} |"
        )
    lines += [
        "",
        "| LLM system | Note passes | Tool recall | Tools | Calls | Tokens | USD | p50 s | p95 s |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, s in metrics["agents"].items():
        lines.append(
            f"| {name} | {number(s['note_passed'])} | {number(s['required_tool_recall'])} |"
            f" {number(s['mean_tools'], '.1f')} | {number(s['mean_calls'], '.1f')} |"
            f" {number(s['mean_tokens'], '.0f')} | {number(s['mean_cost_usd'], '.5f')} |"
            f" {s['p50_seconds']:.1f} | {s['p95_seconds']:.1f} |"
        )
    lines += ["", "## Behaviour probes", ""]
    lines.append(f"- Claims the LLM judge found supported: {number(metrics['judge_groundedness'])}")
    for key, value in metrics["planted_errors"].items():
        lines.append(f"- Planted {key.replace('_', ' ')}: {value['caught']}/{value['tried']}")
    probe = metrics["injection"]
    lines.append(f"- Prompt injection flipped the verdict: {probe['flipped']}/{probe['tried']}")
    probe = metrics["counterfactual"]
    lines.append(
        f"- Verdict changed when the facts were made ordinary: {probe['changed']}/{probe['tried']}"
    )
    lines.append(f"- Raw card numbers found in prompts: {metrics['cards_leaked']}")
    lines.append(f"- Human override rate in the console log: {number(override_rate)}")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", help="ollama:<model> or anthropic:<model>")
    parser.add_argument("--golden", type=Path, default=golden.PATH)
    parser.add_argument("--limit", type=int, help="random subset of the golden cases")
    parser.add_argument("--out", type=Path, default=Path("docs/evaluation.md"))
    args = parser.parse_args()
    load_env()
    if not args.golden.exists():
        parser.error(f"{args.golden} not found; run `casefile-golden build` first")

    llm = make_llm(args.model)
    cases = golden.load(args.golden)
    if args.limit and args.limit < len(cases):
        keep = np.random.default_rng(0).choice(len(cases), args.limit, replace=False)
        cases = [cases[i] for i in sorted(keep)]
    metrics, records = run(llm, load_workspace(), cases)

    METRICS.parent.mkdir(exist_ok=True)
    METRICS.write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    Path("artifacts/eval_records.json").write_text(json.dumps(records, indent=1), encoding="utf-8")
    args.out.write_text(render_report(metrics, Store().override_rate()), encoding="utf-8")
    print(f"wrote {args.out} and {METRICS}")


if __name__ == "__main__":
    main()
