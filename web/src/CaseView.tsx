import { type ReactNode, type Ref, useId, useRef, useState } from "react";
import { Chart } from "./Chart.tsx";
import { clock, count, day, money, risk, words } from "./format.ts";
import { bars, drivers, evidence, facts, headline, inRupees, lead, timeLeft } from "./insight.ts";
import type { Alert, Case, Verdict } from "./types.ts";

export function Strip(props: { alert: Alert; found: Case | null; onNext: (() => void) | null }) {
  const { alert, found } = props;
  const merchant = found && evidence(found, "alert")?.merchant;
  const left =
    alert.status === "new" || alert.status === "decided" ? null : timeLeft(alert.opened, Date.now());
  return (
    <div className="strip">
      <div className="first">
        <span className="label">Case</span>
        <b title={merchant ? String(merchant) : undefined}>
          {merchant ? String(merchant) : alert.case_id.slice(0, 8)}
        </b>
      </div>
      <div>
        <span className="label">At risk</span>
        <b>{money(alert.amount)}</b>
      </div>
      <div className="extra">
        <span className="label">Payments</span>
        <b>{alert.alerts.length}</b>
      </div>
      <div className="extra">
        <span className="label">Model risk</span>
        <b>{risk(alert.probability)}</b>
      </div>
      {left && (
        <div>
          <span className="label">Time left</span>
          <b className={left.late ? "late" : undefined}>{left.text}</b>
        </div>
      )}
      {props.onNext && (
        <button className="pill" onClick={props.onNext}>
          Next case
        </button>
      )}
    </div>
  );
}

/** A case the agents have not looked at yet. */
export function NewCase(props: {
  alert: Alert;
  headingRef?: Ref<HTMLHeadingElement>;
  running: boolean;
  stopping: boolean;
  stopped: boolean;
  blocked: boolean;
  seconds: number;
  error: ReactNode;
  onInvestigate: () => void;
  onStop: () => void;
  onGoToRunning: () => void;
}) {
  const { alert, running, stopping, seconds } = props;
  const minutes = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
  return (
    <section className="card notice">
      <h1 ref={props.headingRef} tabIndex={-1}>
        Not checked yet<em>.</em>
      </h1>
      <p className="lead">
        <b>{money(alert.amount)}</b> across {count(alert.alerts.length, "flagged payment")} on one
        card. The fraud model puts the risk at <b>{risk(alert.probability).toLowerCase()}</b>.
      </p>
      <div className="actions">
        <button
          className="pill primary"
          disabled={running || props.blocked}
          onClick={props.onInvestigate}
        >
          {running ? `Investigating ${minutes}` : "Investigate"}
        </button>
        {running && (
          <button className="pill" disabled={stopping} onClick={props.onStop}>
            {stopping ? "Stopping" : "Stop"}
          </button>
        )}
        {props.blocked && (
          <button className="pill" onClick={props.onGoToRunning}>
            Go to the running case
          </button>
        )}
      </div>
      <p className="muted" role="status">
        {stopping
          ? "Stopping the assistant."
          : running
            ? "The assistant is gathering evidence and writing a note. This can take a few minutes. You can open other cases while it works."
            : props.blocked
              ? "Another investigation is running. This one can start when it ends."
              : props.stopped
                ? "Stopped. Nothing was saved."
                : "The assistant gathers the evidence and suggests a verdict. You decide."}
      </p>
      {props.error}
    </section>
  );
}

const OPPOSITE: Record<Verdict, Verdict> = { fraud: "legitimate", legitimate: "fraud" };
const ASK: Record<Verdict, string> = { fraud: "Confirm fraud", legitimate: "Confirm legitimate" };
const DISAGREE: Record<Verdict, string> = { fraud: "It's fraud", legitimate: "It's legitimate" };

function Decide(props: {
  suggested: Verdict | null;
  saving: boolean;
  onDecide: (verdict: Verdict, analyst: string, comment: string) => void;
  analyst: string;
  onAnalyst: (name: string) => void;
}) {
  const [comment, setComment] = useState("");
  const [missing, setMissing] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const id = useId();

  function submit(verdict: Verdict) {
    if (!props.analyst.trim()) {
      setMissing(true);
      field.current?.focus();
      return;
    }
    props.onDecide(verdict, props.analyst.trim(), comment.trim());
  }

  const first = props.suggested ?? "fraud";
  return (
    <>
      <div className="actions">
        <button
          className={props.suggested ? "pill primary" : "pill"}
          disabled={props.saving}
          onClick={() => submit(first)}
        >
          {props.saving ? "Saving" : props.suggested ? ASK[first] : DISAGREE.fraud}
        </button>
        <button className="pill" disabled={props.saving} onClick={() => submit(OPPOSITE[first])}>
          {DISAGREE[OPPOSITE[first]]}
        </button>
      </div>
      <div className="sign">
        <label htmlFor={`${id}-name`}>Your name</label>
        <input
          id={`${id}-name`}
          ref={field}
          value={props.analyst}
          maxLength={80}
          autoComplete="name"
          aria-invalid={missing || undefined}
          aria-describedby={missing ? `${id}-missing` : undefined}
          onChange={(e) => {
            props.onAnalyst(e.target.value);
            setMissing(false);
          }}
        />
        {missing && (
          <span className="late" id={`${id}-missing`} role="alert">
            Add your name. It's recorded with the decision.
          </span>
        )}
      </div>
      <details className="plain">
        <summary>Add a comment</summary>
        <label className="visually-hidden" htmlFor={`${id}-comment`}>
          Comment
        </label>
        <textarea
          id={`${id}-comment`}
          rows={3}
          maxLength={2000}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
        />
      </details>
    </>
  );
}

