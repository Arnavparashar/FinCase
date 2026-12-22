// Made-up rows only.
import type { Alert, Case } from "../src/types.ts";

export function makeCase(change: Partial<Case["investigation"]> = {}, decision: Case["decision"] = null): Case {
  return {
    id: "abc123def456",
    opened: "2026-01-01T00:00:00+00:00",
    model: "stand-in",
    investigation: {
      verdict: "fraud",
      status: "ready_for_human",
      claims: [{ text: "Spent $900.00 at night", evidence_ids: ["E1"] }],
      evidence: [
        { evidence_id: "E1", tool: "alert", data: { amount: 900, time: "2020-05-25 23:11:39", merchant: "Test Shop" } },
        {
          evidence_id: "E2",
          tool: "customer_profile",
          data: { prior_transactions: 400, median_amount: 30, amount_95th_percentile: 150, night_share: 0.2 },
        },
        {
          evidence_id: "E3",
          tool: "transaction_history",
          data: {
            recent: [
              { amount: 20, time: "2020-05-24 10:00:00", merchant: "Cafe" },
              { amount: 700, time: "2020-05-25 22:00:00", merchant: "Shop" },
            ],
          },
        },
      ],
      problems: [],
      calls: 3,
      tokens: 1200,
      seconds: 12,
      cost_usd: 0,
      steps: [{ step: "review", tokens: 1, seconds: 1, cost_usd: 0, output: { approved: true } }],
      ...change,
    },
    decision,
  };
}

export const makeAlert = (id: string, change: Partial<Alert> = {}): Alert => ({
  case_id: id,
  alerts: [id],
  opened: "2026-01-01T00:00:00+00:00",
  amount: 100,
  probability: 0.9,
  expected_loss: 90,
  status: "new",
  ...change,
});
