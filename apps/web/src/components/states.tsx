import type { ReactNode } from "react";
import { t } from "../i18n";

export function Skeleton({ className = "", label }: { className?: string; label?: string }) {
  return (
    <div
      role="status"
      aria-label={label ?? t("state.loading")}
      className={`animate-pulse rounded-md bg-[var(--color-surface-2)] ${className}`}
    />
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-md border border-dashed border-[var(--color-border)] p-6 text-center">
      <p className="font-medium">{title}</p>
      {children && <p className="mt-1 text-sm text-[var(--color-text-muted)]">{children}</p>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="rounded-md border border-[var(--color-negative)] p-4">
      <p className="font-medium">{t("state.error")}</p>
      <p className="text-sm text-[var(--color-text-muted)]">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 rounded-md bg-[var(--color-surface-2)] px-3 py-1 text-sm"
        >
          {t("state.retry")}
        </button>
      )}
    </div>
  );
}
