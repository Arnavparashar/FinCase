import { useEffect, useState } from "react";
import type { Case, Evidence, Verdict } from "./types";

const alertOf = (c: Case) => c.investigation.evidence.find((e) => e.tool === "alert")?.data ?? {};

function Value({ value }: { value: unknown }) {
  if (Array.isArray(value)) {
    return (
      <ul>
        {value.map((item, i) => (
          <li key={i}>
            <Value value={item} />
          </li>
        ))}
      </ul>
    );
  }
  if (value !== null && typeof value === "object") {
    return (
      <dl>
        {Object.entries(value).map(([key, item]) => (
          <div key={key}>
            <dt>{key.replaceAll("_", " ")}</dt>
            <dd>
              <Value value={item} />
            </dd>
          </div>
        ))}
      </dl>
    );
  }
  return <>{String(value)}</>;
}

function Card({ item }: { item: Evidence }) {
  return (
    <details className="card" id={item.evidence_id} open={item.tool !== "transaction_history"}>
      <summary>
        <code>{item.evidence_id}</code> {item.tool.replaceAll("_", " ")}
      </summary>
      <Value value={item.data} />
    </details>
  );
}

export default function App() {
  const [cases, setCases] = useState<Case[] | null>(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(0);
  // Demo decisions stay in the browser; the real audit log is written by the CLI.
  const [decisions, setDecisions] = useState<Record<string, Verdict>>({});

  useEffect(() => {
    fetch("cases.json")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setCases)
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p className="note">Could not load cases: {error}</p>;
  if (!cases) return <p className="note">Loading…</p>;
  if (!cases.length) return <p className="note">No recorded cases yet.</p>;

  const current = cases[selected];
  const { investigation } = current;
  const alert = alertOf(current);
  const decided = decisions[current.id] ?? current.decision?.verdict;

  return (
    <main>
      <nav aria-label="Alert queue">
        <h1>Casefile</h1>
        <p className="note">Recorded investigations of synthetic transactions.</p>
        {cases.map((c, i) => (
          <button key={c.id} aria-current={i === selected} onClick={() => setSelected(i)}>
            <span>
              {String(alertOf(c).amount)} · {String(alertOf(c).category)}
            </span>
            <span className={`tag ${c.investigation.verdict}`}>
              {c.investigation.verdict ?? "no verdict"}
            </span>
          </button>
        ))}
      </nav>
      <section>
        <h2>
          {String(alert.merchant)} — {String(alert.amount)}
        </h2>
        <p>
          Agent verdict:{" "}
          <span className={`tag ${investigation.verdict}`}>{investigation.verdict ?? "none"}</span>
          {investigation.status === "needs_human" && " · failed checks, needs a human"}
        </p>
        <ol>
          {investigation.claims.map((claim, i) => (
            <li key={i}>
              {claim.text}{" "}
              {claim.evidence_ids.map((id) => (
                <a key={id} href={`#${id}`}>
                  {id}
                </a>
              ))}
            </li>
          ))}
        </ol>
        {investigation.problems.length > 0 && (
          <ul className="problems">
            {investigation.problems.map((p, i) => (
              <li key={i}>{p}</li>
            ))}
          </ul>
        )}
        <div className="actions">
          {(["fraud", "legitimate"] as const).map((v) => (
            <button
              key={v}
              aria-pressed={decided === v}
              onClick={() => setDecisions({ ...decisions, [current.id]: v })}
            >
              Mark {v}
            </button>
          ))}
          {decided && <span>Your decision: {decided} (kept in this browser tab only)</span>}
        </div>
        <h3>Evidence</h3>
        {investigation.evidence.map((item) => (
          <Card key={`${current.id}-${item.evidence_id}`} item={item} />
        ))}
        <p className="note">
          {investigation.calls} model calls · {investigation.tokens} tokens ·{" "}
          {investigation.seconds.toFixed(1)} s
        </p>
      </section>
    </main>
  );
}
