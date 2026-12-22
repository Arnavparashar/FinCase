import { type ReactNode, useEffect, useRef, useState } from "react";
import {
  alertFrom,
  ApiError,
  isLive,
  loadCase,
  loadQueue,
  loadRunning,
  runInvestigation,
  sendDecision,
  stopInvestigation,
} from "./api.ts";
import { CaseView, NewCase, Strip } from "./CaseView.tsx";
import { Method } from "./Method.tsx";
import { Picker } from "./Picker.tsx";
import { Quality } from "./Quality.tsx";
import { firstCase, nextCase } from "./search.ts";
import { Footer, Header, Loading, Notice } from "./Shell.tsx";
import type { Alert, Case, Verdict } from "./types.ts";
import { type Page, readView, type View, writeView } from "./url.ts";

type Failure = { id: string | null; during: "load" | "investigate" | "stop" | "decide"; error: Error };

function explain({ during, error }: Failure): string {
  const status = error instanceof ApiError ? error.status : -1;
  if (status === 0) return "The Casefile server isn't responding. Check it's running, then try again.";
  if (during === "stop") return "The investigation couldn't be stopped. Try again.";
  if (status === 409 && error.message.includes("decided"))
    return "This case was decided in another window. Refresh the page to see it.";
  if (during === "investigate" && status === 409)
    return "Another investigation is already running. Try again when it ends.";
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
/** `resumed`: started by another tab, or before a refresh, so this page has to poll for the end. */
type Run = { id: string; since: number; resumed: boolean };
const POLL_MS = 2000;
const POLL_FAILURES = 3;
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
  const [running, setRunning] = useState<Run | null>(null);
  const [stopping, setStopping] = useState(false);
  const [stopped, setStopped] = useState<string | null>(null);
  const [seconds, setSeconds] = useState(0);
  const [saving, setSaving] = useState(false);
  const [slow, setSlow] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [analyst, setAnalyst] = useState(savedName);
  const heading = useRef<HTMLHeadingElement>(null);
  const moveFocus = useRef(false);
  const sending = useRef(false); // state updates too late to stop a double click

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
    const tick = () => setSeconds(Math.max(0, Math.floor((Date.now() - running.since) / 1000)));
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [running]);

  // A run outlives the page that started it: pick it up again after a refresh.
  async function resume() {
    const run = await loadRunning();
    if (run.case_id)
      setRunning({ id: run.case_id, since: Date.now() - run.seconds * 1000, resumed: true });
  }
  useEffect(() => {
    if (live) resume().catch(() => {}); // the queue request reports an unreachable server
  }, [live]);

  useEffect(() => {
    if (!running?.resumed) return;
    const caseId = running.id;
    let stale = false;
    let failures = 0;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const run = await loadRunning();
        if (stale) return;
        failures = 0;
        if (run.case_id !== caseId) {
          const c = await loadCase(caseId).catch((error: ApiError) => {
            if (error.status === 404) return null; // it ended without a result
            throw error;
          });
          if (stale) return;
          if (c) update(c);
          else setStopped(caseId);
          finish(caseId);
          return;
        }
      } catch (error) {
        if (stale) return;
        if (++failures >= POLL_FAILURES) {
          setFailure({ id: caseId, during: "investigate", error: error as Error });
          finish(caseId);
          return;
        }
      }
      timer = setTimeout(poll, POLL_MS);
    }
    timer = setTimeout(poll, POLL_MS);
    return () => {
      stale = true;
      clearTimeout(timer);
    };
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
    setRunning({ id: caseId, since: Date.now(), resumed: false });
    setStopped(null);
    setFailure(null);
    try {
      const c = await runInvestigation(caseId);
      if (c) update(c);
      else setStopped(caseId);
      finish(caseId);
    } catch (error) {
      finish(caseId);
      setFailure({ id: caseId, during: "investigate", error: error as Error });
      if ((error as ApiError).status === 409) resume().catch(() => {});
    }
  }

  function finish(caseId: string) {
    // The focused button is about to go. Leave the user alone if they moved on.
    const here = readView(location.search).caseId === caseId;
    if (here && !document.activeElement?.matches("input, select, textarea")) moveFocus.current = true;
    setRunning(null);
    setStopping(false);
  }

  async function stop(caseId: string) {
    setStopping(true);
    setFailure(null);
    moveFocus.current = true; // the Stop button is about to go
    try {
      await stopInvestigation(caseId);
    } catch (error) {
      if ((error as ApiError).status === 409) return; // it ended first; its result is on the way
      setStopping(false);
      setFailure({ id: caseId, during: "stop", error: error as Error });
    }
  }

  async function decide(c: Case, verdict: Verdict, name: string, comment: string) {
    if (sending.current) return;
    sending.current = true;
    setSaving(true);
    setFailure(null);
    try {
      const proposed = c.investigation.verdict;
      const override = proposed && verdict !== proposed;
      update(
        live
          ? await sendDecision(c.id, verdict, name, comment)
          : { ...c, decision: { verdict, override, comment } },
      );
      moveFocus.current = true;
    } catch (error) {
      setFailure({ id: c.id, during: "decide", error: error as Error });
    } finally {
      sending.current = false;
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
          running={running?.id === id}
          stopping={stopping && running?.id === id}
          stopped={stopped === id}
          blocked={running !== null && running.id !== id}
          seconds={seconds}
          error={problem && <Failed failure={problem} />}
          onInvestigate={() => investigate(alert.case_id)}
          onStop={() => stop(alert.case_id)}
          onGoToRunning={() => running && open(running.id)}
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
