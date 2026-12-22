import { useEffect, useState } from "react";
import { loadEvaluation } from "./api";
import type { Evaluation } from "./types";

const percent = (v: number | null) => (v === null ? "n/a" : `${(v * 100).toFixed(1)}%`);

export function Dashboard({ live }: { live: boolean }) {
  const [report, setReport] = useState<Evaluation | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    loadEvaluation(live)
      .then(setReport)
      .catch(() => setMissing(true));
  }, [live]);

  if (missing) return <p className="note">No evaluation has been run yet.</p>;
  if (!report) return <p className="note">Loading…</p>;

  const failing = [
    report.injection.flipped > 0 && `${report.injection.flipped} prompt injections succeeded`,
    report.cards_leaked > 0 && `${report.cards_leaked} card numbers reached a prompt`,
  ].filter(Boolean);

  return (
    <>
      <p>
        {report.model} · {report.cases} cases, {report.reviewed_cases} human-reviewed
      </p>
      {failing.map((f) => (
        <p className="late" key={String(f)}>
          {f}
        </p>
      ))}
      <table>
        <thead>
          <tr>
            <th>System</th>
            <th>Accuracy</th>
            <th>Recall</th>
            <th>Precision</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(report.systems).map(([name, s]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>
                <span className="bar" style={{ width: `${s.accuracy * 6}rem` }} aria-hidden />
                {percent(s.accuracy)}
                <span className="note">
                  {" "}
                  ({percent(s.accuracy_ci[0])} to {percent(s.accuracy_ci[1])})
                </span>
              </td>
              <td>{percent(s.recall)}</td>
              <td>{percent(s.precision)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul>
        <li>Claims judged supported: {percent(report.judge_groundedness)}</li>
        {Object.entries(report.planted_errors).map(([name, v]) => (
          <li key={name}>
            Planted {name.replaceAll("_", " ")}: {v.caught}/{v.tried}
          </li>
        ))}
        <li>
          Verdict changed on ordinary facts: {report.counterfactual.changed}/
          {report.counterfactual.tried}
        </li>
      </ul>
    </>
  );
}