export function CaseView(props: {
  found: Case;
  live: boolean;
  headingRef?: Ref<HTMLHeadingElement>;
  saving: boolean;
  error: ReactNode;
  analyst: string;
  onAnalyst: (name: string) => void;
  onDecide: (verdict: Verdict, analyst: string, comment: string) => void;
  onNext: (() => void) | null;
}) {
  const { found } = props;
  const { investigation, decision } = found;
  const [changing, setChanging] = useState(false);
  const chart = bars(found);
  const reasons = facts(found);
  const why = drivers(found);
  const failed = investigation.status === "needs_human";
  const review = investigation.steps.filter((s) => s.step === "review").at(-1)?.output as
    | { approved?: boolean }
    | null
    | undefined;
  const settled = decision && !changing;

  return (
    <>
      <section className="card hero">
        <div>
          <h1 ref={props.headingRef} tabIndex={-1}>
            {settled
              ? decision.verdict === "fraud"
                ? "Marked as fraud"
                : "Marked legitimate"
              : headline(investigation.verdict)}
            <em>.</em>
          </h1>
          <p className="lead">{lead(found)}</p>
          {settled ? (
            <>
              <p className="hint ok" role="status">
                {!investigation.verdict
                  ? "Saved."
                  : decision.override
                  ? "Saved. You disagreed with the assistant."
                  : "Saved. You agreed with the assistant."}
                {!props.live && " In this demo it's kept in this tab only."}
              </p>
              {decision.comment && <blockquote>{decision.comment}</blockquote>}
              <div className="actions">
                {props.onNext && (
                  <button className="pill primary" onClick={props.onNext}>
                    Next case
                  </button>
                )}
                <button className="pill" onClick={() => setChanging(true)}>
                  Change decision
                </button>
              </div>
            </>
          ) : (
            <>
              {failed && (
                <p className="hint">
                  {investigation.verdict
                    ? "The assistant's note didn't pass its checks. Judge from the numbers."
                    : "The assistant couldn't reach a verdict. Judge from the numbers."}
                </p>
              )}
              <Decide
                suggested={investigation.verdict}
                saving={props.saving}
                analyst={props.analyst}
                onAnalyst={props.onAnalyst}
                onDecide={(verdict, analyst, comment) => {
                  setChanging(false);
                  props.onDecide(verdict, analyst, comment);
                }}
              />
            </>
          )}
          {props.error}
        </div>
        <Chart {...chart} />
      </section>

      <section className="card">
        <h2 className="step">
          <i aria-hidden="true">1</i>The evidence
        </h2>
        {reasons.length ? (
          <dl className="stats">
            {reasons.map((f) => (
              <div className="stat" key={f.label}>
                <dt className="label">{f.label}</dt>
                <dd>
                  <strong>{f.value}</strong>
                  <span className="muted">{f.detail}</span>
                </dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="muted">The assistant gathered no figures for this case.</p>
        )}

        <details open={!failed}>
          <summary>The assistant's note{failed && " (didn't pass its checks)"}</summary>
          {investigation.claims.length ? (
            <ul>
              {investigation.claims.map((claim, i) => (
                <li key={i}>
                  {inRupees(claim.text)}{" "}
                  <span className="muted mono">{claim.evidence_ids.join(", ")}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">It didn't produce a usable note.</p>
          )}
          {investigation.problems.length > 0 && (
            <>
              <h3>What failed</h3>
              <ul className="late">
                {investigation.problems.map((p, i) => (
                  <li key={i}>{inRupees(p)}</li>
                ))}
              </ul>
            </>
          )}
          <p className="muted">
            {review
              ? review.approved
                ? "A second assistant reviewed it and agreed."
                : "A second assistant reviewed it and objected."
              : "It wasn't reviewed by the second assistant."}
          </p>
        </details>

        {chart.bars.length > 1 && (
          <details>
            <summary>Recent payments</summary>
            <div className="scroll" tabIndex={0} role="group" aria-label="Recent payments table">
              <table>
                <thead>
                  <tr>
                    <th>When</th>
                    <th>Merchant</th>
                    <th className="right">Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {chart.bars.toReversed().map((b, i) => (
                    <tr key={i}>
                      <td>
                        {day(b.time)} {clock(b.time)}
                      </td>
                      <td>
                        {b.merchant}
                        {b.current && <span className="muted"> (this payment)</span>}
                      </td>
                      <td className="right mono">{money(b.amount)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        )}

        <details>
          <summary>Advanced</summary>
          {why.length > 0 && (
            <>
              <h3>What moved the fraud model most</h3>
              <ul>
                {why.map((d) => (
                  <li key={d.name}>
                    {d.name} <span className="muted">{d.raises ? "raised" : "lowered"} the risk</span>
                  </li>
                ))}
              </ul>
            </>
          )}
          <h3>What the assistant did</h3>
          <p className="muted">
            {found.model} · {count(investigation.steps.length, "step")} ·{" "}
            {investigation.seconds.toFixed(0)} s · {count(investigation.tokens, "token")} · US$
            {investigation.cost_usd.toFixed(4)}
          </p>
          {investigation.steps.map((step, i) => (
            <details className="nested" key={i}>
              <summary>
                {i + 1}. {words(step.step)}{" "}
                <span className="muted">{step.seconds.toFixed(1)} s</span>
              </summary>
              <pre tabIndex={0}>{JSON.stringify(step.output, null, 2)}</pre>
            </details>
          ))}
          <h3>Case ID</h3>
          <p className="mono">{found.id}</p>
        </details>
      </section>
    </>
  );
}
