import type { components } from "../api/schema";
import { t } from "../i18n";
import { driverColor } from "../lib/colors";
import { fmtGap, fmtLap } from "../lib/format";
import { Panel } from "./Panel";
import { type Compound, TyreChip } from "./TyreChip";

type Row = components["schemas"]["DriverStateOut"];
const COMPOUNDS = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"];

type Props = {
  rows: Row[];
  lap: number;
  totalLaps: number;
  focus?: string;
  onFocus?: (driver: string) => void;
};

export function TimingTower({ rows, lap, totalLaps, focus, onFocus }: Props) {
  return (
    <Panel
      title={t("tower.title")}
      right={
        <span className="num rounded-full border border-border bg-surface-2 px-2 py-1 text-[11px] text-muted">
          {t("replay.lap")} {lap} / {totalLaps}
        </span>
      }
    >
      <div className="overflow-x-auto" role="region" aria-label={t("tower.title")} tabIndex={0}>
        <table className="w-full min-w-[560px] text-sm">
          <thead className="bg-surface-2/50 text-left text-[11px] uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">
                {t("tower.pos")}
              </th>
              <th scope="col" className="px-3 py-2">
                {t("tower.driver")}
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                {t("tower.gapLeader")}
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                {t("tower.gapAhead")}
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                {t("tower.lastLap")}
              </th>
              <th scope="col" className="px-3 py-2">
                {t("tower.tyre")}
              </th>
              <th scope="col" className="px-3 py-2 text-right">
                {t("tower.stops")}
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={r.driver}
                className={`border-t border-border ${r.driver === focus ? "bg-accent/10" : ""}`}
                aria-selected={r.driver === focus}
              >
                <td className="num px-3 py-2">{r.position}</td>
                <th scope="row" className="px-3 py-2 text-left font-medium">
                  <button
                    type="button"
                    onClick={() => onFocus?.(r.driver)}
                    className="flex items-center gap-2 rounded hover:text-accent-warm"
                  >
                    <i
                      aria-hidden="true"
                      className="h-[18px] w-[3px] rounded-sm"
                      style={{ background: driverColor(r.driver) }}
                    />
                    {r.driver}
                    {r.estimated && (
                      <span title={t("tower.estimated")} aria-label={t("tower.estimated")}>
                        *
                      </span>
                    )}
                  </button>
                </th>
                <td className="num px-3 py-2 text-right">
                  {r.position === 1 ? "–" : fmtGap(r.gap_to_leader_s)}
                </td>
                <td className="num px-3 py-2 text-right">{fmtGap(r.gap_to_ahead_s)}</td>
                <td className="num px-3 py-2 text-right">{fmtLap(r.last_lap_s)}</td>
                <td className="px-3 py-2">
                  {r.compound && COMPOUNDS.includes(r.compound) ? (
                    <TyreChip compound={r.compound as Compound} age={r.tyre_life ?? undefined} />
                  ) : (
                    "–"
                  )}
                </td>
                <td className="num px-3 py-2 text-right">{r.pit_stops ?? "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
