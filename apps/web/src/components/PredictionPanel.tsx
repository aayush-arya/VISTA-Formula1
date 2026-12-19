import { useDegradation } from "../api/hooks";
import { t } from "../i18n";
import { fmtDelta } from "../lib/format";
import { MetricCard } from "./MetricCard";
import { Panel } from "./Panel";
import { Pill } from "./Pill";
import { EmptyState, Skeleton } from "./states";

const AHEAD = 5;

type Props = { raceId: string; driver: string | undefined; lap: number };

/**
 * The tyre-pace baseline for the focused driver, kept visibly apart from the measured values
 * above it. It says what it is (a development baseline), what it was fitted on and what is not
 * built yet, so a number here is never mistaken for a validated result.
 */
export function PredictionPanel({ raceId, driver, lap }: Props) {
  const now = useDegradation(driver ? { race_id: raceId, driver, lap, laps_ahead: 0 } : undefined);
  const later = useDegradation(
    driver ? { race_id: raceId, driver, lap, laps_ahead: AHEAD } : undefined,
  );
  const info = now.data;
  const stale = now.isPlaceholderData || later.isPlaceholderData;

  return (
    <Panel title={t("predict.title")} right={<Pill tone="warning">{t("predict.badge")}</Pill>}>
      <div className="p-3" aria-busy={stale || undefined}>
        {!driver ? (
          <p className="text-sm text-muted">{t("predict.pick")}</p>
        ) : now.error ? (
          <EmptyState title={t("predict.unavailable")}>{now.error.message}</EmptyState>
        ) : !info ? (
          <div className="grid grid-cols-2 gap-3">
            <Skeleton className="h-24" />
            <Skeleton className="h-24" />
          </div>
        ) : (
          <>
            <div className={`grid grid-cols-2 gap-3 ${stale ? "opacity-60" : ""}`}>
              <MetricCard
                label={t("predict.now")}
                value={fmtDelta(info.predicted_delta_s)}
                hint={t("predict.hintNow", {
                  compound: info.compound,
                  age: info.tyre_life_at_prediction,
                })}
              />
              <MetricCard
                label={t("predict.ahead", { n: AHEAD })}
                value={later.data ? fmtDelta(later.data.predicted_delta_s) : "–"}
                hint={
                  later.data
                    ? t("predict.hintAhead", { age: later.data.tyre_life_at_prediction })
                    : undefined
                }
              />
            </div>
            <p className="mt-2 text-xs text-muted">
              {t("predict.scope", {
                laps: info.n_training_laps.toLocaleString("en-US"),
                races: info.trained_on.length,
              })}{" "}
              {info.is_demo && <b>{t("predict.demo")}</b>}{" "}
              {info.trained_on.includes(raceId) && <b>{t("predict.inSample")}</b>}{" "}
              {t("predict.caveat")}
            </p>
          </>
        )}
      </div>
    </Panel>
  );
}
