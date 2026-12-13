const STYLES: Record<string, { label: string; colour: string }> = {
  GREEN: { label: "Green flag", colour: "var(--color-positive)" },
  YELLOW: { label: "Yellow flag", colour: "var(--color-warning)" },
  SC: { label: "Safety car", colour: "var(--color-warning)" },
  VSC: { label: "Virtual safety car", colour: "var(--color-warning)" },
  RED: { label: "Red flag", colour: "var(--color-negative)" },
  UNKNOWN: { label: "Status unknown", colour: "var(--color-text-muted)" },
};

/** Flag state pill. Always carries a text label, never colour alone. */
export function FlagPill({ flag }: { flag: string }) {
  const s = STYLES[flag] ?? STYLES.UNKNOWN!;
  return (
    <span
      className="inline-flex items-center gap-2 rounded-md border px-2 py-1 text-xs font-medium"
      style={{ borderColor: s.colour }}
    >
      <span aria-hidden className="h-2 w-2 rounded-full" style={{ background: s.colour }} />
      {s.label}
    </span>
  );
}
