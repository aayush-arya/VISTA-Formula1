import { useHealth } from "../api/hooks";
import { t } from "../i18n";

/** Persistent label shown whenever the API serves the synthetic demo bundle. */
export function DemoTag() {
  const { data } = useHealth();
  if (!data?.is_demo) return null;
  return (
    <span
      title={t("demo.tagHint")}
      className="rounded-md border border-[var(--color-warning)] px-2 py-1 text-xs font-medium text-[var(--color-warning)]"
    >
      {t("demo.tag")}
    </span>
  );
}
