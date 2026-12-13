import { Link } from "react-router";
import type { components } from "../api/schema";
import { t } from "../i18n";

type Race = components["schemas"]["RaceSummary"];

export function RaceCard({ race }: { race: Race }) {
  return (
    <article className="rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
      <h2 className="text-lg font-medium">{race.name}</h2>
      <p className="num text-sm text-[var(--color-text-muted)]">{race.year}</p>
      <p className="mt-2 text-sm">
        <span className="num">{race.laps}</span> {t("library.laps")} ·{" "}
        <span className="num">{race.drivers}</span> {t("library.drivers")} ·{" "}
        <span className="num">{race.clips.length}</span> {t("library.clips")}
      </p>
      {race.is_demo && <p className="mt-2 text-xs text-[var(--color-warning)]">{t("demo.tag")}</p>}
      <Link
        to={`/races/${race.id}`}
        className="mt-3 inline-block rounded-md bg-[var(--color-accent)] px-3 py-1 text-sm text-[var(--color-accent-text)]"
      >
        {t("library.open")}
        <span className="sr-only">: {race.name}</span>
      </Link>
    </article>
  );
}
