import { useDataSources } from "../api/hooks";
import { Icon } from "../components/Icon";
import { Panel } from "../components/Panel";
import { Pill } from "../components/Pill";
import { ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";
import type { StringKey } from "../i18n/en";

const TONE = { in_use: "positive", optional: "warning", planned: "neutral" } as const;

export function DataLicensing() {
  const { data, error, isPending, refetch } = useDataSources();
  return (
    <section className="mx-auto max-w-[1380px] space-y-4">
      <div>
        <p className="eyebrow">{t("data.eyebrow")}</p>
        <h1 className="font-display text-3xl font-semibold italic tracking-tight">
          {t("data.title")}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{t("data.intro")}</p>
      </div>

      <aside
        aria-labelledby="footage-policy"
        className="flex gap-3 rounded-lg border border-warning/40 bg-warning/10 p-4"
      >
        <Icon name="data" size={20} />
        <div>
          <h2 id="footage-policy" className="text-sm font-semibold text-warning">
            {t("data.policyTitle")}
          </h2>
          <p className="mt-1 text-sm">{t("data.footage")}</p>
        </div>
      </aside>

      <Panel title={t("data.sourcesTitle")}>
        {isPending && <Skeleton className="m-3 h-48" />}
        {error && (
          <div className="p-3">
            <ErrorState message={error.message} onRetry={() => void refetch()} />
          </div>
        )}
        {data && (
          <div
            className="overflow-x-auto"
            role="region"
            aria-label={t("data.sourcesCaption")}
            tabIndex={0}
          >
            <table className="w-full text-left text-sm">
              <caption className="sr-only">{t("data.sourcesCaption")}</caption>
              <thead className="text-xs text-muted">
                <tr className="border-b border-border">
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("data.col.source")}
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("data.col.provides")}
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("data.col.access")}
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("data.col.licence")}
                  </th>
                  <th scope="col" className="px-3 py-2 font-medium">
                    {t("data.col.redistributed")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.map((s) => (
                  <tr key={s.id} className="border-b border-border align-top last:border-b-0">
                    <th scope="row" className="px-3 py-3 font-semibold">
                      <span className="block">{s.name}</span>
                      <Pill tone={TONE[s.status as keyof typeof TONE] ?? "neutral"}>
                        {t(`data.status.${s.status}` as StringKey)}
                      </Pill>
                    </th>
                    <td className="px-3 py-3">{s.provides}</td>
                    <td className="px-3 py-3 text-muted">{s.access}</td>
                    <td className="px-3 py-3 text-muted">{s.licence}</td>
                    <td className="px-3 py-3">
                      <span className="font-medium">
                        {t(`data.redistribution.${s.redistribution}` as StringKey)}
                      </span>
                      <span className="mt-1 block text-xs text-muted">{s.redistribution_note}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>

      <p className="text-xs text-muted">{t("data.attribution")}</p>
    </section>
  );
}
