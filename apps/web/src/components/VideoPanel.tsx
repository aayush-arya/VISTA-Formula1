import { type ReactNode, useEffect, useRef, useState } from "react";
import { useOverlay } from "../api/hooks";
import type { components } from "../api/schema";
import silhouette from "../assets/driver-silhouette.png";
import { t } from "../i18n";
import { driverColor } from "../lib/colors";
import { fmtClock } from "../lib/format";
import { drawFrame, firstTimeOfLap, frameAt } from "../lib/overlay";
import { FlagPill } from "./FlagPill";
import { Icon } from "./Icon";
import { Panel } from "./Panel";
import { EmptyState, ErrorState, Skeleton } from "./states";

type Clip = components["schemas"]["ClipSummary"];
const SPEEDS = [0.5, 1, 2] as const;

function useImage(src: string) {
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  useEffect(() => {
    const i = new Image();
    i.onload = () => setImg(i);
    i.src = src;
  }, [src]);
  return img;
}

type Props = {
  clip: Clip | undefined;
  lap: number;
  totalLaps: number;
  onLapChange: (lap: number) => void;
  focus: string | undefined;
  playing: boolean;
  onTogglePlay: () => void;
  /** Rendered under the stage, used for the lap scrubber. */
  children?: ReactNode;
};

/** Placeholder video stage with overlay boxes drawn on a canvas, driven by the overlay JSON. */
export function VideoPanel({
  clip,
  lap,
  totalLaps,
  onLapChange,
  focus,
  playing,
  onTogglePlay,
  children,
}: Props) {
  const overlay = useOverlay(clip?.id);
  const frames = overlay.data?.frames;
  const duration = frames?.at(-1)?.t ?? 0;
  const [time, setTime] = useState(0);
  const [speed, setSpeed] = useState<number>(1);
  const frame = frames ? frameAt(frames, time) : undefined;
  const head = useImage(silhouette);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });

  // Playback clock.
  useEffect(() => {
    if (!playing || duration === 0) return;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = (now - last) / 1000;
      last = now;
      setTime((prev) => Math.min(duration, prev + dt * speed));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, duration]);

  // Pause at the end of the clip.
  useEffect(() => {
    if (playing && duration > 0 && time >= duration) onTogglePlay();
  }, [playing, duration, time, onTogglePlay]);

  // Clip -> page: while playing, the page lap follows the clip.
  const frameLap = frame?.lap;
  useEffect(() => {
    if (playing && frameLap !== undefined) onLapChange(frameLap);
  }, [playing, frameLap, onLapChange]);

  // Page -> clip: scrubbing the lap seeks the clip to the start of that lap. Done during render
  // (not in an effect) so the seek and the new lap land in the same frame.
  const [seen, setSeen] = useState({ lap, frames });
  if (seen.lap !== lap || seen.frames !== frames) {
    setSeen({ lap, frames });
    if (frames && frameAt(frames, time)?.lap !== lap) {
      const target = firstTimeOfLap(frames, lap);
      if (target !== undefined) setTime(target);
    }
  }

  useEffect(() => {
    const el = stageRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(([entry]) => {
      if (entry)
        setSize({
          w: Math.round(entry.contentRect.width),
          h: Math.round(entry.contentRect.height),
        });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [clip?.id, overlay.isSuccess]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !frame || size.w === 0) return;
    const dpr = window.devicePixelRatio || 1;
    canvas.width = size.w * dpr;
    canvas.height = size.h * dpr;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const accent = getComputedStyle(document.documentElement)
      .getPropertyValue("--color-accent")
      .trim();
    drawFrame(ctx, frame, size.w, size.h, {
      focus,
      head,
      color: driverColor,
      accent: accent || "#e10600",
    });
  }, [frame, size, focus, head]);

  if (!clip) {
    return (
      <Panel title={t("video.title")}>
        <div className="p-4">
          <EmptyState title={t("video.none")}>{t("video.noneHint")}</EmptyState>
        </div>
        {children}
      </Panel>
    );
  }

  return (
    <Panel
      title={t("video.title")}
      right={
        <span className="flex items-center gap-3">
          <span className="hidden text-[11px] text-muted sm:inline">{t("video.source")}</span>
          {frame && <FlagPill flag={frame.flag} />}
        </span>
      }
    >
      {overlay.isPending && <Skeleton className="h-[300px] rounded-none" />}
      {overlay.error && (
        <div className="p-4">
          <ErrorState message={overlay.error.message} onRetry={() => void overlay.refetch()} />
        </div>
      )}
      {frame && (
        <div ref={stageRef} className="video-stage">
          <div
            role="img"
            aria-label={t("video.frameLabel", {
              lap: frame.lap,
              flag: frame.flag,
              cars: frame.boxes.length,
            })}
            className="absolute inset-0"
          >
            <canvas ref={canvasRef} aria-hidden="true" className="h-full w-full" />
          </div>
          <div className="absolute bottom-3 left-3 rounded bg-black/75 px-2 py-1 text-[11px] text-white/80">
            {t("video.note")}
          </div>
          <div className="absolute right-3 top-3 border-l-2 border-accent bg-black/80 px-3 py-1.5 text-white">
            <small className="block text-[11px] text-white/70">{t("replay.lap")}</small>
            <b className="num text-lg">
              {frame.lap}{" "}
              <i className="text-xs font-normal not-italic text-white/70">/ {totalLaps}</i>
            </b>
          </div>
        </div>
      )}
      {frames && (
        <div className="flex flex-wrap items-center gap-3 border-b border-border px-3 py-2">
          <button
            type="button"
            onClick={onTogglePlay}
            aria-label={playing ? t("video.pause") : t("video.play")}
            className="grid h-8 w-8 place-items-center rounded-md border border-border hover:bg-surface-2"
          >
            <Icon name={playing ? "pause" : "play"} size={16} />
          </button>
          <span className="num text-xs text-muted">
            {fmtClock(time)} / {fmtClock(duration)}
          </span>
          <span className="text-xs text-muted">
            {t("video.clipRange", { from: clip.start_lap, to: clip.end_lap })}
          </span>
          <button
            type="button"
            onClick={() =>
              setSpeed(
                SPEEDS[(SPEEDS.indexOf(speed as (typeof SPEEDS)[number]) + 1) % SPEEDS.length] ?? 1,
              )
            }
            aria-label={t("video.speed")}
            className="num ml-auto rounded-md border border-border px-2 py-1 text-xs hover:bg-surface-2"
          >
            {speed}×
          </button>
        </div>
      )}
      <div className="p-3">{children}</div>
    </Panel>
  );
}
