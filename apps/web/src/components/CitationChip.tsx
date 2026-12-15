import type { components } from "../api/schema";
import { t } from "../i18n";
import { Pill } from "./Pill";

type Citation = components["schemas"]["CitationEventOut"];

type ChipProps = { citation: Citation; open: boolean; onToggle: () => void; panelId: string };

/** Inline citation tag. Opening it shows the retrieved rule text in a `CitationPanel`. */
export function CitationChip({ citation, open, onToggle, panelId }: ChipProps) {
  return (
    <button
      type="button"
      aria-expanded={open}
      aria-controls={panelId}
      aria-label={`${t("citation.label", { id: citation.id })}. ${t("citation.show")}`}
      onClick={onToggle}
      className="num mx-0.5 rounded-md border border-info/50 bg-info/10 px-1.5 py-0.5 text-[11px] font-semibold text-info hover:bg-info/20"
    >
      {citation.id}
    </button>
  );
}

/** The retrieved text behind a citation, so a claim can be checked against its source. */
export function CitationPanel({ citation, id }: { citation: Citation; id: string }) {
  return (
    <div
      id={id}
      role="region"
      aria-label={t("citation.label", { id: citation.id })}
      className="rounded-md border-l-2 border-info bg-surface-2 p-3 text-xs"
    >
      <div className="mb-1 flex flex-wrap items-center gap-2">
        <b className="text-text">
          {citation.article} · {citation.title}
        </b>
        {citation.synthetic && <Pill tone="warning">{t("citation.synthetic")}</Pill>}
      </div>
      <p className="leading-relaxed text-muted">{citation.text}</p>
    </div>
  );
}
