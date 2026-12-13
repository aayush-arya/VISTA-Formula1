import { EmptyState } from "../components/states";
import { t } from "../i18n";

export function Evaluation() {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{t("nav.evaluation")}</h1>
      <div className="mt-4">
        <EmptyState title={t("state.empty")}>{t("soon.evaluation")}</EmptyState>
      </div>
    </section>
  );
}

export function Models() {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{t("nav.models")}</h1>
      <div className="mt-4">
        <EmptyState title={t("state.empty")}>{t("soon.models")}</EmptyState>
      </div>
    </section>
  );
}

export function DataLicensing() {
  return (
    <section>
      <h1 className="text-2xl font-semibold">{t("data.title")}</h1>
      <p className="mt-2 text-[var(--color-text-muted)]">{t("data.intro")}</p>
      <p className="mt-4 rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-sm">
        {t("data.footage")}
      </p>
    </section>
  );
}
