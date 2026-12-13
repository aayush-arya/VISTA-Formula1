import { useState } from "react";
import { useParams } from "react-router";
import { useRaceState, useRaces } from "../api/hooks";
import { FlagPill } from "../components/FlagPill";
import { LapScrubber } from "../components/LapScrubber";
import { MetricCard } from "../components/MetricCard";
import { TimingTower } from "../components/TimingTower";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";

export function Replay() {
  const { raceId = "" } = useParams();
  const races = useRaces();
  const [lap, setLap] = useState(1);
  const race = races.data?.find((r) => r.id === raceId);
  const state = useRaceState(raceId, lap);

  if (races.error)
    return <ErrorState message={races.error.message} onRetry={() => void races.refetch()} />;
  if (races.data && !race) return <EmptyState title={t("state.empty")}>{raceId}</EmptyState>;

  return (
    <section>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">{race ? race.name : t("replay.title")}</h1>
        {state.data && <FlagPill flag={state.data.flag} />}
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[3fr_2fr]">
        <div className="space-y-4">
          <EmptyState title={t("replay.video")}>{t("replay.videoSoon")}</EmptyState>
          {race ? (
            <LapScrubber lap={lap} max={race.laps} onChange={setLap} />
          ) : (
            <Skeleton className="h-12" />
          )}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <MetricCard label={t("replay.lap")} value={race ? `${lap} / ${race.laps}` : "–"} />
            <MetricCard
              label={t("replay.driversRunning")}
              value={state.data ? String(state.data.drivers.length) : "–"}
            />
            <MetricCard label={t("replay.flag")} value={state.data ? state.data.flag : "–"} />
          </div>
        </div>
        <div className="space-y-4">
          <EmptyState title={t("replay.map")}>{t("replay.mapSoon")}</EmptyState>
          <EmptyState title={t("replay.copilot")}>{t("replay.copilotSoon")}</EmptyState>
        </div>
      </div>

      <div className="mt-6">
        {state.isPending && <Skeleton className="h-64" />}
        {state.error && !state.data && (
          <ErrorState message={state.error.message} onRetry={() => void state.refetch()} />
        )}
        {state.data && <TimingTower rows={state.data.drivers} />}
      </div>
    </section>
  );
}
