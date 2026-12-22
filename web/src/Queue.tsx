import { useState } from "react";
import { money } from "./format";
import type { Alert } from "./types";

const SLA_HOURS = 24;

function Sla({ alert }: { alert: Alert }) {
  // New alerts have no open investigation, so no clock is running yet.
  if (alert.status === "new" || alert.status === "decided") return null;
  const left = SLA_HOURS - (Date.now() - Date.parse(alert.opened)) / 3_600_000;
  if (Number.isNaN(left)) return null;
  return (
    <span className={left < 0 ? "late" : "note"}>
      {left < 0 ? `SLA breached ${Math.floor(-left)}h ago` : `${Math.floor(left)}h left`}
    </span>
  );
}

export function Queue(props: {
  alerts: Alert[];
  selected: string | null;
  onSelect: (id: string) => void;
}) {
  const [status, setStatus] = useState("all");
  const [minRisk, setMinRisk] = useState(0);
  const [minAmount, setMinAmount] = useState(0);
  const shown = props.alerts.filter(
    (a) =>
      (status === "all" || a.status === status) &&
      a.probability >= minRisk &&
      a.amount >= minAmount,
  );
  return (
    <>
      <div className="filters">
        <label>
          Status
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            {["all", "new", "ready_for_human", "needs_human", "decided"].map((s) => (
              <option key={s} value={s}>
                {s.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label>
          Min risk
          <select value={minRisk} onChange={(e) => setMinRisk(Number(e.target.value))}>
            {[0, 0.5, 0.9].map((r) => (
              <option key={r} value={r}>
                {r * 100}%
              </option>
            ))}
          </select>
        </label>
        <label>
          Min amount
          <input
            type="number"
            min={0}
            value={minAmount}
            onChange={(e) => setMinAmount(Number(e.target.value))}
          />
        </label>
      </div>
      <p className="note count">
        {shown.length} of {props.alerts.length} cases, by expected loss
      </p>
      <div className="list">
        {shown.map((a) => (
          <button
            key={a.case_id}
            className="row"
            aria-current={a.case_id === props.selected}
            onClick={() => props.onSelect(a.case_id)}
          >
            <strong>{money(a.amount)}</strong>
            <span className={`pill ${a.status}`}>{a.status.replaceAll("_", " ")}</span>
            <span className="note">
              {a.alerts.length} {a.alerts.length === 1 ? "alert" : "alerts"} ·{" "}
              {Math.round(a.probability * 100)}% risk
            </span>
            <Sla alert={a} />
            <span className="meter" aria-hidden>
              <i style={{ width: `${a.probability * 100}%` }} />
            </span>
          </button>
        ))}
      </div>
    </>
  );
}
