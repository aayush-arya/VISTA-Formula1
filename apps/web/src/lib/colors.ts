/** Neutral per-driver colours, assigned deterministically from the code. Not real team colours. */
const PALETTE = [
  "#f2c230",
  "#4da3ff",
  "#2fbf71",
  "#e8392f",
  "#a979ff",
  "#ff7926",
  "#3fd0c9",
  "#e45fa8",
];

export function driverColor(code: string): string {
  let sum = 0;
  for (const ch of code) sum += ch.charCodeAt(0);
  return PALETTE[sum % PALETTE.length]!;
}
