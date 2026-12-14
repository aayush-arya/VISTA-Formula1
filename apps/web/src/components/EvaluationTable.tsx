import type { components } from "../api/schema";
import { t } from "../i18n";
import { IntervalBar } from "./IntervalBar";

type Row = components["schemas"]["EvalRow"];
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;

/** Error rate per configuration with its 95% interval, as numbers and as a bar. */
export function EvaluationTable({ rows }: { rows: Row[] }) {
  const max = Math.max(0.01, ...rows.map((r) => r.ci_high)) * 1.1;
  return (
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
          {rows.map((r) => (
            <tr key={r.config} className="border-b border-border last:border-b-0">
              <th scope="row" className="num px-3 py-3 font-semibold">
                {r.config}
              </th>
              <td className="px-3 py-3">{r.system}</td>
              <td className="num px-3 py-3">{pct(r.error_rate)}</td>
              <td className="px-3 py-3">
                <div className="flex items-center gap-3">
                  <IntervalBar value={r.error_rate} low={r.ci_low} high={r.ci_high} max={max} />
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
  );
}
