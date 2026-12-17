import type { components } from "../api/schema";
import { t } from "../i18n";
import { en } from "../i18n/en";

type KindRow = components["schemas"]["KindRow"];
const pct = (v: number) => `${(v * 100).toFixed(0)}%`;

const kindLabel = (kind: string): string =>
  (en as Record<string, string>)[`eval.kind.${kind}`] ?? kind;

/** Error rate for every configuration and question kind: shows what each one can and cannot answer. */
export function KindTable({ rows }: { rows: KindRow[] }) {
  const kinds = [...new Set(rows.map((r) => r.kind))];
  const configs = [...new Set(rows.map((r) => r.config))];
  const cell = (config: string, kind: string) =>
    rows.find((r) => r.config === config && r.kind === kind);
  return (
    <div className="overflow-x-auto" role="region" aria-label={t("eval.kindCaption")} tabIndex={0}>
      <table className="w-full text-left text-sm">
        <caption className="sr-only">{t("eval.kindCaption")}</caption>
        <thead className="text-xs text-muted">
          <tr className="border-b border-border">
            <th scope="col" className="px-3 py-2 font-medium">
              {t("eval.col.config")}
            </th>
            {kinds.map((k) => (
              <th key={k} scope="col" className="px-3 py-2 font-medium">
                {kindLabel(k)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {configs.map((c) => (
            <tr key={c} className="border-b border-border last:border-b-0">
              <th scope="row" className="num px-3 py-2 font-semibold">
                {c}
              </th>
              {kinds.map((k) => {
                const r = cell(c, k);
                return (
                  <td key={k} className="num px-3 py-2">
                    {r ? (
                      <>
                        {pct(r.error_rate)}
                        {r.mae != null && (
                          <span className="block text-xs text-muted">MAE {r.mae.toFixed(2)}</span>
                        )}
                      </>
                    ) : (
                      <span className="text-muted">–</span>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-t border-border px-3 py-2 text-xs text-muted">{t("eval.kindHint")}</p>
    </div>
  );
}
