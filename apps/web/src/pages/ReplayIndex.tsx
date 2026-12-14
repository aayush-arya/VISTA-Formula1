import { Navigate } from "react-router";
import { useRaces } from "../api/hooks";
import { EmptyState, ErrorState, Skeleton } from "../components/states";
import { t } from "../i18n";

/** /replay opens the first available race, or explains why there is none. */
export function ReplayIndex() {
  const { data, error, isPending, refetch } = useRaces();
  if (isPending) return <Skeleton className="h-64" />;
  if (error) return <ErrorState message={error.message} onRetry={() => void refetch()} />;
  const first = data[0];
  if (!first) return <EmptyState title={t("state.empty")}>{t("library.empty")}</EmptyState>;
  return <Navigate to={`/races/${first.id}`} replace />;
}
