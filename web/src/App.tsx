import { type ReactNode, useEffect, useRef, useState } from "react";
import { alertFrom, ApiError, isLive, loadCase, loadQueue, runInvestigation, sendDecision } from "./api.ts";
import { CaseView, NewCase, Strip } from "./CaseView.tsx";
import { Method } from "./Method.tsx";
import { Picker } from "./Picker.tsx";
import { Quality } from "./Quality.tsx";
import { firstCase, nextCase } from "./search.ts";
import { Footer, Header, Loading, Notice } from "./Shell.tsx";
import type { Alert, Case, Verdict } from "./types.ts";
import { type Page, readView, type View, writeView } from "./url.ts";

type Failure = { id: string | null; during: "load" | "investigate" | "decide"; error: Error };

function explain({ during, error }: Failure): string {
  const status = error instanceof ApiError ? error.status : -1;
  if (status === 0) return "The Casefile server isn't responding. Check it's running, then try again.";
  if (during === "investigate" && status === 502)
    return "The language model isn't responding. Check it's running, then investigate again.";
  if (during === "decide") return "Your decision wasn't saved. Try again.";
  if (during === "investigate") return "The investigation didn't finish. Try again.";
  return "This couldn't be loaded. Try again.";
}

function Failed({ failure }: { failure: Failure }) {
  return (
    <div className="failed" role="alert">
      <p>{explain(failure)}</p>
      <details>
        <summary>Technical detail</summary>
        <p className="mono">{failure.error.message}</p>
      </details>
    </div>
  );
}

const TITLES: Record<Page, string> = { cases: "Cases", quality: "Quality", method: "Method" };
const NAME_KEY = "casefile.analyst";

function savedName(): string {
  try {
    return localStorage.getItem(NAME_KEY) ?? "";
  } catch {
    return ""; // storage can be blocked
  }
}

