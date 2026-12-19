import { describe, expect, test } from "vitest";
import { driverColor } from "./colors";
import {
  type Ctx,
  type Frame,
  boxRect,
  drawFrame,
  firstTimeOfLap,
  frameAt,
  gapLabel,
} from "./overlay";
import { POINTS, TOTAL_LENGTH, fractionForGap, pathD, pointAt } from "./track";

const frames: Frame[] = [0, 0.25, 0.5, 0.75, 1].map((t, i) => ({
  t,
  lap: 10 + Math.floor(i / 2),
  flag: "GREEN",
  boxes: [],
}));

describe("track", () => {
  test("circuit is a closed loop with positive length", () => {
    expect(TOTAL_LENGTH).toBeGreaterThan(500);
    expect(pathD().startsWith("M")).toBe(true);
    expect(pathD().endsWith("Z")).toBe(true);
    expect(POINTS.length).toBeGreaterThan(100);
  });
  test("pointAt wraps around and starts at the first control point", () => {
    expect(pointAt(0)[0]).toBeCloseTo(44, 0);
    expect(pointAt(1)[0]).toBeCloseTo(pointAt(0)[0], 6);
    expect(pointAt(-0.25)[1]).toBeCloseTo(pointAt(0.75)[1], 6);
  });
  test("a car further behind sits earlier on the lap", () => {
    expect(fractionForGap(0, 90)).toBe(1);
    expect(fractionForGap(9, 90)).toBeCloseTo(0.9, 6);
    expect(fractionForGap(500, 90)).toBeLessThan(1);
    expect(fractionForGap(5, 0)).toBe(0);
  });
});

describe("overlay", () => {
  test("frameAt picks the last frame at or before t and clamps", () => {
    expect(frameAt(frames, 0.3)?.t).toBe(0.25);
    expect(frameAt(frames, -5)?.t).toBe(0);
    expect(frameAt(frames, 99)?.t).toBe(1);
    expect(frameAt([], 1)).toBeUndefined();
  });
  test("firstTimeOfLap finds the start of a lap or nothing", () => {
    expect(firstTimeOfLap(frames, 11)).toBe(0.5);
    expect(firstTimeOfLap(frames, 99)).toBeUndefined();
  });
  test("labels and pixel rects", () => {
    expect(gapLabel({ driver: "A", x: 0, y: 0, w: 0, h: 0, gap_ahead_s: null })).toBe("LEADER");
    expect(gapLabel({ driver: "A", x: 0, y: 0, w: 0, h: 0, gap_ahead_s: 1.5 })).toBe("+1.500");
    expect(
      boxRect({ driver: "A", x: 0.5, y: 0.25, w: 0.1, h: 0.2, gap_ahead_s: null }, 200, 100),
    ).toEqual({
      x: 100,
      y: 25,
      w: 20,
      h: 20,
    });
  });
  test("drawFrame draws a box and label per driver and highlights focus", () => {
    const calls: string[] = [];
    const ctx = {
      fillStyle: "",
      strokeStyle: "",
      lineWidth: 0,
      font: "",
      textBaseline: "alphabetic",
      save: () => calls.push("save"),
      restore: () => calls.push("restore"),
      clearRect: () => calls.push("clear"),
      strokeRect: () => calls.push("stroke"),
      fillRect: () => calls.push("fillRect"),
      fillText: (t: string) => calls.push(`text:${t}`),
      drawImage: () => calls.push("image"),
    } as unknown as Ctx;
    const frame: Frame = {
      t: 0,
      lap: 1,
      flag: "GREEN",
      boxes: [
        { driver: "ALP", x: 0.1, y: 0.4, w: 0.1, h: 0.1, gap_ahead_s: null },
        { driver: "BRV", x: 0.3, y: 0.4, w: 0.1, h: 0.1, gap_ahead_s: 1.234 },
      ],
    };
    drawFrame(ctx, frame, 400, 200, {
      focus: "BRV",
      head: {} as CanvasImageSource,
      color: () => "#fff",
      accent: "#e10600",
    });
    expect(calls.filter((c) => c === "stroke")).toHaveLength(2);
    expect(calls).toContain("text:ALP");
    expect(calls).toContain("text:+1.234");
    expect(calls.filter((c) => c === "image")).toHaveLength(2);
  });
});

test("driverColor is deterministic", () => {
  expect(driverColor("ALP")).toBe(driverColor("ALP"));
  expect(driverColor("ALP")).toMatch(/^#[0-9a-f]{6}$/);
});

test("time and gap formatting", async () => {
  const { fmtLap, fmtGap, fmtClock } = await import("./format");
  expect(fmtLap(83.456)).toBe("1:23.456");
  expect(fmtLap(59.9)).toBe("0:59.900");
  expect(fmtLap(null)).toBe("–");
  expect(fmtGap(1.5)).toBe("+1.500");
  expect(fmtGap(undefined)).toBe("–");
  expect(fmtClock(75)).toBe("01:15");
  expect(fmtClock(-3)).toBe("00:00");
});

test("percent formatting keeps one decimal and never invents a value", async () => {
  const { fmtPercent } = await import("./format");
  expect(fmtPercent(0.94)).toBe("0.9 %");
  expect(fmtPercent(8.74)).toBe("8.7 %");
  expect(fmtPercent(0)).toBe("0.0 %");
  expect(fmtPercent(null)).toBe("–");
  expect(fmtPercent(undefined)).toBe("–");
  expect(fmtPercent(Number.NaN)).toBe("–");
});
