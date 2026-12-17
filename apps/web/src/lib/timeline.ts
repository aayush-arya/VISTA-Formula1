import { firstTimeOfLap, frameAt, type Frame } from "./overlay";

/** Maps between clip time (seconds into the video) and race laps. */
export type Timeline = {
  /** Lap on screen at clip time `t`. */
  lapAt: (t: number) => number | undefined;
  /** Clip time at which `lap` begins, or undefined if the clip does not cover it. */
  timeOfLap: (lap: number) => number | undefined;
};

type ClipLaps = { start_lap: number; end_lap: number; lap_starts_s?: number[] | null };

/**
 * Prefer the hand-annotated lap start times (`lap_starts_s`) when the clip has them, otherwise the
 * lap numbers carried by overlay frames. With neither there is no link between video and laps.
 */
export function buildTimeline(clip: ClipLaps, frames: Frame[] | undefined): Timeline | undefined {
  const starts = clip.lap_starts_s;
  if (starts && starts.length === clip.end_lap - clip.start_lap + 1) {
    return {
      lapAt: (t) => {
        let lo = 0;
        let hi = starts.length - 1;
        while (lo < hi) {
          const mid = Math.ceil((lo + hi) / 2);
          if (starts[mid]! <= t) lo = mid;
          else hi = mid - 1;
        }
        return clip.start_lap + lo; // before the first start, the first lap
      },
      timeOfLap: (lap) => starts[lap - clip.start_lap],
    };
  }
  if (frames && frames.length > 0) {
    return {
      lapAt: (t) => frameAt(frames, t)?.lap,
      timeOfLap: (lap) => firstTimeOfLap(frames, lap),
    };
  }
  return undefined;
}
