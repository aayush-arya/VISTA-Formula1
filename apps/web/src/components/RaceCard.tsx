import { Link } from "react-router";
import type { components } from "../api/schema";
import { t } from "../i18n";
import { Pill } from "./Pill";

type Race = components["schemas"]["RaceSummary"];

/** Decorative abstract circuit; the real layout is not available, so every card gets a generic shape. */
function CircuitThumb({ variant }: { variant: number }) {
  const d =
    variant % 2
      ? "M19 48c5-28 44-38 65-16s57 28 78 0"
      : "M18 49c20-35 49-10 73-25 27-16 63 7 70 35";
  return (
    <svg viewBox="0 0 180 80" aria-hidden="true" className="h-full w-full p-6">
      <path
        d={d}
        fill="none"
        stroke="#78838e"
        strokeWidth="7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

type Props = { race: Race; index: number; selected: boolean; onSelect: () => void };

export function RaceCard({ race, index, selected, onSelect }: Props) {
  return (
    <article
      className={`overflow-hidden rounded-lg border bg-surface transition-colors ${
        selected ? "border-info" : "border-border hover:border-info/60"
      }`}
    >
      <button
        type="button"
        onClick={onSelect}
        aria-pressed={selected}
        className="block w-full text-left"
      >
        <div className="relative h-[105px] bg-gradient-to-br from-surface-2 to-surface-3">
          <CircuitThumb variant={index} />
          <span className="absolute right-3 top-3">
            <Pill>{race.year}</Pill>
          </span>
        </div>
        <div className="p-3">
          <h2 className="text-sm font-semibold">{race.name}</h2>
          <p className="mt-1 text-xs text-muted">
            <span className="num">{race.laps}</span> {t("library.laps")} ·{" "}
            <span className="num">{race.drivers}</span> {t("library.drivers")}
          </p>
          <p className="mt-2 text-xs text-info">
            <span className="num">{race.clips.length}</span>{" "}
            {t(race.clips.length === 1 ? "library.clip" : "library.clips")}
            {race.is_demo && <span className="ml-2 text-warning">{t("demo.tag")}</span>}
          </p>
        </div>
      </button>
      <div className="border-t border-border px-3 py-2">
        <Link
          to={`/races/${race.id}`}
          className="text-xs font-semibold text-info hover:underline focus-visible:underline"
        >
          {t("library.open")}
          <span className="sr-only">: {race.name}</span>
        </Link>
      </div>
    </article>
  );
}
