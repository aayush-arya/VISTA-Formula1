import type { ReactNode } from "react";

const TONES = {
  neutral: "border-border bg-surface-2 text-muted",
  positive: "border-positive/40 bg-positive/10 text-positive",
  warning: "border-warning/40 bg-warning/10 text-warning",
  info: "border-info/40 bg-info/10 text-info",
  negative: "border-negative/40 bg-negative/10 text-negative",
} as const;

export function Pill({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: keyof typeof TONES;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-bold tracking-wide ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}
