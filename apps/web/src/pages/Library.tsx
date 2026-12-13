import { useState } from "react";
import { RaceCard } from "../components/RaceCard";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { useRaces } from "../api/hooks";
import { t } from "../i18n";

export function Library() {
  const { data, error, isPending, refetch } = useRaces();
  const [query, setQuery] = useState("");
  const races = (data ?? []).filter((r) => r.name.toLowerCase().includes(query.toLowerCase()));

  return (
    <section>
      <h1 className="text-2xl font-semibold">{t("library.title")}</h1>
      <label className="mt-4 block text-sm">
        <span className="sr-only">{t("library.search")}</span>
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={t("library.search")}
          className="w-64 rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1"
        />
      </label>
      <div className="mt-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {isPending && (
          <>
            <Skeleton className="h-36" />
            <Skeleton className="h-36" />
            <Skeleton className="h-36" />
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
        {races.map((r) => (
          <RaceCard key={r.id} race={r} />
        ))}
      </div>
    </section>
  );
}
