const rupees = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const wholeRupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

/** The dataset is in US dollars. Amounts are relabelled, not converted. */
export const money = (value: number) => (Number.isFinite(value) ? rupees.format(value) : "Unknown");

export const roundMoney = (value: number) =>
  Math.abs(value) >= 1000 ? wholeRupees.format(value) : money(value);

export const count = (n: number, one: string, many = `${one}s`) =>
  `${n.toLocaleString("en-IN")} ${n === 1 ? one : many}`;

/** Never claims certainty the model does not have. */
export function risk(probability: number): string {
  if (!Number.isFinite(probability)) return "Unknown";
  if (probability >= 0.995) return "Over 99%";
  if (probability < 0.01) return "Under 1%";
  return `${Math.round(probability * 100)}%`;
}

export const percent = (share: number | null | undefined) =>
  share === null || share === undefined || !Number.isFinite(share)
    ? "Not measured"
    : `${(share * 100).toFixed(1)}%`;

/** "2020-05-25 23:11:39" to "11:11 pm". Read as written: the data has no time zone. */
export function clock(timestamp: unknown): string | null {
  const match = /[ T](\d{2}):(\d{2})/.exec(String(timestamp ?? ""));
  if (!match) return null;
  const hour = Number(match[1]);
  return `${hour % 12 || 12}:${match[2]} ${hour < 12 ? "am" : "pm"}`;
}

const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");
export function day(timestamp: unknown): string | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(timestamp ?? ""));
  return match ? `${Number(match[3])} ${MONTHS[Number(match[2]) - 1]} ${match[1]}` : null;
}

export function duration(hours: number): string {
  const minutes = Math.round(hours * 60);
  if (minutes < 1) return "Under 1 min";
  if (minutes < 60) return `${minutes} min`;
  if (hours < 48) return `${Math.round(hours)} h`;
  return count(Math.round(hours / 24), "day");
}

export const words = (name: unknown) => String(name ?? "").replaceAll("_", " ");
