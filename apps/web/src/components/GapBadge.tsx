export function GapBadge({ seconds }: { seconds: number }) {
  const sign = seconds >= 0 ? "+" : "-";
  return (
    <span className="num inline-block rounded-md bg-[var(--color-surface-2)] px-2 py-1 text-sm">
      {sign}
      {Math.abs(seconds).toFixed(3)}s
    </span>
  );
}
