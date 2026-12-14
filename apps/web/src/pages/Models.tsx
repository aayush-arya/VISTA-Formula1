import { useModels } from "../api/hooks";
import { Panel } from "../components/Panel";
import { Pill } from "../components/Pill";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";

export function Models() {
  const { data, error, isPending, refetch } = useModels();
  return (
    <section className="mx-auto max-w-[1380px] space-y-4">
      <div>
        <p className="eyebrow">{t("models.eyebrow")}</p>
        <h1 className="font-display text-3xl font-semibold italic tracking-tight">
          {t("models.title")}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{t("models.intro")}</p>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {isPending && (
          <>
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </>
        )}
        {error && (
          <div className="col-span-full">
            <ErrorState message={error.message} onRetry={() => void refetch()} />
          </div>
        )}
        {data?.map((m) => (
          <article key={m.id} className="rounded-lg border border-border bg-surface p-4">
            <div className="flex items-start justify-between gap-3">
              <h2 className="text-base font-semibold">{m.name}</h2>
              <Pill tone={m.status === "baseline" ? "warning" : "neutral"}>
                {t(m.status === "baseline" ? "models.status.baseline" : "models.status.planned")}
              </Pill>
            </div>
            <p className="mt-2 text-sm text-muted">
              <span className="font-medium text-text">{t("models.method")}: </span>
              {m.method}
            </p>

            {m.metrics.length > 0 ? (
              <div className="mt-3">
                <p className="text-xs text-muted">{m.metric_name}</p>
                <dl className="mt-2 grid grid-cols-3 gap-2">
                  {m.metrics.map((x) => (
                    <div key={x.label} className="rounded-md border border-border bg-surface-2 p-2">
                      <dt className="text-xs text-muted">{x.label}</dt>
                      <dd className="num text-lg font-semibold">
                        {x.value.toFixed(3)}
                        <span className="ml-1 text-xs font-normal text-muted">{x.unit}</span>
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            ) : (
              <p className="mt-3 text-sm text-muted">{t("models.noMetrics")}</p>
            )}

            <p className="mt-3 text-sm text-muted">
              <span className="font-medium text-text">{t("models.limits")}: </span>
              {m.limitation}
            </p>
            {(m.evidence || m.card) && (
              <p className="num mt-3 text-xs text-muted">
                {m.evidence && t("models.evidence", { id: m.evidence })}
                {m.evidence && m.card && " · "}
                {m.card && t("models.card", { path: m.card })}
              </p>
            )}
          </article>
        ))}
      </div>

      <Panel title={t("models.calibrationTitle")}>
        <div className="p-4">
          <EmptyState title={t("state.empty")}>{t("models.calibrationEmpty")}</EmptyState>
        </div>
      </Panel>
    </section>
  );
}
