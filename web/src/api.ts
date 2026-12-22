// Two modes: "live" talks to casefile-api; "demo" reads recorded files and keeps
// decisions in the browser tab.
import type { Alert, Case, Evaluation } from "./types";

async function get<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${response.status}`);
  return (await response.json()) as T;
}

async function post<T>(url: string, body: unknown): Promise<T> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error ?? `HTTP ${response.status}`);
  return data as T;
}

export async function isLive(): Promise<boolean> {
  try {
    return (await get<{ status: string }>("health")).status === "ok";
  } catch {
    return false;
  }
}

function alertFrom(c: Case): Alert {
  const alert = c.investigation.evidence.find((e) => e.tool === "alert")?.data ?? {};
  const model = c.investigation.evidence.find((e) => e.tool === "model_explanation")?.data ?? {};
  const amount = Number(alert.amount ?? 0);
  const probability = Number(model.fraud_probability ?? 0);
  return {
    case_id: c.id,
    alerts: [c.id],
    opened: c.opened,
    amount,
    probability,
    expected_loss: amount * probability,
    status: c.decision ? "decided" : c.investigation.status,
  };
}

export async function loadQueue(live: boolean): Promise<{ alerts: Alert[]; recorded: Case[] }> {
  if (live) return { alerts: await get<Alert[]>("alerts"), recorded: [] };
  const recorded = await get<Case[]>("cases.json");
  return { alerts: recorded.map(alertFrom), recorded };
}

export const loadCase = (id: string) => get<Case>(`cases/${id}`);
export const runInvestigation = (id: string) => post<Case>(`cases/${id}/investigate`, {});
export const sendDecision = (id: string, verdict: string, analyst: string, comment: string) =>
  post<Case>(`cases/${id}/decision`, { verdict, analyst, comment });

export const loadEvaluation = (live: boolean) =>
  get<Evaluation>(live ? "evals/latest" : "evaluation.json");
