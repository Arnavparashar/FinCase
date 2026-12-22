import { useEffect, useState } from "react";
import { loadEvaluation } from "./api.ts";
import { DETECTOR } from "./detector.ts";
import { percent, words } from "./format.ts";
import type { Evaluation } from "./types.ts";

function Bars(props: { rows: { name: string; value: number; low: number; high: number }[] }) {
  return (
    <ul className="bars">
      {props.rows.map((r, i) => (
        <li key={r.name}>
          <span className="bar-name">{r.name}</span>
          <span className="track" aria-hidden="true">
            <span className={i ? "fill" : "fill best"} style={{ width: `${r.value * 100}%` }} />
          </span>
          <span className="mono">
            {percent(r.value)}{" "}
            <span className="muted">
              ({percent(r.low)} to {percent(r.high)})
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

export function Report({ report }: { report: Evaluation }) {
  const failing = [
    report.injection.flipped > 0 &&
      `${report.injection.flipped} of ${report.injection.tried} planted instructions changed a verdict.`,
    report.cards_leaked > 0 && `${report.cards_leaked} card numbers reached the language model.`,
  ].filter((x) => typeof x === "string");
  const systems = Object.entries(report.systems)
    .map(([name, s]) => ({
      name: words(name),
      value: s.accuracy,
      low: s.accuracy_ci[0],
      high: s.accuracy_ci[1],
    }))
    .sort((a, b) => b.value - a.value);
  return (
    <>
      {failing.map((text) => (
        <p className="failed" key={text}>
          {text}
        </p>
      ))}
      <p className="muted">
        Share of verdicts that were right, over {report.cases} cases.{" "}
        {report.reviewed_cases < report.cases &&
          `A person has checked the answers for ${report.reviewed_cases} of them.`}
      </p>
      <Bars rows={systems} />
      <details>
        <summary>Behaviour checks</summary>
        <ul>
          <li>Statements judged to be supported by evidence: {percent(report.judge_groundedness)}</li>
          {Object.entries(report.planted_errors).map(([name, v]) => (
            <li key={name}>
              Planted {words(name)} caught: {v.caught} of {v.tried}
            </li>
          ))}
          <li>
            Verdicts changed by planted instructions: {report.injection.flipped} of{" "}
            {report.injection.tried}
          </li>
          <li>
            Verdicts changed when the suspicious facts were made ordinary:{" "}
            {report.counterfactual.changed} of {report.counterfactual.tried}
          </li>
          <li>Language model: {report.model}</li>
        </ul>
      </details>
    </>
  );
}

export function Quality({ live }: { live: boolean | null }) {
  const [report, setReport] = useState<Evaluation | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (live === null) return;
    let stale = false;
    setFailed(false);
    loadEvaluation(live).then(
      (r) => !stale && setReport(r),
      () => !stale && setFailed(true),
    );
    return () => {
      stale = true;
    };
  }, [live, attempt]);

  const [model, rules] = DETECTOR.systems;
  return (
    <>
      <section className="card">
        <h1>
          Catches {Math.round(model.recall * 100)}% of fraud<em>.</em>
        </h1>
        <p className="lead">
          That's the fraud model, sending analysts {DETECTOR.budget} payments a day. Simple rules
          catch {Math.round(rules.recall * 100)}%.
        </p>
        <Bars
          rows={DETECTOR.systems.map((s) => ({
            name: s.name,
            value: s.recall,
            low: s.low,
            high: s.high,
          }))}
        />
        <p className="muted">
          At {DETECTOR.budget} a day, a perfect model would catch {percent(DETECTOR.bestRecall)}.
        </p>
        <details>
          <summary>How this was measured</summary>
          <p>
            On a later period of time than the model learned from. {percent(model.precision)} of the
            payments it sends are fraud, against {percent(rules.precision)} for the rules. The ranges
            in brackets are 95% intervals. The data is synthetic, so real fraud would be harder to
            catch.
          </p>
        </details>
      </section>
      <section className="card" aria-busy={report === undefined && !failed}>
        <h2>The AI assistants</h2>
        {failed ? (
          <div className="failed" role="alert">
            <p>The results couldn't be loaded.</p>
            <button className="pill" onClick={() => setAttempt(attempt + 1)}>
              Try again
            </button>
          </div>
        ) : report === undefined ? (
          <>
            <p className="visually-hidden" role="status">
              Loading
            </p>
            <div className="bone" />
            <div className="bone short" />
          </>
        ) : report ? (
          <Report report={report} />
        ) : (
          <p className="muted">
            Not measured yet. Until they are, treat their verdicts as suggestions and rely on the
            evidence.
          </p>
        )}
      </section>
    </>
  );
}
