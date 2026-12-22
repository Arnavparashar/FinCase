# Similar projects: research notes

Researched 2026-12-22 with web search and page reads. This is a sample, not a full survey.
Results quoted from repositories and papers are the authors' own and were not reproduced.

## Summary

- The basic design (cheap screen, LangGraph agents, cited evidence, human approval) already
  exists in several public projects. It will not set Casefile apart.
- What can set it apart: a fair comparison with simple baselines, repeated runs with
  confidence intervals, no leakage, and an honest report.
- The closest project found that its fraud model alone beat its agents on the verdict.
- Sparkov's merchant location is random around the customer's home, so the planned
  geography tool would mostly report noise.

## Open-source projects (README read)

### [DiegoTDDD/fraud-investigation-agents](https://github.com/DiegoTDDD/fraud-investigation-agents) (closest)

LangGraph planner, researcher, reporter and rule-based critic; MCP tools; local 3B model.
MIT licence. 150 synthetic cases.

| System | Verdict right | Verdict and pattern right |
|---|---|---|
| Fraud model alone | 91% | not reported |
| Rules alone | 83% | 79% |
| Single LLM agent | 83% | 43% |
| Agent graph | 83% | 79% |

The graph beat the single agent but was level with plain rules. Its summaries stated only
evidence 82% of the time, against 54% for the single agent. No human approval step is
described.

**Take:** include a rules baseline and a single-call baseline, not only the model.

### [roopchandrika/fraud-investigator](https://github.com/roopchandrika/fraud-investigator)

Kafka, Isolation Forest screen, LangGraph agents on Claude, human approval before blocking,
evals in CI. Reports F1 1.00 and $0.16 per case on a 10-case sample, which the author says is
within noise. No baselines. No licence seen.

**Take:** the feature list alone is common. Small samples cannot support strong claims.

### [brsah/aml-triage-agent](https://github.com/brsah/aml-triage-agent)

Anti-money-laundering triage with a deterministic claim verifier, four-eyes approval, React
frontend. MIT licence. On 28 alerts with a local 3B model, prompt injection succeeded 50%
of the time.

**Take:** delimiting untrusted text is not enough to assume safety; measure it. A rule-based
claim check is worth building, but it misses invented non-numeric claims.

### [ShreyaBatra6/kafka-agent-mesh](https://github.com/ShreyaBatra6/kafka-agent-mesh)

Rules screen payments; two agents communicate through Kafka. Notes that its synthetic data
flatters the rules because both came from the same design.

**Take:** write golden cases independently of the rules they test. Kafka is not needed here.

### Also found, not read

[joy4t/fraud-investigation-agent](https://github.com/joy4t/fraud-investigation-agent),
[Mimshad1999/FraudCopilot](https://github.com/Mimshad1999/FraudCopilot),
[phucvhd/fraud-rag](https://github.com/phucvhd/fraud-rag).

## Papers (abstracts only)

- [Co-Investigator AI](https://arxiv.org/abs/2509.08380): agents draft suspicious activity
  reports, with a privacy guard and a validation agent; humans refine. The abstract gives no
  numbers.
- [Explainable AML triage](https://arxiv.org/abs/2604.19755): retrieval, a structured output
  with citations, and counterfactual checks. Reports PR-AUC 0.75, citation validity 0.98,
  evidence support 0.88. **Take:** a counterfactual check (change one fact, see whether the
  decision changes sensibly) is a cheap, distinctive eval.
- [Operational evidence gaps](https://arxiv.org/abs/2607.13078): a survey reporting that none
  of its 18 fraud sources gives clean per-decision latency, cost or calibration evidence.
  **Take:** reporting all three is a real differentiator.

## Commercial products (search summaries only, vendor claims)

[Unit21](https://www.unit21.ai/products/ai-agent) and others describe agents that gather
evidence and draft narratives while a person makes the filing decision. A
[comparison of vendors](https://www.roe-ai.com/guides/best-ai-agents-for-aml-and-fraud-investigations)
is a starting point. A useful audit record holds the alert, every source queried, cited
evidence, the recommendation, the reviewer's decision and the action log.

## The Sparkov dataset

- The [generator code](https://github.com/namebrandon/Sparkov_Data_Generation/blob/master/datagen_transaction.py)
  draws merchant coordinates uniformly in a box around home (or a travel radius), for fraud
  and legitimate rows alike.
- The same code puts fraud in a one-day window and drops that day's regular transactions.
  A tool could exploit this in a way real data would not allow.
- [datakrdo/credit-card-fraud-detection](https://github.com/datakrdo/credit-card-fraud-detection)
  measured about 76 km home-to-merchant distance in both classes and removed the feature. It
  reports test PR-AUC of about 0.955 with a time split.

## Recommended changes to the plan

1. Drop or demote `check_geo`; confirm with the data check first.
2. Compare four systems: model only, rules only, single LLM call, agent graph.
3. Do not expect agents to beat the model at detection. Judge them on grounded explanation,
   cost and reviewer usefulness, and state that up front.
4. Report confidence intervals, latency, cost and calibration.
5. Add counterfactual checks to the eval set.
6. Consider a second dataset, or a few hand-written scenarios, so results do not rest on
   one simulator.
