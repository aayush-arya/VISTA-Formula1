import type { components } from "../api/schema";
import { t } from "../i18n";
import { fmtGap, fmtLap } from "../lib/format";
import { MetricCard } from "./MetricCard";

type Driver = components["schemas"]["DriverStateOut"];

type Props = { lap: number; totalLaps: number; flag: string; focus: Driver | undefined };

/** Values derived directly from the race state. Model predictions are not connected yet. */
export function MetricsStrip({ lap, totalLaps, flag, focus }: Props) {
  return (
    <div>
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">
        <MetricCard label={t("metrics.lap")} value={`${lap} / ${totalLaps}`} hint={flag} />
        <MetricCard
          label={t("metrics.gapAhead")}
          value={focus && focus.position > 1 ? fmtGap(focus.gap_to_ahead_s) : "–"}
          hint={focus?.driver}
        />
        <MetricCard
          label={t("metrics.gapLeader")}
          value={focus && focus.position > 1 ? fmtGap(focus.gap_to_leader_s) : "–"}
          hint={focus?.driver}
        />
        <MetricCard
          label={t("metrics.tyre")}
          value={focus?.tyre_life != null ? `${focus.tyre_life} laps` : "–"}
          hint={focus?.compound ?? undefined}
        />
        <MetricCard
          label={t("metrics.lastLap")}
          value={fmtLap(focus?.last_lap_s)}
          hint={focus?.driver}
        />
      </div>
      <p className="mt-2 text-xs text-muted">{t("metrics.note")}</p>
    </div>
  );
}
