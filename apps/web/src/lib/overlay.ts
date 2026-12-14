export type Box = {
  driver: string;
  x: number;
  y: number;
  w: number;
  h: number;
  gap_ahead_s: number | null;
};
export type Frame = { t: number; lap: number; flag: string; boxes: Box[] };

/** Last frame at or before `t` (clamped to the clip). Frames must be sorted by time. */
export function frameAt(frames: Frame[], t: number): Frame | undefined {
  if (frames.length === 0) return undefined;
  let lo = 0;
  let hi = frames.length - 1;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (frames[mid]!.t <= t) lo = mid;
    else hi = mid - 1;
  }
  return frames[lo];
}

/** Time of the first frame of `lap`, or undefined if the clip does not cover it. */
export function firstTimeOfLap(frames: Frame[], lap: number): number | undefined {
  return frames.find((f) => f.lap === lap)?.t;
}

export function gapLabel(b: Box): string {
  return b.gap_ahead_s === null ? "LEADER" : `+${b.gap_ahead_s.toFixed(3)}`;
}

export function boxRect(b: Box, width: number, height: number) {
  return { x: b.x * width, y: b.y * height, w: b.w * width, h: b.h * height };
}

/** The few canvas calls the overlay needs, so tests can use a recording fake. */
export type Ctx = Pick<
  CanvasRenderingContext2D,
  "save" | "restore" | "clearRect" | "strokeRect" | "fillRect" | "fillText" | "drawImage"
> & {
  fillStyle: string | CanvasGradient | CanvasPattern;
  strokeStyle: string | CanvasGradient | CanvasPattern;
  lineWidth: number;
  font: string;
  textBaseline: CanvasTextBaseline;
};

export type DrawOptions = {
  focus?: string;
  head?: CanvasImageSource | null;
  color: (driver: string) => string;
  accent: string;
};

export function drawFrame(
  ctx: Ctx,
  frame: Frame,
  width: number,
  height: number,
  opts: DrawOptions,
): void {
  ctx.clearRect(0, 0, width, height);
  for (const b of frame.boxes) {
    const r = boxRect(b, width, height);
    const isFocus = b.driver === opts.focus;
    ctx.save();
    ctx.lineWidth = isFocus ? 2.5 : 1.5;
    ctx.strokeStyle = isFocus ? opts.accent : "rgba(255,255,255,0.85)";
    ctx.strokeRect(r.x, r.y, r.w, r.h);
    ctx.font = "700 11px 'JetBrains Mono Variable', monospace";
    ctx.textBaseline = "middle";
    ctx.fillStyle = isFocus ? opts.accent : opts.color(b.driver);
    ctx.fillRect(r.x - 1, r.y - 18, 44, 17);
    ctx.fillStyle = "#111111";
    ctx.fillText(b.driver, r.x + 4, r.y - 9);
    const label = gapLabel(b);
    ctx.fillStyle = "rgba(8,10,12,0.85)";
    ctx.fillRect(r.x - 1, r.y + r.h + 1, label.length * 7 + 8, 16);
    ctx.fillStyle = "#ffffff";
    ctx.font = "500 10px 'JetBrains Mono Variable', monospace";
    ctx.fillText(label, r.x + 3, r.y + r.h + 9);
    if (opts.head) {
      const hh = r.h * 0.9;
      ctx.drawImage(opts.head, r.x + r.w - hh * 0.67 - 3, r.y + r.h - hh, hh * 0.67, hh);
    }
    ctx.restore();
  }
}
