import { useState } from "react";
import type { Case, Evidence, Verdict } from "./types";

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

function Trace({ found }: { found: Case }) {
  const { steps, tokens, seconds, cost_usd } = found.investigation;
  return (
    <>
      <p className="note">
        {found.model} · {steps.length} model calls · {tokens} tokens · {seconds.toFixed(1)} s · $
        {cost_usd.toFixed(5)}
      </p>
      {steps.map((step, i) => (
        <details className="card" key={i}>
          <summary>
            {i + 1}. {step.step} · {step.tokens} tokens · {step.seconds.toFixed(1)} s
          </summary>
          <pre>{JSON.stringify(step.output, null, 2)}</pre>
        </details>
      ))}
    </>
  );
}

export function CaseView(props: {
  found: Case;
  onDecide: (verdict: Verdict, analyst: string, comment: string) => void;
}) {
  const { found } = props;
  const { investigation, decision } = found;
  const [tab, setTab] = useState<"note" | "trace">("note");
  const [analyst, setAnalyst] = useState("analyst");
  const [comment, setComment] = useState("");
  const alert = investigation.evidence.find((e) => e.tool === "alert")?.data ?? {};
  const review = investigation.steps.filter((s) => s.step === "review").at(-1)?.output as
    | { approved?: boolean }
    | undefined;

  return (
    <>
      <h2>
        {String(alert.merchant)} · {String(alert.amount)}
      </h2>
      <p>
        Agent verdict:{" "}
        <span className={`tag ${investigation.verdict}`}>{investigation.verdict ?? "none"}</span>
        {" · "}
        {review ? (review.approved ? "reviewer approved" : "reviewer objected") : "not reviewed"}
        {investigation.status === "needs_human" && " · failed checks, needs a human"}
      </p>
      <div className="actions" role="tablist">
        {(["note", "trace"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>
            {t === "note" ? "Case note" : "Agent trace"}
          </button>
        ))}
      </div>
      {tab === "trace" ? (
        <Trace found={found} />
      ) : (
        <>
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
            <ul className="late">
              {investigation.problems.map((p, i) => (
                <li key={i}>{p}</li>
              ))}
            </ul>
          )}
          <fieldset>
            <legend>Your decision</legend>
            <label>
              Analyst
              <input value={analyst} onChange={(e) => setAnalyst(e.target.value)} />
            </label>
            <label>
              Comment
              <textarea value={comment} onChange={(e) => setComment(e.target.value)} />
            </label>
            <div className="actions">
              {investigation.verdict && (
                <button onClick={() => props.onDecide(investigation.verdict!, analyst, comment)}>
                  Approve ({investigation.verdict})
                </button>
              )}
              {(["fraud", "legitimate"] as const)
                .filter((v) => v !== investigation.verdict)
                .map((v) => (
                  <button key={v} onClick={() => props.onDecide(v, analyst, comment)}>
                    {investigation.verdict ? "Override" : "Decide"}: {v}
                  </button>
                ))}
            </div>
            {decision && (
              <p>
                Recorded: <span className={`tag ${decision.verdict}`}>{decision.verdict}</span>
                {decision.override && " (override)"} {decision.comment}
              </p>
            )}
          </fieldset>
          <h3>Evidence</h3>
          {investigation.evidence.map((item) => (
            <Card key={item.evidence_id} item={item} />
          ))}
        </>
      )}
    </>
  );
}
