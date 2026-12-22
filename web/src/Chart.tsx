import { clock, day, money } from "./format.ts";
import type { Bar } from "./insight.ts";

export function Chart({ bars, limit }: { bars: Bar[]; limit: number | null }) {
  if (bars.length < 2) {
    return <p className="empty-chart muted">No earlier payments to draw for this card.</p>;
  }
  const top = Math.max(...bars.map((b) => b.amount), limit ?? 0) || 1;
  const above = bars.filter((b) => b.unusual).length;
  const height = (amount: number) => `${(Math.max(amount, 0) / top) * 100}%`;
  return (
    <figure>
      <div
        className="chart"
        role="img"
        aria-label={`The last ${bars.length} payments on this card.${
          limit === null ? "" : ` ${above} are above the usual level of ${money(limit)}.`
        }`}
      >
        {bars.map((b, i) => (
          <i
            key={i}
            className={b.current ? "this" : b.unusual ? "unusual" : ""}
            style={{ height: height(b.amount) }}
            title={`${money(b.amount)}, ${b.merchant}, ${day(b.time) ?? ""} ${clock(b.time) ?? ""}`}
          />
        ))}
        {limit !== null && <span className="limit" style={{ bottom: height(limit) }} />}
      </div>
      <figcaption>
        <span>
          <s className="this" /> this payment
        </span>
        {limit !== null && (
          <>
            <span>
              <s className="unusual" /> above their usual level
            </span>
            <span>
              <s className="line" /> 95% of theirs are below {money(limit)}
            </span>
          </>
        )}
      </figcaption>
    </figure>
  );
}
