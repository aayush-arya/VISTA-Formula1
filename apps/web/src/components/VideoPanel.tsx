import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { useOverlay } from "../api/hooks";
import type { components } from "../api/schema";
import silhouette from "../assets/driver-silhouette.png";
import { t } from "../i18n";
import { driverColor } from "../lib/colors";
import { fmtClock } from "../lib/format";
import { drawFrame, frameAt } from "../lib/overlay";
import { buildTimeline } from "../lib/timeline";
import { FlagPill } from "./FlagPill";
import { Icon } from "./Icon";
import { Panel } from "./Panel";
import { EmptyState, ErrorState, Skeleton } from "./states";

type Clip = components["schemas"]["ClipSummary"];
const SPEEDS = [0.5, 1, 2] as const;
/** The video may drift this far from the page clock before the page forces a seek. */
const SEEK_TOLERANCE_S = 0.3;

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

/**
 * The replay stage. A clip with local footage plays in a real video element; a demo clip shows a
 * synthetic placeholder. Either way overlay boxes (when there are any) are drawn on a canvas, and
 * the page's lap and the clip's time stay linked when the clip knows where its laps begin.
 */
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
  const hasVideo = clip?.has_video === true;
  const overlay = useOverlay(clip?.id);
  const frames = overlay.data?.frames;
  const timeline = useMemo(() => (clip ? buildTimeline(clip, frames) : undefined), [clip, frames]);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [mediaDuration, setMediaDuration] = useState(0);
  const [failedClip, setFailedClip] = useState<string>();
  const duration = clip?.duration_s || mediaDuration || frames?.at(-1)?.t || 0;
  const [time, setTime] = useState(0);
  const [speed, setSpeed] = useState<number>(1);
  const frame = frames ? frameAt(frames, time) : undefined;
  const head = useImage(silhouette);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const [size, setSize] = useState({ w: 0, h: 0 });
  const toggle = useRef(onTogglePlay);
  useEffect(() => {
    toggle.current = onTogglePlay;
  });
  const videoFailed = hasVideo && failedClip === clip?.id;

  // Playback clock: the video element's own clock for footage, a timer for the synthetic clip.
  useEffect(() => {
    if (!playing || duration === 0) return;
    const video = hasVideo ? videoRef.current : null;
    let raf = 0;
    if (video) {
      video.playbackRate = speed;
      void Promise.resolve(video.play()).catch(() => toggle.current()); // blocked or undecodable
      const tick = () => {
        setTime(video.currentTime);
        raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
      return () => {
        cancelAnimationFrame(raf);
        video.pause();
      };
    }
    let last = performance.now();
    const tick = (now: number) => {
      const dt = (now - last) / 1000;
      last = now;
      setTime((prev) => Math.min(duration, prev + dt * speed));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, speed, duration, hasVideo]);

  // Pressing play on a finished clip starts it again from the beginning.
  const [wasPlaying, setWasPlaying] = useState(playing);
  if (wasPlaying !== playing) {
    setWasPlaying(playing);
    if (playing && duration > 0 && time >= duration - 0.05) setTime(0);
  }

  // Pause at the end of the clip.
  useEffect(() => {
    if (playing && duration > 0 && time >= duration) onTogglePlay();
  }, [playing, duration, time, onTogglePlay]);

  // Clip -> page: while playing, the page lap follows the clip.
  const clipLap = timeline?.lapAt(time);
  useEffect(() => {
    if (playing && clipLap !== undefined) onLapChange(clipLap);
  }, [playing, clipLap, onLapChange]);

  // Page -> clip: scrubbing the lap seeks the clip to the start of that lap. Done during render
  // (not in an effect) so the seek and the new lap land in the same frame.
  const [seen, setSeen] = useState({ lap, timeline });
  if (seen.lap !== lap || seen.timeline !== timeline) {
    setSeen({ lap, timeline });
    if (timeline && timeline.lapAt(time) !== lap) {
      const target = timeline.timeOfLap(lap);
      if (target !== undefined) setTime(target);
    }
  }

  // The page clock is the source of truth: move the video when the page seeks it. While playing
  // the page clock follows the video, so this stays a no-op.
  useEffect(() => {
    const video = videoRef.current;
    if (video && Math.abs(video.currentTime - time) > SEEK_TOLERANCE_S) video.currentTime = time;
  }, [time]);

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
  }, [clip?.id, overlay.isSuccess, hasVideo, videoFailed]);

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

  const showStage = hasVideo ? !videoFailed : Boolean(frame);
  const stageNote = !hasVideo
    ? t("video.note")
    : frame
      ? (overlay.data?.note ?? t("video.noteLocal"))
      : t("video.noOverlay");

  return (
    <Panel
      title={t("video.title")}
      right={
        <span className="flex items-center gap-3">
          <span className="hidden text-[11px] text-muted sm:inline">
            {hasVideo ? t("video.sourceLocal") : t("video.source")}
          </span>
          {frame && <FlagPill flag={frame.flag} />}
        </span>
      }
    >
      {!hasVideo && overlay.isPending && <Skeleton className="h-[300px] rounded-none" />}
      {!hasVideo && overlay.error && (
        <div className="p-4">
          <ErrorState message={overlay.error.message} onRetry={() => void overlay.refetch()} />
        </div>
      )}
      {videoFailed && (
        <div className="p-4">
          <ErrorState message={t("video.error")} onRetry={() => setFailedClip(undefined)} />
        </div>
      )}
      {showStage && (
        <div ref={stageRef} className="video-stage" data-real={hasVideo || undefined}>
          {hasVideo && (
            <video
              ref={videoRef}
              src={`/api/video/${encodeURIComponent(clip.id)}/stream`}
              aria-label={t("video.mediaLabel", { title: clip.title })}
              className="absolute inset-0 h-full w-full bg-black object-contain"
              preload="metadata"
              playsInline
              muted
              onLoadedMetadata={(e) => {
                const d = e.currentTarget.duration;
                if (Number.isFinite(d)) setMediaDuration(d);
              }}
              onEnded={() => {
                if (playing) onTogglePlay();
              }}
              onError={() => setFailedClip(clip.id)}
            />
          )}
          {frame && (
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
          )}
          <div className="absolute bottom-3 left-3 rounded bg-black/75 px-2 py-1 text-[11px] text-white/80">
            {stageNote}
          </div>
          <div className="absolute right-3 top-3 border-l-2 border-accent bg-black/80 px-3 py-1.5 text-white">
            <small className="block text-[11px] text-white/70">{t("replay.lap")}</small>
            <b className="num text-lg">
              {clipLap ?? lap}{" "}
              <i className="text-xs font-normal not-italic text-white/70">/ {totalLaps}</i>
            </b>
          </div>
        </div>
      )}
      {(frames || (hasVideo && !videoFailed)) && (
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
          {hasVideo && !timeline && (
            <span className="text-xs text-warning">{t("video.noSync")}</span>
          )}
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
