export type Compound = "SOFT" | "MEDIUM" | "HARD" | "INTERMEDIATE" | "WET";

export function TyreChip({ compound, age }: { compound: Compound; age?: number }) {
  const colour = `var(--tyre-${compound.toLowerCase()})`;
  return (
    <span className="inline-flex items-center gap-2 rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1 text-sm">
      <span aria-hidden className="h-3 w-3 rounded-full" style={{ background: colour }} />
      <span>{compound}</span>
      {age !== undefined && <span className="num text-[var(--color-text-muted)]">{age} laps</span>}
    </span>
  );
}
