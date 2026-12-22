import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { count, money, risk } from "./format.ts";
import { type Filters, highlight, inStatus, NO_FILTERS, search, type Status } from "./search.ts";
import type { Alert } from "./types.ts";

const PAGE_SIZE = 24;
const CHIPS: { status: Status; name: string }[] = [
  { status: "open", name: "Open" },
  { status: "waiting", name: "Needs you" },
  { status: "decided", name: "Decided" },
];

function Marked({ text, q }: { text: string; q: string }) {
  const [before, match, after] = highlight(text, q);
  return (
    <>
      {before}
      {match && <mark>{match}</mark>}
      {after}
    </>
  );
}

const STATUS_NAMES: Record<Alert["status"], string> = {
  new: "Not checked",
  ready_for_human: "Needs you",
  needs_human: "Needs you",
  decided: "Decided",
};

export function Picker(props: {
  alerts: Alert[];
  selected: string | null;
  filters: Filters;
  onFilters: (filters: Filters) => void;
  onSelect: (id: string) => void;
}) {
  const { alerts, filters, onFilters } = props;
  const [active, setActive] = useState(-1);
  const [size, setSize] = useState(PAGE_SIZE);
  const input = useRef<HTMLInputElement>(null);
  const found = search(alerts, filters);
  const shown = found.slice(0, size);
  const filtered = Boolean(filters.q || filters.risk || filters.min);

  useEffect(() => {
    function shortcut(event: globalThis.KeyboardEvent) {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        input.current?.focus();
      }
    }
    addEventListener("keydown", shortcut);
    return () => removeEventListener("keydown", shortcut);
  }, []);

  function change(next: Partial<Filters>) {
    setActive(-1);
    setSize(PAGE_SIZE);
    onFilters({ ...filters, ...next });
  }

  function move(to: number) {
    setActive(to);
    document.getElementById(`case-${to}`)?.scrollIntoView({ block: "nearest" });
  }

  function onKey(event: KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      if (!shown.length) return;
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      move(active < 0 && step < 0 ? shown.length - 1 : (active + step + shown.length) % shown.length);
    } else if (event.key === "Enter") {
      const target = shown[active] ?? (filters.q ? shown[0] : undefined);
      if (target) props.onSelect(target.case_id);
    } else if (event.key === "Escape") {
      event.preventDefault();
      change({ q: "" });
    }
  }

  return (
    <section className="card" aria-labelledby="pick">
      <h2 className="step" id="pick">
        <i aria-hidden="true">2</i>Pick another case
        <span className="keys" aria-hidden="true">
          <kbd>Ctrl</kbd> <kbd>K</kbd>
        </span>
      </h2>
      <input
        ref={input}
        className="search"
        type="search"
        role="combobox"
        aria-expanded={shown.length > 0}
        aria-controls="results"
        aria-activedescendant={active >= 0 ? `case-${active}` : undefined}
        aria-label="Search cases by amount or case ID"
        placeholder="Amount or case ID"
        autoComplete="off"
        maxLength={80}
        value={filters.q}
        onChange={(e) => change({ q: e.target.value })}
        onKeyDown={onKey}
      />
      <div className="chips" role="group" aria-label="Filter by status">
        {CHIPS.map((chip) => (
          <button
            key={chip.status}
            className="chip"
            aria-pressed={filters.status === chip.status}
            onClick={() => change({ status: chip.status })}
          >
            {chip.name} <small>{alerts.filter((a) => inStatus(a, chip.status)).length}</small>
          </button>
        ))}
      </div>
      <details className="plain" open={Boolean(filters.risk || filters.min) || undefined}>
        <summary>More filters</summary>
        <div className="more">
          <label>
            Model risk
            <select value={filters.risk} onChange={(e) => change({ risk: Number(e.target.value) })}>
              {[...new Set([0, 0.5, 0.9, filters.risk])]
                .sort((a, b) => a - b)
                .map((r) => (
                  <option key={r} value={r}>
                    {r ? `${Math.round(r * 100)}% or more` : "Any"}
                  </option>
                ))}
            </select>
          </label>
          <label>
            At least (₹)
            <input
              type="number"
              inputMode="numeric"
              min={0}
              value={filters.min || ""}
              placeholder="0"
              onChange={(e) => change({ min: Math.max(0, Number(e.target.value)) })}
            />
          </label>
        </div>
      </details>
      <p className="muted" role="status">
        {count(found.length, "case")}
        {found.length > 0 && ", biggest expected loss first"}
      </p>
      {found.length === 0 ? (
        <div className="none">
          <p>
            {filtered
              ? "Nothing matches those filters."
              : filters.status === "waiting"
                ? "Nothing is waiting for you."
                : filters.status === "decided"
                  ? "No decisions yet."
                  : "Every case is decided."}
          </p>
          {(filtered || filters.status !== "open") && (
            <button className="pill" onClick={() => change(NO_FILTERS)}>
              Clear filters
            </button>
          )}
        </div>
      ) : (
        <>
          <ul className="cases" id="results" role="listbox" aria-label="Cases">
            {shown.map((a, i) => (
              <li
                key={a.case_id}
                id={`case-${i}`}
                role="option"
                aria-selected={a.case_id === props.selected}
                className={i === active ? "case active" : "case"}
                onClick={() => props.onSelect(a.case_id)}
              >
                <b>
                  <Marked text={money(a.amount)} q={filters.q} />
                </b>
                <span className="muted">
                  {count(a.alerts.length, "payment")} · {risk(a.probability).toLowerCase()} risk
                </span>
                <span className="case-foot">
                  <span className="muted mono">
                    <Marked
                      text={a.case_id.slice(0, Math.max(8, filters.q.trim().length))}
                      q={filters.q}
                    />
                  </span>
                  <span className={`state ${a.status}`}>{STATUS_NAMES[a.status]}</span>
                </span>
              </li>
            ))}
          </ul>
          {found.length > size && (
            <button className="pill more-button" onClick={() => setSize(size + PAGE_SIZE)}>
              Show more
            </button>
          )}
        </>
      )}
    </section>
  );
}
