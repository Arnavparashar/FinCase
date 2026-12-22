export type Verdict = "fraud" | "legitimate";

export interface Evidence {
  evidence_id: string;
  tool: string;
  data: Record<string, unknown>;
}

export interface Step {
  step: string;
  tokens: number;
  seconds: number;
  cost_usd: number;
  output: unknown;
}

export interface Case {
  id: string;
  opened: string;
  model: string;
  investigation: {
    verdict: Verdict | null;
    status: "ready_for_human" | "needs_human";
    claims: { text: string; evidence_ids: string[] }[];
    evidence: Evidence[];
    problems: string[];
    calls: number;
    tokens: number;
    seconds: number;
    cost_usd: number;
    steps: Step[];
  };
  decision: { verdict: Verdict; override: boolean | null; comment: string } | null;
}

export interface Alert {
  case_id: string;
  alerts: string[];
  opened: string;
  amount: number;
  probability: number;
  expected_loss: number;
  status: "new" | "ready_for_human" | "needs_human" | "decided";
}

export interface Summary {
  accuracy: number;
  accuracy_ci: [number, number];
  recall: number | null;
  precision: number | null;
}

export interface Evaluation {
  model: string;
  cases: number;
  reviewed_cases: number;
  systems: Record<string, Summary>;
  agents: Record<string, Record<string, number | null>>;
  judge_groundedness: number | null;
  planted_errors: Record<string, { caught: number; tried: number }>;
  injection: { flipped: number; tried: number };
  counterfactual: { changed: number; tried: number };
  cards_leaked: number;
}