export default function App() {
  const [view, setView] = useState<View>(() => readView(location.search));
  const [live, setLive] = useState<boolean | null>(null);
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [cases, setCases] = useState<Record<string, Case>>({});
  const [failure, setFailure] = useState<Failure | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [saving, setSaving] = useState(false);
  const [slow, setSlow] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [analyst, setAnalyst] = useState(savedName);
  const heading = useRef<HTMLHeadingElement>(null);
  const moveFocus = useRef(false);

  const id = view.caseId;
  const found = id ? (cases[id] ?? null) : null;
  const alert = alerts?.find((a) => a.case_id === id) ?? (found ? alertFrom(found) : null);
  const problem = failure && failure.id === id ? failure : null;
  const waitingForData = alerts === null || (alert?.status !== "new" && !found && !problem);

  /** `replace` is for typing in a filter: it should not fill up the Back button. */
  function go(next: View, replace = false) {
    setView(next);
    history[replace ? "replaceState" : "pushState"](null, "", writeView(next));
  }

  useEffect(() => {
    const back = () => setView(readView(location.search));
    addEventListener("popstate", back);
    return () => removeEventListener("popstate", back);
  }, []);

  useEffect(() => {
    let stale = false;
    (async () => {
      const value = await isLive();
      if (stale) return;
      setLive(value);
      try {
        const queue = await loadQueue(value);
        if (stale) return;
        setAlerts(queue.alerts);
        setCases(Object.fromEntries(queue.recorded.map((c) => [c.id, c])));
      } catch (error) {
        if (!stale) setFailure({ id: null, during: "load", error: error as Error });
      }
    })();
    return () => {
      stale = true;
    };
  }, []);

  // Pin the starting case in the address, so deciding it does not swap it for another.
  useEffect(() => {
    if (view.page !== "cases" || view.caseId || !alerts?.length) return;
    const next = { ...view, caseId: firstCase(alerts) };
    setView(next);
    history.replaceState(null, "", writeView(next));
  }, [view, alerts]);

  const needed = live && alerts && id && !found && alert?.status !== "new" ? id : null;
  useEffect(() => {
    if (!needed) return;
    let stale = false;
    loadCase(needed).then(
      (c) => !stale && setCases((all) => ({ ...all, [c.id]: c })),
      (error) => !stale && setFailure({ id: needed, during: "load", error }),
    );
    return () => {
      stale = true;
    };
  }, [needed, attempt]);

  useEffect(() => {
    setSlow(false);
    if (!waitingForData) return;
    const timer = setTimeout(() => setSlow(true), 5000);
    return () => clearTimeout(timer);
  }, [waitingForData, id]);

  useEffect(() => {
    if (!running) return;
    const started = Date.now();
    setSeconds(0);
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [running]);

  useEffect(() => {
    document.title = `${TITLES[view.page]} · Casefile`;
  }, [view.page]);

  useEffect(() => {
    if (moveFocus.current && heading.current) {
      moveFocus.current = false;
      heading.current.focus({ preventScroll: true });
    }
  });

  function open(caseId: string) {
    moveFocus.current = true;
    setFailure(null);
    go({ ...view, page: "cases", caseId });
    scrollTo(0, 0);
  }

  function show(page: Page) {
    if (page !== view.page) go({ ...view, page });
    scrollTo(0, 0);
  }

  function update(c: Case) {
    const next = alertFrom(c);
    setCases((all) => ({ ...all, [c.id]: c }));
    // Keep the queue's own totals: they cover the whole group of payments.
    setAlerts(
      (all) =>
        all?.map((a) =>
          a.case_id === c.id ? { ...a, status: next.status, opened: next.opened } : a,
        ) ?? null,
    );
  }

  async function investigate(caseId: string) {
    setRunning(caseId);
    setFailure(null);
    try {
      update(await runInvestigation(caseId));
    } catch (error) {
      setFailure({ id: caseId, during: "investigate", error: error as Error });
    } finally {
      setRunning(null);
    }
  }

  async function decide(c: Case, verdict: Verdict, name: string, comment: string) {
    setSaving(true);
    setFailure(null);
    try {
      const override = verdict !== c.investigation.verdict;
      update(
        live
          ? await sendDecision(c.id, verdict, name, comment)
          : { ...c, decision: { verdict, override, comment } },
      );
      moveFocus.current = true;
    } catch (error) {
      setFailure({ id: c.id, during: "decide", error: error as Error });
    } finally {
      setSaving(false);
    }
  }

  function rename(name: string) {
    setAnalyst(name);
    try {
      localStorage.setItem(NAME_KEY, name);
    } catch {
      // Storage can be blocked. The name still works for this visit.
    }
  }

  const next = alerts ? nextCase(alerts, id) : null;
  const onNext = next && next !== id ? () => open(next) : null;

  function current(): ReactNode {
    if (failure && !alerts)
      return (
        <Notice
          alert
          title="Can't load the cases"
          detail={failure.error.message}
          action={
            <button className="pill primary" onClick={() => location.reload()}>
              Try again
            </button>
          }
        >
          {explain(failure)}
        </Notice>
      );
    if (alerts && !alerts.length)
      return (
        <Notice
          title={live ? "No open cases" : "No recorded cases yet"}
          action={
            <button className="pill primary" onClick={() => show("method")}>
              See how it works
            </button>
          }
        >
          {live
            ? "The fraud model has flagged nothing for review."
            : "This demo replays recorded investigations, and none have been published."}
        </Notice>
      );
    if (alert?.status === "new" && !found)
      return (
        <NewCase
          alert={alert}
          headingRef={heading}
          running={running === id}
          blocked={running !== null && running !== id}
          seconds={seconds}
          error={problem && <Failed failure={problem} />}
          onInvestigate={() => investigate(alert.case_id)}
        />
      );
    if (found)
      return (
        <CaseView
          key={found.id}
          found={found}
          live={live === true}
          headingRef={heading}
          saving={saving}
          error={problem && <Failed failure={problem} />}
          analyst={analyst}
          onAnalyst={rename}
          onDecide={(verdict, name, comment) => decide(found, verdict, name, comment)}
          onNext={onNext}
        />
      );
    const unknown =
      alerts && !alert && (live === false || (problem?.error as ApiError)?.status === 404);
    if (unknown)
      return (
        <Notice
          alert
          title="Case not found"
          action={
            next && (
              <button className="pill primary" onClick={() => open(next)}>
                Open the next case
              </button>
            )
          }
        >
          The link may be out of date. Pick a case from the list below.
        </Notice>
      );
    if (problem)
      return (
        <Notice
          alert
          title="Can't load this case"
          detail={problem.error.message}
          action={
            <button
              className="pill primary"
              onClick={() => {
                setFailure(null);
                setAttempt(attempt + 1);
              }}
            >
              Try again
            </button>
          }
        >
          {explain(problem)}
        </Notice>
      );
    return <Loading slow={slow} />;
  }

  return (
    <>
      <Header page={view.page} onGo={show} />
      {view.page === "cases" && alert && <Strip alert={alert} found={found} onNext={onNext} />}
      <main id="main" tabIndex={-1}>
        {view.page === "quality" ? (
          <Quality live={live} />
        ) : view.page === "method" ? (
          <Method onGo={show} />
        ) : (
          <>
            {current()}
            {alerts && alerts.length > 0 && (
              <Picker
                alerts={alerts}
                selected={id}
                filters={view}
                onFilters={(filters) => go({ ...view, ...filters }, true)}
                onSelect={open}
              />
            )}
          </>
        )}
      </main>
      <Footer live={live} onGo={show} />
    </>
  );
}
