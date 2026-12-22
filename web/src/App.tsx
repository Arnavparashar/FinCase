import { useEffect, useState } from "react";
import { isLive, loadCase, loadQueue, runInvestigation, sendDecision } from "./api";
import { CaseView } from "./CaseView";
import { Dashboard } from "./Dashboard";
import { Queue } from "./Queue";
import type { Alert, Case, Verdict } from "./types";

export default function App() {
  const [live, setLive] = useState<boolean | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [recorded, setRecorded] = useState<Case[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [found, setFound] = useState<Case | null>(null);
  const [page, setPage] = useState<"queue" | "evaluation">("queue");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    isLive().then(async (value) => {
      setLive(value);
      try {
        const queue = await loadQueue(value);
        setAlerts(queue.alerts);
        setRecorded(queue.recorded);
      } catch (e) {
        setError((e as Error).message);
      }
    });
  }, []);

  async function run(work: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await work();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const refresh = async () => setAlerts((await loadQueue(true)).alerts);

  function select(id: string) {
    setSelected(id);
    setFound(null);
    setError("");
    const status = alerts.find((a) => a.case_id === id)?.status;
    if (!live) setFound(recorded.find((c) => c.id === id) ?? null);
    else if (status !== "new") run(async () => setFound(await loadCase(id)));
  }

  function decide(verdict: Verdict, analyst: string, comment: string) {
    if (!found) return;
    if (live) {
      run(async () => {
        setFound(await sendDecision(found.id, verdict, analyst, comment));
        await refresh();
      });
      return;
    }
    const override = verdict !== found.investigation.verdict;
    const updated = { ...found, decision: { verdict, override, comment } };
    setFound(updated);
    setRecorded(recorded.map((c) => (c.id === updated.id ? updated : c)));
    setAlerts(alerts.map((a) => (a.case_id === updated.id ? { ...a, status: "decided" } : a)));
  }

  if (live === null) return <p className="note">Loading…</p>;

  const waiting = alerts.filter((a) => a.status !== "decided" && a.status !== "new").length;

  return (
    <div className="app">
      <header>
        <h1>Casefile</h1>
        <div className="tabs" role="tablist">
          {(["queue", "evaluation"] as const).map((name) => (
            <button key={name} role="tab" aria-selected={page === name} onClick={() => setPage(name)}>
              {name}
            </button>
          ))}
        </div>
        <span className="note">
          {live ? "Live" : "Demo: recorded cases, decisions stay in this tab"} · synthetic data
        </span>
      </header>
      <div className={page === "queue" ? "body" : "body single"}>
        {page === "queue" && (
          <aside aria-label="Alert queue">
            <Queue alerts={alerts} selected={selected} onSelect={select} />
          </aside>
        )}
        <section aria-busy={busy}>
          {error && <p className="late">{error}</p>}
          {page === "evaluation" ? (
            <Dashboard live={live} />
          ) : found ? (
            <CaseView
              key={found.id}
              found={found}
              queued={alerts.find((a) => a.case_id === found.id)}
              onDecide={decide}
            />
          ) : selected && live ? (
            <div className="empty">
              <p className="note">This case has not been investigated yet.</p>
              <button
                className="primary"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    setFound(await runInvestigation(selected));
                    await refresh();
                  })
                }
              >
                {busy ? "Agents are working…" : "Investigate this case"}
              </button>
            </div>
          ) : (
            <div className="empty">
              <h2>{alerts.length ? "Select a case" : "No recorded cases yet"}</h2>
              <p className="note">
                {alerts.length} open cases · {waiting} awaiting your decision
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
