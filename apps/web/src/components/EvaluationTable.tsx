import type { components } from "../api/schema";
import { t } from "../i18n";
import { isStandIn } from "../lib/evalRows";
import { IntervalBar } from "./IntervalBar";
import { Pill } from "./Pill";

type Row = components["schemas"]["EvalRow"];
const pct = (v: number) => `${(v * 100).toFixed(1)}%`;
const pts = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(1)}`;

function Diff({ row }: { row: Row }) {
  if (row.diff_vs_ref === null || row.diff_vs_ref === undefined) {
    return <span className="text-muted">{t("eval.reference")}</span>;
  }
  const lo = row.diff_lo ?? row.diff_vs_ref;
  const hi = row.diff_hi ?? row.diff_vs_ref;
  const clear = hi < 0 || lo > 0;
  // Lower error is better, so a clearly negative change is the good direction.
  const tone = !clear ? "text-muted" : hi < 0 ? "text-positive" : "text-negative";
  return (
    <span className={`num whitespace-nowrap ${tone}`}>
      {pts(row.diff_vs_ref)} {t("eval.points")}
      <span className="block text-xs text-muted">
        [{pts(lo)}, {pts(hi)}]
        <span className="sr-only"> {clear ? t("eval.diffClear") : t("eval.diffUnclear")}</span>
      </span>
    </span>
  );
}

/** Error rate per configuration with its 95% interval, as numbers and as a bar. */
export function EvaluationTable({ rows }: { rows: Row[] }) {
  const max = Math.max(0.01, ...rows.map((r) => r.ci_high)) * 1.1;
  const ref = rows.find((r) => r.ref)?.ref ?? rows[0]?.config ?? "";
  const showProvider = rows.some((r) => r.provider);
  const showDiff = rows.some((r) => r.diff_vs_ref !== null && r.diff_vs_ref !== undefined);
  const showQuality = rows.some((r) => r.answered_rate !== null && r.answered_rate !== undefined);
  const th = "px-3 py-2 font-medium";
  return (
    <div className="overflow-x-auto" role="region" aria-label={t("eval.tableCaption")} tabIndex={0}>
      <table className="w-full text-left text-sm">
        <caption className="sr-only">{t("eval.tableCaption")}</caption>
        <thead className="text-xs text-muted">
          <tr className="border-b border-border">
            <th scope="col" className={th}>
              {t("eval.col.config")}
            </th>
            <th scope="col" className={th}>
              {t("eval.col.system")}
            </th>
            {showProvider && (
              <th scope="col" className={th}>
                {t("eval.col.provider")}
              </th>
            )}
            <th scope="col" className={th}>
              {t("eval.col.error")}
            </th>
            <th scope="col" className={th}>
              {t("eval.col.interval")}
            </th>
            {showDiff && (
              <th scope="col" className={th}>
                {t("eval.col.diff", { ref })}
              </th>
            )}
            {showQuality && (
              <>
                <th scope="col" className={th}>
                  {t("eval.col.answered")}
                </th>
                <th scope="col" className={th}>
                  {t("eval.col.unsupported")}
                </th>
              </>
            )}
            <th scope="col" className={th}>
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
              <td className="min-w-[9rem] px-3 py-3">{r.system}</td>
              {showProvider && (
                <td className="px-3 py-3">
                  <span className="num whitespace-nowrap text-xs">{r.provider}</span>
                  {isStandIn(r) && (
                    <span className="ml-2 align-middle">
                      <Pill tone="warning">{t("eval.standIn")}</Pill>
                    </span>
                  )}
                </td>
              )}
              <td className="num px-3 py-3">{pct(r.error_rate)}</td>
              <td className="px-3 py-3">
                <div className="flex items-center gap-3">
                  <IntervalBar value={r.error_rate} low={r.ci_low} high={r.ci_high} max={max} />
                  <span className="num whitespace-nowrap text-xs text-muted">
                    {pct(r.ci_low)} to {pct(r.ci_high)}
                  </span>
                </div>
              </td>
              {showDiff && (
                <td className="px-3 py-3">
                  <Diff row={r} />
                </td>
              )}
              {showQuality && (
                <>
                  <td className="num px-3 py-3 text-muted">
                    {r.answered_rate == null ? "–" : pct(r.answered_rate)}
                  </td>
                  <td className="num px-3 py-3 text-muted">
                    {r.unsupported_rate == null ? "–" : pct(r.unsupported_rate)}
                  </td>
                </>
              )}
              <td className="num px-3 py-3 text-muted">{r.n}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
