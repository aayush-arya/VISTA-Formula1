import type { components } from "../api/schema";
import { t } from "../i18n";
import { type Compound, TyreChip } from "./TyreChip";

type Row = components["schemas"]["DriverStateOut"];
const COMPOUNDS = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"];

const fmt = (n: number | null | undefined, digits = 3) =>
  n === null || n === undefined ? "–" : n.toFixed(digits);

export function TimingTower({ rows }: { rows: Row[] }) {
  return (
    <table className="w-full text-sm">
      <caption className="mb-2 text-left text-xs uppercase tracking-wide text-[var(--color-text-muted)]">
        {t("tower.title")}
      </caption>
      <thead className="text-left text-xs text-[var(--color-text-muted)]">
        <tr>
          <th scope="col" className="px-2">
            {t("tower.pos")}
          </th>
          <th scope="col" className="px-2">
            {t("tower.driver")}
          </th>
          <th scope="col" className="px-2 text-right">
            {t("tower.gapLeader")}
          </th>
          <th scope="col" className="px-2 text-right">
            {t("tower.gapAhead")}
          </th>
          <th scope="col" className="px-2 text-right">
            {t("tower.lastLap")}
          </th>
          <th scope="col" className="px-2">
            {t("tower.tyre")}
          </th>
          <th scope="col" className="px-2 text-right">
            {t("tower.stops")}
          </th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.driver} className="border-t border-[var(--color-border)]">
            <td className="num px-2 py-1">{r.position}</td>
            <th scope="row" className="px-2 py-1 text-left font-medium">
              {r.driver}
              {r.estimated && (
                <span title={t("tower.estimated")} aria-label={t("tower.estimated")}>
                  {" "}
                  *
                </span>
              )}
            </th>
            <td className="num px-2 text-right">
              {r.position === 1 ? "–" : fmt(r.gap_to_leader_s)}
            </td>
            <td className="num px-2 text-right">{fmt(r.gap_to_ahead_s)}</td>
            <td className="num px-2 text-right">{fmt(r.last_lap_s)}</td>
            <td className="px-2">
              {r.compound && COMPOUNDS.includes(r.compound) ? (
                <TyreChip compound={r.compound as Compound} age={r.tyre_life ?? undefined} />
              ) : (
                "–"
              )}
            </td>
            <td className="num px-2 text-right">{r.pit_stops ?? "–"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
