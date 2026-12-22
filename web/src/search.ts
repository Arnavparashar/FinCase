import type { Alert } from "./types.ts";

export type Status = "open" | "waiting" | "decided";
export interface Filters {
  status: Status;
  q: string;
  risk: number; // least probability
  min: number; // least amount
}
export const NO_FILTERS: Filters = { status: "open", q: "", risk: 0, min: 0 };

export function inStatus(alert: Alert, status: Status): boolean {
  if (status === "decided") return alert.status === "decided";
  if (status === "open") return alert.status !== "decided";
  return alert.status === "ready_for_human" || alert.status === "needs_human";
}

const clean = (q: string) => q.toLowerCase().replace(/[₹$,\s]/g, "");

export function search(alerts: Alert[], filters: Filters): Alert[] {
  const q = clean(filters.q);
  return alerts.filter(
    (a) =>
      inStatus(a, filters.status) &&
      a.probability >= filters.risk &&
      a.amount >= filters.min &&
      (!q || a.amount.toFixed(2).includes(q) || a.case_id.toLowerCase().startsWith(q)),
  );
}

/** Splits `text` around the first match of `q`, ignoring currency signs and commas. */
export function highlight(text: string, q: string): [string, string, string] {
  const wanted = clean(q);
  const kept: number[] = [];
  let plain = "";
  for (let i = 0; i < text.length; i++) {
    if (/[₹$,\s]/.test(text[i])) continue;
    kept.push(i);
    plain += text[i].toLowerCase();
  }
  const at = wanted ? plain.indexOf(wanted) : -1;
  if (at < 0) return [text, "", ""];
  const start = kept[at];
  const end = kept[at + wanted.length - 1] + 1;
  return [text.slice(0, start), text.slice(start, end), text.slice(end)];
}

/** The next undecided case after `current`, wrapping round; null if there is none. */
export function nextCase(alerts: Alert[], current: string | null): string | null {
  const at = alerts.findIndex((a) => a.case_id === current);
  const order = [...alerts.slice(at + 1), ...alerts.slice(0, Math.max(at, 0))];
  return order.find((a) => a.status !== "decided")?.case_id ?? null;
}

/** Where to start: a case already waiting for a person, else the biggest open one. */
export const firstCase = (alerts: Alert[]): string | null =>
  (alerts.find((a) => inStatus(a, "waiting")) ?? alerts.find((a) => inStatus(a, "open")) ?? alerts[0])
    ?.case_id ?? null;
