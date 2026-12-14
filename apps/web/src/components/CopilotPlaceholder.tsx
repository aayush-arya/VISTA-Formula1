import { t } from "../i18n";
import { Panel } from "./Panel";

/** Reserves the copilot column. The chat itself is built in a later phase. */
export function CopilotPlaceholder() {
  return (
    <Panel title={t("copilot.title")} className="xl:sticky xl:top-20 xl:h-[calc(100vh-6.5rem)]">
      <div className="p-4 text-sm">
        <p className="font-medium">{t("replay.copilotSoon")}</p>
        <p className="mt-1 text-muted">{t("copilot.hint")}</p>
      </div>
    </Panel>
  );
}
