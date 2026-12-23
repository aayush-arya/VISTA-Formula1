import { useState } from "react";
import { useEvalRuns } from "../api/hooks";
import { EvaluationTable } from "../components/EvaluationTable";
import { KindTable } from "../components/KindTable";
import { Panel } from "../components/Panel";
import { Pill } from "../components/Pill";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";
import { isStandIn } from "../lib/evalRows";

const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

function Banner({ tone, children }: { tone: "warning" | "info"; children: React.ReactNode }) {
  const cls =
    tone === "warning"
      ? "border-warning/40 bg-warning/10 text-warning"
      : "border-info/40 bg-info/10 text-info";
  return (
    <p role="note" className={`rounded-md border px-3 py-2 text-sm ${cls}`}>
      {children}
    </p>
  );
}

export function Evaluation() {
  const { data, error, isPending, refetch } = useEvalRuns();
  const [runId, setRunId] = useState<string | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const run = data?.find((r) => r.id === runId) ?? data?.[0];
  const config = run?.rows.some((r) => r.config === picked) ? picked : run?.rows[0]?.config;
  const shares = run?.error_analysis.filter((e) => !e.config || e.config === config) ?? [];
  const failures = run?.failures.filter((f) => !f.config || f.config === config) ?? [];
  const standIn = run?.rows.some(isStandIn) ?? false;

  return (
    <section className="mx-auto max-w-[1380px] space-y-4">
      <div>
        <p className="eyebrow">{t("eval.eyebrow")}</p>
        <h1 className="font-display text-3xl font-semibold italic tracking-tight">
          {t("eval.title")}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{t("eval.intro")}</p>
      </div>

      {isPending && <Skeleton className="h-72" />}
      {error && <ErrorState message={error.message} onRetry={() => void refetch()} />}
      {data && data.length === 0 && (
        <EmptyState title={t("eval.noRuns")}>{t("eval.noRunsHint")}</EmptyState>
      )}

      {run && (
        <>
          {data && data.length > 1 && (
            <label className="flex items-center gap-2 text-sm">
              <span className="text-muted">{t("eval.run")}</span>
              <select
                value={run.id}
                onChange={(e) => setRunId(e.target.value)}
                className="h-9 rounded-md border border-border bg-surface px-2 text-sm"
              >
                {data.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.title}
                  </option>
                ))}
              </select>
            </label>
          )}
          {run.is_demo && (
            <Banner tone="warning">
              {t("eval.demoBanner")} <span className="text-muted">{run.note}</span>
            </Banner>
          )}
          {!run.is_demo && standIn && (
            <Banner tone="warning">
              {t("eval.standInBanner")} <span className="text-muted">{run.note}</span>
            </Banner>
          )}
          {run.holdout_used && <Banner tone="info">{t("eval.finalBanner")}</Banner>}

          <Panel
            title={run.title}
            right={
              <span className="flex gap-2">
                {run.races && run.races.length > 0 && (
                  <Pill>{t("eval.races", { n: run.races.length })}</Pill>
                )}
                <Pill>{t("eval.questions", { n: run.n_questions })}</Pill>
              </span>
            }
          >
            <EvaluationTable rows={run.rows} />
            <p className="border-t border-border px-3 py-2 text-xs text-muted">{run.metric}</p>
          </Panel>

          {run.by_kind && run.by_kind.length > 0 && (
            <Panel title={t("eval.kindTitle")}>
              <KindTable rows={run.by_kind} />
            </Panel>
          )}

          <div role="group" aria-label={t("eval.configPicker")} className="flex flex-wrap gap-2">
            {run.rows.map((r) => (
              <button
                key={r.config}
                type="button"
                aria-pressed={r.config === config}
                onClick={() => setPicked(r.config)}
                className={`num rounded-md border px-3 py-1.5 text-sm font-semibold ${
                  r.config === config
                    ? "border-accent bg-accent/15 text-text"
                    : "border-border text-muted hover:border-info/60"
                }`}
              >
                {r.config}
              </button>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title={t("eval.errorTitle")}>
              {shares.length === 0 ? (
                <p className="p-3 text-sm text-muted">{t("eval.noErrors")}</p>
              ) : (
                <ul className="space-y-3 p-3">
                  {shares.map((e) => (
                    <li key={`${e.config}-${e.category}`}>
                      <div className="flex justify-between gap-3 text-sm">
                        <span>{e.category}</span>
                        <span className="num text-muted">
                          {pct(e.share)}
                          {e.count != null && ` · ${t("eval.errorCount", { n: e.count })}`}
                        </span>
                      </div>
                      <div aria-hidden="true" className="mt-1 h-2 rounded-full bg-surface-3">
                        <div
                          className="h-2 rounded-full bg-info/70"
                          style={{ width: pct(e.share) }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>

            <Panel title={t("eval.failuresTitle")}>
              {failures.length === 0 ? (
                <p className="p-3 text-sm text-muted">{t("eval.failuresEmpty")}</p>
              ) : (
                <ul>
                  {failures.map((f) => (
                    <li key={f.id} className="border-b border-border last:border-b-0">
                      <details className="group px-3 py-2">
                        <summary className="flex cursor-pointer items-center gap-2 text-sm marker:content-none">
                          <span className="num text-xs text-muted">{f.id}</span>
                          <span className="font-medium">{f.title}</span>
                        </summary>
                        {f.question ? (
                          <dl className="mt-2 space-y-1 text-sm">
                            <dd className="text-muted">{f.question}</dd>
                            <dt className="eyebrow mt-2">{t("eval.expected")}</dt>
                            <dd className="num">{f.expected}</dd>
                            <dt className="eyebrow mt-2">{t("eval.answered")}</dt>
                            <dd className="num break-words text-muted">{f.answer}</dd>
                          </dl>
                        ) : (
                          <p className="mt-2 text-sm text-muted">{f.detail}</p>
                        )}
                      </details>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </>
      )}
    </section>
  );
}
