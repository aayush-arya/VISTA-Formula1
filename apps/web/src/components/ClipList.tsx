import { Link } from "react-router";
import type { components } from "../api/schema";
import { t } from "../i18n";
import { fmtClock } from "../lib/format";
import { Icon } from "./Icon";
import { Panel } from "./Panel";
import { Pill } from "./Pill";
import { EmptyState } from "./states";

type Race = components["schemas"]["RaceSummary"];

export function ClipList({ race }: { race: Race | undefined }) {
  return (
    <Panel
      title={t("library.clipsTitle")}
      right={
        race && (
          <Pill>{`${race.clips.length} ${t(race.clips.length === 1 ? "library.clip" : "library.clips")}`}</Pill>
        )
      }
    >
      {!race || race.clips.length === 0 ? (
        <div className="p-4">
          <EmptyState title={t("state.empty")}>{t("library.clipsEmpty")}</EmptyState>
        </div>
      ) : (
        <ul>
          {race.clips.map((clip) => (
            <li key={clip.id} className="border-b border-border last:border-b-0">
              <Link
                to={`/races/${race.id}?clip=${encodeURIComponent(clip.id)}`}
                className="grid grid-cols-[32px_1fr_auto_18px] items-center gap-3 px-3 py-3 hover:bg-surface-2"
              >
                <span className="grid h-8 w-8 place-items-center rounded-full border border-border">
                  <Icon name="play" size={14} />
                </span>
                <span>
                  <b className="block text-sm font-medium">{clip.title}</b>
                  <small className="text-xs text-muted">
                    {t("library.laps.range", { from: clip.start_lap, to: clip.end_lap })} ·{" "}
                    {race.is_demo
                      ? t("library.clipDemo")
                      : clip.has_video
                        ? t("library.clipLocal")
                        : t("video.title")}
                  </small>
                </span>
                <span className="num text-xs text-muted">
                  {clip.duration_s > 0 ? fmtClock(clip.duration_s) : "—"}
                </span>
                <Icon name="arrow" size={16} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
