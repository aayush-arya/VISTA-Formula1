import { useState } from "react";
import { useRaces } from "../api/hooks";
import { ClipList } from "../components/ClipList";
import { Icon } from "../components/Icon";
import { RaceCard } from "../components/RaceCard";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";

type SourceFilter = "all" | "demo" | "real";

export function Library() {
  const { data, error, isPending, refetch } = useRaces();
  const [query, setQuery] = useState("");
  const [source, setSource] = useState<SourceFilter>("all");
  const [selectedId, setSelectedId] = useState<string | undefined>();

  const races = (data ?? []).filter(
    (r) =>
      r.name.toLowerCase().includes(query.toLowerCase()) &&
      (source === "all" || (source === "demo") === r.is_demo),
  );
  const selected = races.find((r) => r.id === selectedId) ?? races[0];

  return (
    <section className="mx-auto max-w-[1380px] space-y-4">
      <div>
        <p className="eyebrow">{t("library.eyebrow")}</p>
        <h1 className="font-display text-3xl font-semibold italic tracking-tight">
          {t("library.title")}
        </h1>
        <p className="mt-1 max-w-3xl text-sm text-muted">{t("library.intro")}</p>
      </div>

      <div className="flex flex-wrap gap-2">
        <label className="flex h-9 min-w-[220px] flex-1 items-center gap-2 rounded-md border border-border bg-surface px-3 text-muted">
          <Icon name="library" size={16} />
          <span className="sr-only">{t("library.search")}</span>
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("library.search")}
            className="w-full bg-transparent text-sm text-text outline-none placeholder:text-muted"
          />
        </label>
        <label className="flex h-9 items-center gap-2 rounded-md border border-border bg-surface px-3 text-sm text-muted">
          {t("library.source")}
          <select
            value={source}
            onChange={(e) => setSource(e.target.value as SourceFilter)}
            className="bg-transparent text-text"
          >
            <option value="all">{t("library.sourceAll")}</option>
            <option value="demo">{t("library.sourceDemo")}</option>
            <option value="real">{t("library.sourceReal")}</option>
          </select>
        </label>
      </div>

      <div className="grid gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(320px,0.8fr)]">
        <div className="grid content-start gap-3 sm:grid-cols-2">
          {isPending && (
            <>
              <Skeleton className="h-52" />
              <Skeleton className="h-52" />
            </>
          )}
          {error && (
            <div className="col-span-full">
              <ErrorState message={error.message} onRetry={() => void refetch()} />
            </div>
          )}
          {data && races.length === 0 && (
            <div className="col-span-full">
              <EmptyState title={t("state.empty")}>{t("library.empty")}</EmptyState>
            </div>
          )}
          {races.map((r, i) => (
            <RaceCard
              key={r.id}
              race={r}
              index={i}
              selected={r.id === selected?.id}
              onSelect={() => setSelectedId(r.id)}
            />
          ))}
        </div>
        <ClipList race={selected} />
      </div>
    </section>
  );
}
