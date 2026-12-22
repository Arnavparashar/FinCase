export type Verdict = "fraud" | "legitimate";

export interface Evidence {
  evidence_id: string;
  tool: string;
  data: Record<string, unknown>;
}

export interface Case {
  id: string;
  investigation: {
    verdict: Verdict | null;
    status: "ready_for_human" | "needs_human";
    claims: { text: string; evidence_ids: string[] }[];
    evidence: Evidence[];
    problems: string[];
    calls: number;
    tokens: number;
    seconds: number;
  };
  decision: { verdict: Verdict; override: boolean; comment: string } | null;
}
