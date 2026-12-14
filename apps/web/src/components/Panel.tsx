import type { ReactNode } from "react";

/** Titled surface used by every replay block. */
export function Panel({
  title,
  right,
  children,
  className = "",
}: {
  title: string;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`overflow-hidden rounded-lg border border-border bg-surface ${className}`}>
      <header className="flex min-h-11 items-center justify-between gap-3 border-b border-border px-3 py-2">
        <h2 className="eyebrow">{title}</h2>
        {right}
      </header>
      {children}
    </section>
  );
}
