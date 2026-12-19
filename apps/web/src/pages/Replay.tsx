import { useCallback, useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router";
import { useCopilotInfo, useRaceState, useRaces } from "../api/hooks";
import { ChatPanel } from "../components/ChatPanel";
import { FlagPill } from "../components/FlagPill";
import { LapScrubber } from "../components/LapScrubber";
import { MetricsStrip } from "../components/MetricsStrip";
import { PredictionPanel } from "../components/PredictionPanel";
import { SafetyCarPanel } from "../components/SafetyCarPanel";
import { TimingTower } from "../components/TimingTower";
import { TrackMap } from "../components/TrackMap";
import { VideoPanel } from "../components/VideoPanel";
import type { ProviderState } from "../lib/chat";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";

const isFormField = (el: EventTarget | null): boolean =>
  el instanceof HTMLElement && ["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName);
const isButton = (el: EventTarget | null): boolean =>
  el instanceof HTMLElement && el.tagName === "BUTTON";

export function Replay() {
  const { raceId = "" } = useParams();
  const races = useRaces();
  const info = useCopilotInfo();
  const provider: ProviderState = info.data
    ? { status: "ready", info: info.data }
    : info.isError
      ? { status: "error" }
      : { status: "loading" };
  const race = races.data?.find((r) => r.id === raceId);
  const [params] = useSearchParams();
  const clip = race?.clips.find((c) => c.id === params.get("clip")) ?? race?.clips[0];
  const totalLaps = race?.laps ?? 1;
  const [lapState, setLap] = useState<number | null>(null);
  const [playing, setPlaying] = useState(false);
  const [focusState, setFocus] = useState<string | undefined>();
  const lap = lapState ?? clip?.start_lap ?? 1;
  const state = useRaceState(raceId, lap);
  const rows = state.data?.drivers;
  const focusCode = focusState ?? rows?.[0]?.driver;
  const focus = rows?.find((d) => d.driver === focusCode);
  const togglePlay = useCallback(() => setPlaying((p) => !p), []);

  // Keyboard: Left/Right = 1 lap, Shift = 5 laps, Home/End = first/last, Space = play/pause.
  // Arrow keys still work with a button focused (for example after clicking Play).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey || isFormField(e.target)) return;
      const step = e.shiftKey ? 5 : 1;
      const clamp = (n: number) => Math.min(totalLaps, Math.max(1, n));
      if (e.key === "ArrowRight") setLap(clamp(lap + step));
      else if (e.key === "ArrowLeft") setLap(clamp(lap - step));
      else if (e.key === "Home") setLap(1);
      else if (e.key === "End") setLap(totalLaps);
      else if (e.key === " ") {
        if (isButton(e.target)) return; // the focused button handles Space itself
        togglePlay();
      } else return;
      e.preventDefault();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [lap, totalLaps, togglePlay]);

  if (races.error)
    return <ErrorState message={races.error.message} onRetry={() => void races.refetch()} />;
  if (races.data && !race) return <EmptyState title={t("state.empty")}>{raceId}</EmptyState>;

  return (
    <section>
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="font-display text-2xl font-semibold">
          {race ? race.name : t("replay.title")}
        </h1>
        {state.data && <FlagPill flag={state.data.flag} />}
      </div>

      <div className="mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 space-y-4">
          <div className="grid gap-4 lg:grid-cols-[minmax(0,1.5fr)_minmax(300px,0.85fr)]">
            <VideoPanel
              clip={clip}
              lap={lap}
              totalLaps={totalLaps}
              onLapChange={setLap}
              focus={focusCode}
              playing={playing}
              onTogglePlay={togglePlay}
            >
              {race ? (
                <LapScrubber lap={lap} max={totalLaps} onChange={setLap} />
              ) : (
                <Skeleton className="h-12" />
              )}
            </VideoPanel>
            {rows ? (
              <TrackMap drivers={rows} focus={focusCode} onFocusChange={setFocus} />
            ) : (
              <Skeleton className="h-72" />
            )}
          </div>
          {state.data ? (
            <MetricsStrip lap={lap} totalLaps={totalLaps} flag={state.data.flag} focus={focus} />
          ) : (
            <Skeleton className="h-24" />
          )}
          <PredictionPanel raceId={raceId} driver={focusCode} lap={lap} />
          <SafetyCarPanel raceId={raceId} lap={lap} />
          {state.isPending && <Skeleton className="h-64" />}
          {state.error && !state.data && (
            <ErrorState message={state.error.message} onRetry={() => void state.refetch()} />
          )}
          {rows && (
            <TimingTower
              rows={rows}
              lap={lap}
              totalLaps={totalLaps}
              focus={focusCode}
              onFocus={setFocus}
            />
          )}
        </div>
        <ChatPanel raceId={raceId} lap={lap} driver={focusCode} provider={provider} />
      </div>
    </section>
  );
}
