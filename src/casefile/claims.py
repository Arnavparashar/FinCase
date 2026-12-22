"""Rule-based grounding check for case notes.

It verifies that cited IDs exist and that every number in a claim appears in the cited
evidence. It cannot judge wording, comparisons or invented non-numeric facts.
"""

import re
from dataclasses import dataclass

from casefile.tools import Evidence

NUMBER = re.compile(r"(?<![\w.])\d[\d,]*(?:\.\d+)?")


@dataclass(frozen=True)
class Claim:
    text: str
    evidence_ids: tuple[str, ...]


def _numbers(value) -> list[float]:
    if isinstance(value, bool):
        return []
    if isinstance(value, int | float):
        return [float(value)]
    if isinstance(value, str):
        return [float(n.replace(",", "")) for n in NUMBER.findall(value)]
    if isinstance(value, dict):
        # Key names carry window sizes such as the 24 in "count_24h".
        keys = [float(n) for key in value for n in re.findall(r"\d+", str(key))]
        return keys + [n for item in value.values() for n in _numbers(item)]
    if isinstance(value, list | tuple):
        return [float(len(value))] + [n for item in value for n in _numbers(item)]
    return []


def _contains(known: list[float], stated: float) -> bool:
    return any(abs(stated - value) <= 0.005 for value in known)


def check(claims: list[Claim], evidence: list[Evidence]) -> list[str]:
    """Return one message per problem; an empty list means the note passed."""
    by_id = {item.evidence_id: item for item in evidence}
    problems = []
    for claim in claims:
        missing = [i for i in claim.evidence_ids if i not in by_id]
        if missing or not claim.evidence_ids:
            problems.append(f"bad or missing citation {missing}: {claim.text}")
            continue
        supported = [n for i in claim.evidence_ids for n in _numbers(by_id[i].data)]
        for stated in _numbers(claim.text):
            if _contains(supported, stated):
                continue
            # Say where the number is, so a rewrite can fix a wrong citation.
            holders = [i for i, item in by_id.items() if _contains(_numbers(item.data), stated)]
            hint = f" (it appears in {', '.join(holders)}; cite that)" if holders else ""
            problems.append(f"number {stated:g} not in cited evidence{hint}: {claim.text}")
    return problems
