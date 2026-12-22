import { DETECTOR } from "./detector.ts";
import type { Page } from "./url.ts";

const STEPS = [
  {
    title: "The fraud model flags",
    text: `It scores every payment and sends the ${DETECTOR.budget} riskiest a day for review. Payments on the same card within a day become one case.`,
  },
  {
    title: "An assistant investigates",
    text: "It looks up the card's history, recent spending, the merchant and similar past cases. It can read, but it can't change anything.",
  },
  {
    title: "The note is checked",
    text: "Code checks that each statement cites evidence and that its numbers match. Then a second assistant looks for mistakes.",
  },
  {
    title: "You decide",
    text: "Nothing is closed without a person. Every decision is kept in a log that can't be edited.",
  },
];

export function Method({ onGo }: { onGo: (page: Page) => void }) {
  return (
    <>
      <section className="card">
        <h1>
          AI investigates. You decide<em>.</em>
        </h1>
        <p className="lead">
          Casefile gathers the evidence on a suspicious card payment, so a person can judge it
          quickly.
        </p>
        <div className="actions">
          <button className="pill primary" onClick={() => onGo("cases")}>
            Open the cases
          </button>
        </div>
      </section>
      <ol className="steps">
        {STEPS.map((s, i) => (
          <li className="card" key={s.title}>
            <span className="mono number" aria-hidden="true">
              0{i + 1}
            </span>
            <h2>{s.title}</h2>
            <p className="muted">{s.text}</p>
          </li>
        ))}
      </ol>
      <section className="card">
        <h2>What to keep in mind</h2>
        <ul>
          <li>
            The data is synthetic. Amounts were generated in US dollars and are shown with a rupee
            sign, without conversion.
          </li>
          <li>Real fraud is harder to spot than this, so expect lower scores on real payments.</li>
          <li>The note check covers citations and numbers. It can't catch every wrong statement.</li>
        </ul>
      </section>
    </>
  );
}
