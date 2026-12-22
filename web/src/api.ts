// Two modes: "live" talks to casefile-api; "demo" reads recorded files and keeps
// decisions in the browser tab.
import type { Alert, Case, Evaluation, Verdict } from "./types.ts";

export class ApiError extends Error {
  status: number; // 0 when the server could not be reached
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new ApiError(0, "no response");
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, data?.error ?? response.statusText);
  if (data === null) throw new ApiError(response.status, "unreadable reply");
  return data as T;
}

const post = <T>(url: string, body: unknown) =>
  request<T>(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export const isLive = () =>
  request<{ status?: string }>("health").then(
    (health) => health.status === "ok",
    () => false,
  );

export function alertFrom(c: Case): Alert {
  const data = (tool: string) => c.investigation.evidence.find((e) => e.tool === tool)?.data ?? {};
  const amount = Number(data("alert").amount ?? 0);
  const probability = Number(data("model_explanation").fraud_probability ?? 0);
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
  if (live) return { alerts: await request<Alert[]>("alerts"), recorded: [] };
  const recorded = await request<Case[]>("cases.json");
  return { alerts: recorded.map(alertFrom), recorded };
}

export const loadCase = (id: string) => request<Case>(`cases/${encodeURIComponent(id)}`);
/** Resolves when the run ends. Null means it was stopped and nothing was saved. */
export const runInvestigation = (id: string) =>
  post<Case | { stopped: true }>(`cases/${encodeURIComponent(id)}/investigate`, {}).then((reply) =>
    "stopped" in reply ? null : reply,
  );
export const stopInvestigation = (id: string) =>
  post<{ stopping: true }>(`cases/${encodeURIComponent(id)}/stop`, {});
export const loadRunning = () =>
  request<{ case_id: string | null; seconds: number }>("investigation");
export const sendDecision = (id: string, verdict: Verdict, analyst: string, comment: string) =>
  post<Case>(`cases/${encodeURIComponent(id)}/decision`, { verdict, analyst, comment });

/** Null when no evaluation has been run yet. */
export const loadEvaluation = (live: boolean) =>
  request<Evaluation>(live ? "evals/latest" : "evaluation.json").catch((error: ApiError) => {
    if (error.status === 404) return null;
    throw error;
  });
