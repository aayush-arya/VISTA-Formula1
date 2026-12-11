export function MetricCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <section className="rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
      <h2 className="text-xs uppercase tracking-wide text-[var(--color-text-muted)]">{label}</h2>
      <p className="num text-xl">{value}</p>
      {hint && <p className="text-xs text-[var(--color-text-muted)]">{hint}</p>}
    </section>
  );
}
