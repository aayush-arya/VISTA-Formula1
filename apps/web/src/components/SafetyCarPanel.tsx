import { useSafetyCar } from "../api/hooks";
import { t } from "../i18n";
import { fmtPercent } from "../lib/format";
import { MetricCard } from "./MetricCard";
import { Panel } from "./Panel";
import { Pill } from "./Pill";
import { EmptyState, Skeleton } from "./states";

const WINDOW = 10;

type Props = { raceId: string; lap: number };

/**
 * A rough safety-car prior for the next laps. It is race-wide (no driver needed), says what it was
 * fitted on, and refuses to show a number while a safety car is already out or when the server
 * has no usable model. It never says how long a safety car will last, because nothing here does.
 */
export function SafetyCarPanel({ raceId, lap }: Props) {
  const q = useSafetyCar({ race_id: raceId, lap, laps_ahead: WINDOW });
  const info = q.data;
  const stale = q.isPlaceholderData;

  return (
    <Panel title={t("safety.title")} right={<Pill tone="warning">{t("safety.badge")}</Pill>}>
      <div className="p-3" aria-busy={stale || undefined}>
        {q.error ? (
          <EmptyState title={t("safety.unavailable")}>{q.error.message}</EmptyState>
        ) : !info ? (
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
        ) : (
          <>
            {info.safety_car_running ? (
              <p className={`text-sm ${stale ? "opacity-60" : ""}`}>{t("safety.running")}</p>
            ) : (
              <div className={`grid grid-cols-2 gap-3 ${stale ? "opacity-60" : ""}`}>
                <MetricCard
                  label={t("safety.next")}
                  value={fmtPercent(info.chance_next_lap_percent)}
                  hint={t(info.yellow_flag_this_lap ? "safety.hintYellow" : "safety.hintClear")}
                />
                <MetricCard
                  label={t("safety.within", { n: info.laps_ahead })}
                  value={fmtPercent(info.chance_within_laps_ahead_percent)}
                />
              </div>
            )}
            <p className="mt-2 text-xs text-muted">
              {t("safety.scope", {
                events: info.safety_car_starts_seen,
                races: info.n_training_races,
              })}{" "}
              {info.is_demo && <b>{t("safety.demo")}</b>}{" "}
              {info.race_in_training_data && <b>{t("safety.inSample")}</b>}
            </p>
          </>
        )}
      </div>
    </Panel>
  );
}
