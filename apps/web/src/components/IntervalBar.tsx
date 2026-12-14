import { t } from "../i18n";

/** A value with its interval drawn on a 0..max scale. The numbers are also in the table, so this is decorative. */
export function IntervalBar({
  value,
  low,
  high,
  max,
}: {
  value: number;
  low: number;
  high: number;
  max: number;
}) {
  const pct = (v: number) => `${Math.min(100, Math.max(0, (v / max) * 100))}%`;
  return (
    <div
      aria-hidden="true"
      data-testid="interval-bar"
      className="relative h-2 w-full min-w-[120px] rounded-full bg-surface-3"
      title={t("eval.col.interval")}
    >
      <div
        className="absolute top-0 h-2 rounded-full bg-info/40"
        style={{ left: pct(low), width: `calc(${pct(high)} - ${pct(low)})` }}
      />
      <div
        className="absolute -top-0.5 h-3 w-1 rounded-sm bg-accent"
        style={{ left: `calc(${pct(value)} - 2px)` }}
      />
    </div>
  );
}
