import { useState } from "react";
import { money } from "./format";
import type { Alert, Case, Evidence, Verdict } from "./types";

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
  queued?: Alert;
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

  const probability = investigation.evidence.find((e) => e.tool === "model_explanation")?.data
    .fraud_probability;
  const grouped = props.queued?.alerts.length ?? 1;

  return (
    <>
      <h2>{String(alert.merchant)}</h2>
      <p className="note">
        {String(alert.card)} · {String(alert.category).replaceAll("_", " ")} · {String(alert.time)}
        {grouped > 1 &&
          ` · lead alert of ${grouped} on this card, ${money(props.queued!.amount)} in total`}
      </p>
      <div className="stats">
        <div className="stat">
          <span className="note">This transaction</span>
          <b>{money(Number(alert.amount))}</b>
        </div>
        <div className="stat">
          <span className="note">Model risk</span>
          <b>{probability === undefined ? "hidden" : `${Math.round(Number(probability) * 100)}%`}</b>
        </div>
        <div className="stat">
          <span className="note">Agent verdict</span>
          <b className={investigation.verdict === "fraud" ? "late" : undefined}>
            {investigation.verdict ?? "none"}
          </b>
        </div>
        <div className="stat">
          <span className="note">Checks</span>
          <b className={investigation.status === "needs_human" ? "late" : undefined}>
            {investigation.status === "needs_human" ? "Failed" : "Passed"}
          </b>
          <span className="note">
            {review ? (review.approved ? "reviewer approved" : "reviewer objected") : "not reviewed"}
          </span>
        </div>
      </div>
      <div className="tabs" role="tablist">
        {(["note", "trace"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}>
            {t === "note" ? "Case note" : "Agent trace"}
          </button>
        ))}
      </div>
      {tab === "trace" ? (
        <div className="stack">
          <Trace found={found} />
        </div>
      ) : (
        <div className="columns">
          <div className="stack">
            <div className="card">
              <h3>Case note</h3>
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
            </div>
            {investigation.problems.length > 0 && (
              <details className="card late">
                <summary>Why the checks failed ({investigation.problems.length})</summary>
                <ul>
                  {investigation.problems.map((p, i) => (
                    <li key={i}>{p}</li>
                  ))}
                </ul>
              </details>
            )}
            <div className="card stack">
              <h3>Your decision</h3>
              <label>
                Analyst
                <input value={analyst} onChange={(e) => setAnalyst(e.target.value)} />
              </label>
              <label>
                Comment
                <textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} />
              </label>
              <div className="actions">
                {investigation.verdict && (
                  <button
                    className="primary"
                    onClick={() => props.onDecide(investigation.verdict!, analyst, comment)}
                  >
                    Approve: {investigation.verdict}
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
                  Recorded: <span className={`pill ${decision.verdict}`}>{decision.verdict}</span>
                  {decision.override && " (override)"} {decision.comment}
                </p>
              )}
            </div>
          </div>
          <div className="stack">
            <h3>Evidence</h3>
            {investigation.evidence.map((item) => (
              <Card key={item.evidence_id} item={item} />
            ))}
          </div>
        </div>
      )}
    </>
  );
}
