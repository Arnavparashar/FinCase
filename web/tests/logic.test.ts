import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { alertFrom, ApiError, loadEvaluation, loadQueue } from "../src/api.ts";
import { DETECTOR } from "../src/detector.ts";
import { clock, duration, money, percent, risk } from "../src/format.ts";
import { bars, facts, inRupees, lead, timeLeft } from "../src/insight.ts";
import { firstCase, highlight, nextCase, NO_FILTERS, search } from "../src/search.ts";
import { readView, writeView } from "../src/url.ts";
import { makeAlert, makeCase } from "./fixtures.ts";

test("money uses rupees with Indian grouping", () => {
  assert.equal(money(1234567.5), "₹12,34,567.50");
  assert.equal(money(NaN), "Unknown");
  assert.equal(inRupees("from $1,150.49 to $5"), "from ₹1,150.49 to ₹5");
});

test("risk never claims certainty", () => {
  assert.equal(risk(1), "Over 99%");
  assert.equal(risk(0), "Under 1%");
  assert.equal(risk(0.5), "50%");
});

test("times read as written", () => {
  assert.equal(clock("2020-05-25 23:11:39"), "11:11 pm");
  assert.equal(clock("2020-05-25T00:05:00"), "12:05 am");
  assert.equal(clock(undefined), null);
  assert.equal(duration(0.3), "18 min");
  assert.equal(duration(72), "3 days");
  assert.equal(percent(null), "Not measured");
});

test("time left counts down, then runs late", () => {
  const opened = "2026-01-01T00:00:00+00:00";
  const at = (hours: number) => timeLeft(opened, Date.parse(opened) + hours * 3_600_000);
  assert.deepEqual(at(1), { text: "23 h", late: false });
  assert.deepEqual(at(26), { text: "2 h late", late: true });
  assert.equal(timeLeft("nonsense", 0), null);
});

test("the lead compares the payment with the card's own habits", () => {
  assert.equal(lead(makeCase()), "₹900.00 at 11:11 pm, on a card that usually stays under ₹150.00.");
  const thin = makeCase();
  thin.investigation.evidence[1].data.prior_transactions = 1;
  assert.match(lead(thin), /only 1 earlier payment to compare/);
});

test("missing evidence is left out, not invented", () => {
  const bare = makeCase({ evidence: [] });
  assert.deepEqual(facts(bare), []);
  assert.deepEqual(bars(bare), { bars: [], limit: null });
  assert.equal(lead(bare), "A payment at an unknown merchant.");
});

test("the chart ends with this payment and marks unusual ones", () => {
  const { bars: all, limit } = bars(makeCase());
  assert.equal(limit, 150);
  assert.deepEqual(all.map((b) => [b.amount, b.unusual, b.current]), [
    [20, false, false],
    [700, true, false],
    [900, true, true],
  ]);
});

const queue = [
  makeAlert("aaa1", { amount: 10127.7, status: "needs_human" }),
  makeAlert("bbb2", { amount: 50, probability: 0.3 }),
  makeAlert("ccc3", { amount: 75, status: "decided" }),
];
const ids = (change: object) => search(queue, { ...NO_FILTERS, ...change }).map((a) => a.case_id);

test("search matches amounts as shown, and IDs", () => {
  assert.deepEqual(ids({}), ["aaa1", "bbb2"]);
  assert.deepEqual(ids({ q: "₹10,127.70" }), ["aaa1"]);
  assert.deepEqual(ids({ q: "BBB" }), ["bbb2"]);
  assert.deepEqual(ids({ status: "waiting" }), ["aaa1"]);
  assert.deepEqual(ids({ status: "decided" }), ["ccc3"]);
  assert.deepEqual(ids({ risk: 0.5 }), ["aaa1"]);
  assert.deepEqual(ids({ min: 60 }), ["aaa1"]);
  assert.deepEqual(ids({ q: "zzz" }), []);
});

test("highlight looks through commas", () => {
  assert.deepEqual(highlight("₹10,127.70", "0127"), ["₹1", "0,127", ".70"]);
  assert.deepEqual(highlight("₹50.00", "9"), ["₹50.00", "", ""]);
});

test("next case skips decided ones and wraps", () => {
  assert.equal(nextCase(queue, "aaa1"), "bbb2");
  assert.equal(nextCase(queue, "bbb2"), "aaa1");
  assert.equal(nextCase([makeAlert("x", { status: "decided" })], "x"), null);
  assert.equal(firstCase(queue), "aaa1");
  assert.equal(firstCase([]), null);
});

test("the address round-trips and ignores junk", () => {
  const view = { page: "cases", caseId: "a b&c", status: "waiting", q: "₹1,0", risk: 0.5, min: 20 } as const;
  assert.deepEqual(readView(writeView(view)), view);
  assert.deepEqual(readView("?page=admin&status=x&risk=-4&min=abc"), { ...NO_FILTERS, page: "cases", caseId: null });
  assert.equal(writeView({ ...view, page: "quality" }), "?page=quality");
});

test("detector figures match docs/baselines.md", () => {
  const doc = readFileSync(new URL("../../docs/baselines.md", import.meta.url), "utf8");
  for (const [row, system] of [["LightGBM", DETECTOR.systems[0]], ["Rules only", DETECTOR.systems[1]]] as const) {
    const line = doc.split("\n").find((l) => l.startsWith(`| ${row} |`)) ?? "";
    const { recall, low, high, precision } = system;
    const f = (n: number) => n.toFixed(3);
    assert.ok(line.includes(`| ${f(recall)} (${f(low)} to ${f(high)}) | ${f(precision)} |`), line);
  }
  assert.match(doc, new RegExp(`Alert budget: ${DETECTOR.budget} per day`));
  assert.ok(doc.includes(String(DETECTOR.bestRecall)) || doc.includes("89.7%"), "ceiling not in the doc");
});

test("api: demo queue, missing evaluation, unreachable server", async (t) => {
  const reply = (body: unknown, status = 200) => async () => new Response(JSON.stringify(body), { status });
  t.mock.method(globalThis, "fetch", reply([makeCase()]));
  assert.deepEqual((await loadQueue(false)).alerts, [alertFrom(makeCase())]);
  t.mock.method(globalThis, "fetch", reply({ error: "none" }, 404));
  assert.equal(await loadEvaluation(true), null);
  t.mock.method(globalThis, "fetch", async () => {
    throw new TypeError("offline");
  });
  await assert.rejects(loadQueue(true), (e) => e instanceof ApiError && e.status === 0);
});
