// From docs/baselines.md. tests/logic.test.ts fails if the two disagree.
export const DETECTOR = {
  budget: 20,
  bestRecall: 0.897,
  systems: [
    { name: "Fraud model", recall: 0.874, low: 0.836, high: 0.916, precision: 0.589 },
    { name: "Simple rules", recall: 0.477, low: 0.453, high: 0.505, precision: 0.321 },
  ],
};
