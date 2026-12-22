// What is on screen lives in the address, so a link reopens the same view.
import { type Filters, NO_FILTERS, type Status } from "./search.ts";

export type Page = "cases" | "quality" | "method";
export interface View extends Filters {
  page: Page;
  caseId: string | null;
}

const PAGES: Page[] = ["cases", "quality", "method"];
const STATUSES: Status[] = ["open", "waiting", "decided"];
const amount = (value: string | null, most: number) => {
  const n = Number(value);
  return Number.isFinite(n) && n > 0 ? Math.min(n, most) : 0;
};

export function readView(query: string): View {
  const p = new URLSearchParams(query);
  return {
    page: PAGES.find((x) => x === p.get("page")) ?? "cases",
    caseId: p.get("case") || null,
    status: STATUSES.find((x) => x === p.get("status")) ?? NO_FILTERS.status,
    q: (p.get("q") ?? "").slice(0, 80),
    risk: amount(p.get("risk"), 1),
    min: amount(p.get("min"), 1e9),
  };
}

export function writeView(view: View): string {
  const p = new URLSearchParams();
  if (view.page !== "cases") p.set("page", view.page);
  else {
    if (view.caseId) p.set("case", view.caseId);
    if (view.status !== NO_FILTERS.status) p.set("status", view.status);
    if (view.q) p.set("q", view.q);
    if (view.risk) p.set("risk", String(view.risk));
    if (view.min) p.set("min", String(view.min));
  }
  const text = p.toString();
  return text ? `?${text}` : "?";
}
