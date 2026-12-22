// Renders each state to HTML. Vite compiles the TSX, so no extra test library is needed.
import assert from "node:assert/strict";
import { after, before, test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createServer, type ViteDevServer } from "vite";
import { NO_FILTERS } from "../src/search.ts";
import { makeAlert, makeCase } from "./fixtures.ts";

let vite: ViteDevServer;
before(async () => {
  vite = await createServer({ server: { middlewareMode: true, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } });
});
after(() => vite.close());

async function render(file: string, name: string, props: object): Promise<string> {
  const module = await vite.ssrLoadModule(`/src/${file}.tsx`);
  return renderToStaticMarkup(createElement(module[name], props));
}
const none = () => {};
const caseView = (found: object, more = {}) =>
  render("CaseView", "CaseView", { found, live: true, saving: false, error: null, analyst: "", onAnalyst: none, onDecide: none, onNext: none, ...more });
const primary = (html: string) => html.match(/class="pill primary"/g)?.length ?? 0;

test("a suggested verdict has one primary action", async () => {
  const html = await caseView(makeCase());
  assert.match(html, /Likely fraud/);
  assert.match(html, />Confirm fraud</);
  assert.match(html, /Spent ₹900.00 at night/);
  assert.equal(primary(html), 1);
});

test("a legitimate suggestion swaps the buttons", async () => {
  const html = await caseView(makeCase({ verdict: "legitimate" }));
  assert.match(html, />Confirm legitimate</);
  assert.match(html, /It&#x27;s fraud/);
});

test("no verdict: neither answer is pushed", async () => {
  const html = await caseView(makeCase({ verdict: null, status: "needs_human", claims: [], evidence: [], steps: [], problems: ["no usable answer"] }));
  assert.match(html, /Your call/);
  assert.match(html, /no usable answer/);
  assert.equal(primary(html), 0);
});

test("a decided case says so and offers the next one", async () => {
  const html = await caseView(makeCase({}, { verdict: "legitimate", override: true, comment: "<b>called</b>" }), { live: false });
  assert.match(html, /Marked legitimate/);
  assert.match(html, /You disagreed/);
  assert.match(html, /this tab only/);
  assert.match(html, /&lt;b&gt;called/);
  assert.match(html, />Next case</);
});

test("an unchecked case can be investigated once at a time", async () => {
  const props = { alert: makeAlert("a"), running: false, stopping: false, stopped: false, blocked: false, seconds: 75, error: null, onInvestigate: none, onStop: none, onGoToRunning: none };
  assert.match(await render("CaseView", "NewCase", props), />Investigate</);
  assert.match(await render("CaseView", "NewCase", { ...props, running: true }), /disabled="">Investigating 1:15/);
  const busy = await render("CaseView", "NewCase", { ...props, running: true });
  assert.match(busy, />Stop</);
  assert.match(await render("CaseView", "NewCase", { ...props, running: true, stopping: true }), /disabled="">Stopping</);
  assert.match(await render("CaseView", "NewCase", { ...props, stopped: true }), /Nothing was saved/);
  const blocked = await render("CaseView", "NewCase", { ...props, blocked: true });
  assert.match(blocked, /Another investigation is running/);
  assert.match(blocked, />Go to the running case</);
  assert.doesNotMatch(blocked, />Stop</);
});

test("the picker shows results, no results and nothing waiting", async () => {
  const base = { alerts: [makeAlert("aaa1")], selected: null, onFilters: none, onSelect: none };
  const list = await render("Picker", "Picker", { ...base, filters: { ...NO_FILTERS, q: "100" } });
  assert.match(list, /<mark>100<\/mark>/);
  assert.match(list, /1 case,/);
  const empty = await render("Picker", "Picker", { ...base, filters: { ...NO_FILTERS, q: "zz" } });
  assert.match(empty, /Nothing matches/);
  assert.match(empty, /Clear filters/);
  assert.match(await render("Picker", "Picker", { ...base, filters: { ...NO_FILTERS, status: "waiting" } }), /Nothing is waiting/);
});

test("the quality report puts failures first", async () => {
  const report = {
    model: "stand-in", cases: 10, reviewed_cases: 0,
    systems: { rules: { accuracy: 0.5, accuracy_ci: [0.4, 0.6], recall: null, precision: null } },
    agents: {}, judge_groundedness: null, planted_errors: { wrong_number: { caught: 1, tried: 2 } },
    injection: { flipped: 1, tried: 5 }, counterfactual: { changed: 3, tried: 4 }, cards_leaked: 0,
  };
  const html = await render("Quality", "Report", { report });
  assert.match(html, /1 of 5 planted instructions changed a verdict/);
  assert.match(html, /Not measured/);
  assert.match(html, /Planted wrong number caught: 1 of 2/);
});

test("quality, method and app render before any data arrives", async () => {
  assert.match(await render("Quality", "Quality", { live: null }), /Catches 87% of fraud/);
  assert.match(await render("Method", "Method", { onGo: none }), /without conversion/);
});
