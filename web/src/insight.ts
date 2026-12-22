// Turns recorded evidence into plain words. Agents choose which checks to run, so any
// piece of evidence can be missing and nothing here may assume it is present.
import { clock, count, duration, money, risk, roundMoney } from "./format.ts";
import type { Case, Verdict } from "./types.ts";

type Data = Record<string, unknown>;

export function evidence(found: Case, tool: string): Data | null {
  return found.investigation.evidence.find((e) => e.tool === tool)?.data ?? null;
}

function number(data: Data | null, key: string): number | null {
  const value = data?.[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export const headline = (verdict: Verdict | null) =>
  verdict === "fraud" ? "Likely fraud" : verdict === "legitimate" ? "Looks legitimate" : "Your call";

export function lead(found: Case): string {
  const alert = evidence(found, "alert");
  const profile = evidence(found, "customer_profile");
  const amount = number(alert, "amount");
  const time = clock(alert?.time);
  const usual = number(profile, "amount_95th_percentile");
  const earlier = number(profile, "prior_transactions");

  const start = `${amount === null ? "A payment" : money(amount)}${time ? ` at ${time}` : ""}`;
  if (earlier !== null && earlier < 10) {
    return `${start}, on a card with ${earlier === 0 ? "no" : `only ${earlier}`} earlier ${
      earlier === 1 ? "payment" : "payments"
    } to compare with.`;
  }
  if (amount !== null && usual !== null) {
    return amount > usual
      ? `${start}, on a card that usually stays under ${money(usual)}.`
      : `${start}, within this card's usual range of up to ${money(usual)}.`;
  }
  return `${start} at ${String(alert?.merchant ?? "an unknown merchant")}.`;
}

export interface Fact {
  label: string;
  value: string;
  detail: string;
}

export function facts(found: Case): Fact[] {
  const alert = evidence(found, "alert");
  const velocity = evidence(found, "velocity");
  const profile = evidence(found, "customer_profile");
  const merchant = evidence(found, "merchant_risk");
  const similar = evidence(found, "similar_cases");
  const out: Fact[] = [];

  const spend = number(velocity, "spend_24h");
  const recent = number(velocity, "count_24h");
  if (spend !== null && recent !== null) {
    const usual = number(velocity, "usual_count_per_day");
    out.push({
      label: "Spent in the 24 hours before",
      value: roundMoney(spend),
      detail: `${count(recent, "payment")}${usual ? `, usually ${usual.toFixed(1)} a day` : ""}`,
    });
  }

  const amount = number(alert, "amount");
  const median = number(profile, "median_amount");
  if (median !== null && median > 0) {
    const times = amount === null ? null : amount / median;
    out.push({
      label: "Usual payment",
      value: roundMoney(median),
      detail:
        times === null
          ? "their middle payment"
          : times >= 1.5
            ? `this one is ${times >= 10 ? Math.round(times) : times.toFixed(1)}× that`
            : times <= 0.67
              ? "this one is smaller"
              : "this one is about the same",
    });
  }

  const gap = number(velocity, "hours_since_previous");
  if (gap !== null) {
    const hour = number(velocity, "count_1h");
    out.push({
      label: "Since the last payment",
      value: duration(gap),
      detail: hour === null ? "" : `${count(hour, "payment")} in the hour before`,
    });
  }

  const time = clock(alert?.time);
  const night = number(profile, "night_share");
  if (time && night !== null) {
    out.push({
      label: "Time of day",
      value: time,
      detail: `${Math.round(night * 100)}% of theirs are between 10 pm and 4 am`,
    });
  }

  const fraudRate = number(merchant, "fraud_percent");
  const seen = number(merchant, "transactions_with_known_outcome");
  if (fraudRate !== null && seen !== null) {
    out.push({
      label: "Fraud at this merchant",
      value: `${fraudRate}%`,
      detail: `of ${count(seen, "past payment")}`,
    });
  }

  const total = number(similar, "total");
  const frauds = number(similar, "fraud_count");
  if (total && frauds !== null) {
    out.push({
      label: "Similar past cases",
      value: `${frauds} of ${total}`,
      detail: "turned out to be fraud",
    });
  }
  return out;
}

export interface Bar {
  amount: number;
  time: string;
  merchant: string;
  current: boolean;
  unusual: boolean;
}

/** Recent payments plus this one, oldest first. `limit` is the card's usual ceiling. */
export function bars(found: Case): { bars: Bar[]; limit: number | null } {
  const alert = evidence(found, "alert");
  const limit = number(evidence(found, "customer_profile"), "amount_95th_percentile");
  const recent = evidence(found, "transaction_history")?.recent;
  const rows: Data[] = Array.isArray(recent) ? (recent as Data[]) : [];
  const all = [...rows.map((row) => ({ row, current: false }))];
  if (alert) all.push({ row: alert, current: true });
  return {
    limit,
    bars: all.flatMap(({ row, current }) => {
      const amount = number(row, "amount");
      return amount === null
        ? []
        : [
            {
              amount,
              time: String(row.time ?? ""),
              merchant: String(row.merchant ?? "Unknown merchant"),
              current,
              unusual: limit !== null && amount > limit,
            },
          ];
    }),
  };
}

export function modelRisk(found: Case): string {
  const probability = number(evidence(found, "model_explanation"), "fraud_probability");
  return probability === null ? "Unknown" : risk(probability);
}

const DRIVERS: Record<string, string> = {
  amt: "Amount",
  amt_vs_prior_mean: "Amount against their average",
  spend_24h: "Spending in the last 24 hours",
  count_24h: "Payments in the last 24 hours",
  hours_since_prev: "Time since the last payment",
  first_time_merchant: "First visit to this merchant",
  account_age_days: "How long the card has been in use",
  round_amount: "Round amount",
  age_band: "Customer age band",
  hour: "Hour of day",
  is_night: "Night-time",
  category: "Type of merchant",
};

export function drivers(found: Case): { name: string; raises: boolean }[] {
  const top = evidence(found, "model_explanation")?.top_drivers_log_odds;
  if (!top || typeof top !== "object") return [];
  return Object.entries(top as Record<string, number>).map(([key, value]) => ({
    name: DRIVERS[key] ?? key.replaceAll("_", " "),
    raises: value > 0,
  }));
}

/** The model writes "$"; the screen shows rupees. The agent trace keeps the original. */
export const inRupees = (text: string) => text.replace(/\$(?=\d)/g, "₹");

const SLA_HOURS = 24;
export function timeLeft(opened: string, now: number): { text: string; late: boolean } | null {
  const started = Date.parse(opened);
  if (Number.isNaN(started)) return null;
  const left = SLA_HOURS - (now - started) / 3_600_000;
  return left < 0
    ? { text: `${duration(-left)} late`, late: true }
    : { text: duration(left), late: false };
}
