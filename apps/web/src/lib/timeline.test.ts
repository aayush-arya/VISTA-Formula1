import { buildTimeline } from "./timeline";

const clip = { start_lap: 10, end_lap: 12, lap_starts_s: [0, 90, 181.5] as number[] | null };
const frames = [
  { t: 0, lap: 3, flag: "GREEN", boxes: [] },
  { t: 5, lap: 4, flag: "GREEN", boxes: [] },
];

test("annotated lap starts map time to laps and back", () => {
  const tl = buildTimeline(clip, undefined)!;
  expect(tl.lapAt(0)).toBe(10);
  expect(tl.lapAt(89.9)).toBe(10);
  expect(tl.lapAt(90)).toBe(11);
  expect(tl.lapAt(500)).toBe(12); // past the end stays on the last lap
  expect(tl.timeOfLap(11)).toBe(90);
  expect(tl.timeOfLap(12)).toBe(181.5);
  expect(tl.timeOfLap(13)).toBeUndefined(); // the clip does not cover it
  expect(tl.timeOfLap(9)).toBeUndefined();
});

test("a start time later than zero still shows the first lap before it", () => {
  const tl = buildTimeline({ ...clip, lap_starts_s: [4, 90, 181.5] }, undefined)!;
  expect(tl.lapAt(1)).toBe(10);
});

test("annotated starts win over overlay frames", () => {
  expect(buildTimeline(clip, frames)!.timeOfLap(11)).toBe(90);
});

test("without annotations the overlay frames carry the laps", () => {
  const tl = buildTimeline({ ...clip, lap_starts_s: null }, frames)!;
  expect(tl.lapAt(6)).toBe(4);
  expect(tl.timeOfLap(4)).toBe(5);
});

test("a start list of the wrong length is ignored", () => {
  expect(buildTimeline({ ...clip, lap_starts_s: [0, 90] }, undefined)).toBeUndefined();
});

test("with no annotations and no frames the video and laps are not linked", () => {
  expect(buildTimeline({ ...clip, lap_starts_s: null }, undefined)).toBeUndefined();
  expect(buildTimeline({ ...clip, lap_starts_s: null }, [])).toBeUndefined();
});
