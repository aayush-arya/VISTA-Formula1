import type { KeyboardEvent } from "react";
import { t } from "../i18n";

type Props = { lap: number; max: number; onChange: (lap: number) => void };

export function LapScrubber({ lap, max, onChange }: Props) {
  const clamp = (n: number) => Math.min(max, Math.max(1, n));
  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.shiftKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) {
      e.preventDefault();
      onChange(clamp(lap + (e.key === "ArrowRight" ? 5 : -5)));
    }
  };
  return (
    <div>
      <label htmlFor="lap-scrubber" className="flex justify-between text-sm">
        <span>{t("replay.scrubber")}</span>
        <span className="num">
          {t("replay.lap")} {lap} / {max}
        </span>
      </label>
      <input
        id="lap-scrubber"
        type="range"
        min={1}
        max={max}
        step={1}
        value={lap}
        onChange={(e) => onChange(clamp(Number(e.target.value)))}
        onKeyDown={onKeyDown}
        aria-valuetext={`${t("replay.lap")} ${lap} of ${max}`}
        className="mt-2 w-full accent-[var(--color-accent)]"
      />
      <p className="text-xs text-[var(--color-text-muted)]">{t("replay.shortcuts")}</p>
    </div>
  );
}
