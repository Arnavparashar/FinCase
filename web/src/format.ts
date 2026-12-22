export const money = (value: number) =>
  value.toLocaleString("en-US", { style: "currency", currency: "USD" });
