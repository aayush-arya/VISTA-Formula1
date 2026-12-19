/** 83.456 -> "1:23.456". Returns an en dash when the time is missing. */
export function fmtLap(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "–";
  const m = Math.floor(seconds / 60);
  const s = seconds - m * 60;
  return `${m}:${s.toFixed(3).padStart(6, "0")}`;
}

/** 1.5 -> "+1.500". Returns an en dash when the gap is missing. */
export function fmtGap(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "–";
  return `+${seconds.toFixed(3)}`;
}

/** 75 -> "01:15". */
export function fmtClock(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(total / 60)).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
}

/** 0.4213 -> "+0.42 s", -0.3 -> "-0.30 s". Returns an en dash when the value is missing. */
export function fmtDelta(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "–";
  return `${seconds < 0 ? "-" : "+"}${Math.abs(seconds).toFixed(2)} s`;
}

/** 9.34 -> "9.3 %". Returns an en dash when the value is missing. */
export function fmtPercent(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "–";
  return `${value.toFixed(1)} %`;
}
