/**
 * Abstract circuit used by the track map. It is a synthetic shape, NOT any real circuit layout.
 * Cars are placed by race gap (gap / lap time) behind the start/finish line, not by GPS.
 */
export type Pt = readonly [number, number];

export const VIEW_W = 400;
export const VIEW_H = 190;

const CONTROL: Pt[] = [
  [44, 121],
  [30, 88],
  [64, 52],
  [110, 60],
  [165, 66],
  [201, 36],
  [250, 22],
  [289, 53],
  [330, 60],
  [354, 105],
  [324, 150],
  [290, 158],
  [250, 146],
  [200, 160],
  [145, 174],
  [90, 160],
];

const SAMPLES_PER_SPAN = 24;

/** Closed Catmull-Rom spline sampled into a dense polyline (also used to draw the path). */
function sample(control: Pt[]): Pt[] {
  const n = control.length;
  const out: Pt[] = [];
  for (let i = 0; i < n; i++) {
    const p0 = control[(i - 1 + n) % n]!;
    const p1 = control[i]!;
    const p2 = control[(i + 1) % n]!;
    const p3 = control[(i + 2) % n]!;
    for (let s = 0; s < SAMPLES_PER_SPAN; s++) {
      const t = s / SAMPLES_PER_SPAN;
      const t2 = t * t;
      const t3 = t2 * t;
      const c = (a: number, b: number, cc: number, d: number) =>
        0.5 *
        (2 * b +
          (-a + cc) * t +
          (2 * a - 5 * b + 4 * cc - d) * t2 +
          (-a + 3 * b - 3 * cc + d) * t3);
      out.push([c(p0[0], p1[0], p2[0], p3[0]), c(p0[1], p1[1], p2[1], p3[1])]);
    }
  }
  return out;
}

export const POINTS: Pt[] = sample(CONTROL);

const CUMULATIVE: number[] = (() => {
  const acc = [0];
  for (let i = 1; i <= POINTS.length; i++) {
    const a = POINTS[i - 1]!;
    const b = POINTS[i % POINTS.length]!;
    acc.push(acc[i - 1]! + Math.hypot(b[0] - a[0], b[1] - a[1]));
  }
  return acc;
})();

export const TOTAL_LENGTH = CUMULATIVE[CUMULATIVE.length - 1]!;

export function pathD(): string {
  return `M${POINTS.map(([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`).join("L")}Z`;
}

/** Point on the circuit at `fraction` of a lap (0 = start/finish line); wraps around. */
export function pointAt(fraction: number): Pt {
  const f = ((fraction % 1) + 1) % 1;
  const target = f * TOTAL_LENGTH;
  let i = 1;
  while (i < CUMULATIVE.length - 1 && CUMULATIVE[i]! < target) i++;
  const a = POINTS[i - 1]!;
  const b = POINTS[i % POINTS.length]!;
  const span = CUMULATIVE[i]! - CUMULATIVE[i - 1]!;
  const u = span === 0 ? 0 : (target - CUMULATIVE[i - 1]!) / span;
  return [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u];
}

/** Lap fraction for a car `gapS` seconds behind the leader, who sits on the line. */
export function fractionForGap(gapS: number, lapTimeS: number): number {
  if (!(lapTimeS > 0)) return 0;
  const behind = Math.min(Math.max(gapS, 0) / lapTimeS, 0.999);
  return 1 - behind;
}
