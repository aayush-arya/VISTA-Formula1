import { t } from "../i18n";
import type { ToolStep } from "../lib/chat";

const brief = (args: Record<string, unknown>) =>
  Object.entries(args)
    .filter(([, v]) => v !== null && v !== undefined)
    .map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`)
    .join(" ");

/** One tool call: its name, status and latency, with arguments and the raw result on demand. */
export function ToolCallChip({ step }: { step: ToolStep }) {
  const r = step.result;
  const ms = r ? Math.round(r.latency_s * 1000) : 0;
  const status = !r ? t("tool.running") : r.ok ? t("tool.ok", { ms }) : t("tool.failed", { ms });
  const tone = !r ? "text-muted" : r.ok ? "text-positive" : "text-negative";
  return (
    <details className="group rounded-md border border-border bg-surface-2/60 text-xs">
      <summary
        aria-label={t("tool.label", { name: step.name, status })}
        className="flex cursor-pointer items-center gap-2 px-2 py-1.5 marker:content-none"
      >
        <span aria-hidden="true" className={`font-bold ${tone}`}>
          {!r ? "…" : r.ok ? "✓" : "✕"}
        </span>
        <span className="num font-semibold text-text">{step.name}</span>
        <span className="num min-w-0 flex-1 truncate text-muted">{brief(step.arguments)}</span>
        <span className="num whitespace-nowrap text-muted">{r ? `${ms} ms` : ""}</span>
      </summary>
      <div className="space-y-2 border-t border-border p-2">
        <div>
          <p className="eyebrow">{t("tool.args")}</p>
          <pre className="num mt-1 max-h-32 overflow-auto whitespace-pre-wrap text-muted">
            {JSON.stringify(step.arguments, null, 2)}
          </pre>
        </div>
        {r && (
          <div>
            <p className="eyebrow">{t("tool.result")}</p>
            <pre className="num mt-1 max-h-48 overflow-auto whitespace-pre-wrap text-muted">
              {r.ok ? JSON.stringify(r.data, null, 2) : (r.error ?? "")}
            </pre>
          </div>
        )}
      </div>
    </details>
  );
}
