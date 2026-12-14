import { useEvalRuns } from "../api/hooks";
import { IntervalBar } from "../components/IntervalBar";
import { Panel } from "../components/Panel";
import { Pill } from "../components/Pill";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";

const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

export function Evaluation() {
  const { data, error, isPending, refetch } = useEvalRuns();
  const run = data?.[0];
  const max = run ? Math.max(0.01, ...run.rows.map((r) => r.ci_high)) * 1.1 : 1;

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
          {run.is_demo && (
            <p
              role="note"
              className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-warning"
            >
              {t("eval.demoBanner")} <span className="text-muted">{run.note}</span>
            </p>
          )}

          <Panel
            title={run.title}
            right={<Pill>{t("eval.questions", { n: run.n_questions })}</Pill>}
          >
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <caption className="sr-only">{t("eval.tableCaption")}</caption>
                <thead className="text-xs text-muted">
                  <tr className="border-b border-border">
                    <th scope="col" className="px-3 py-2 font-medium">
                      {t("eval.col.config")}
                    </th>
                    <th scope="col" className="px-3 py-2 font-medium">
                      {t("eval.col.system")}
                    </th>
                    <th scope="col" className="px-3 py-2 font-medium">
                      {t("eval.col.error")}
                    </th>
                    <th scope="col" className="px-3 py-2 font-medium">
                      {t("eval.col.interval")}
                    </th>
                    <th scope="col" className="px-3 py-2 font-medium">
                      {t("eval.col.n")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {run.rows.map((r) => (
                    <tr key={r.config} className="border-b border-border last:border-b-0">
                      <th scope="row" className="num px-3 py-3 font-semibold">
                        {r.config}
                      </th>
                      <td className="px-3 py-3">{r.system}</td>
                      <td className="num px-3 py-3">{pct(r.error_rate)}</td>
                      <td className="px-3 py-3">
                        <div className="flex items-center gap-3">
                          <IntervalBar
                            value={r.error_rate}
                            low={r.ci_low}
                            high={r.ci_high}
                            max={max}
                          />
                          <span className="num whitespace-nowrap text-xs text-muted">
                            {pct(r.ci_low)} to {pct(r.ci_high)}
                          </span>
                        </div>
                      </td>
                      <td className="num px-3 py-3 text-muted">{r.n}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="border-t border-border px-3 py-2 text-xs text-muted">{run.metric}</p>
          </Panel>

          <div className="grid gap-4 lg:grid-cols-2">
            <Panel title={t("eval.errorTitle")}>
              <ul className="space-y-3 p-3">
                {run.error_analysis.map((e) => (
                  <li key={e.category}>
                    <div className="flex justify-between text-sm">
                      <span>{e.category}</span>
                      <span className="num text-muted">{pct(e.share)}</span>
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
            </Panel>

            <Panel title={t("eval.failuresTitle")}>
              {run.failures.length === 0 ? (
                <p className="p-3 text-sm text-muted">{t("eval.failuresEmpty")}</p>
              ) : (
                <ul>
                  {run.failures.map((f) => (
                    <li key={f.id} className="border-b border-border last:border-b-0">
                      <details className="group px-3 py-2">
                        <summary className="flex cursor-pointer items-center gap-2 text-sm marker:content-none">
                          <span className="num text-xs text-muted">{f.id}</span>
                          <span className="font-medium">{f.title}</span>
                        </summary>
                        <p className="mt-2 text-sm text-muted">{f.detail}</p>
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
