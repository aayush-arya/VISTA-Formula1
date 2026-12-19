import { useEffect, useRef, useState, type FormEvent } from "react";
import { useCopilotChat } from "../api/copilot";
import { t } from "../i18n";
import type { ProviderState } from "../lib/chat";
import { ChatMessageView } from "./ChatMessageView";
import { Panel } from "./Panel";
import { Pill } from "./Pill";
import { EmptyState } from "./states";

type Props = { raceId: string; lap: number; driver?: string; provider: ProviderState };

/** Header pill and explanatory note for whichever provider answers. */
function providerBanner(provider: ProviderState) {
  if (provider.status === "loading") {
    return { pill: <Pill>{t("chat.checking")}</Pill>, note: null, blocked: false };
  }
  if (provider.status === "error") {
    return {
      pill: <Pill tone="warning">{t("chat.unknown")}</Pill>,
      note: t("chat.unknownNote"),
      blocked: false,
    };
  }
  const { info } = provider;
  if (!info.available) {
    return {
      pill: <Pill tone="negative">{t("chat.unavailable")}</Pill>,
      note: t("chat.unavailableNote", { detail: info.detail ?? "" }),
      blocked: true,
    };
  }
  if (info.is_mock) {
    return {
      pill: <Pill tone="warning">{t("chat.mockBadge")}</Pill>,
      note: t("chat.mockNote"),
      blocked: false,
    };
  }
  return {
    pill: <Pill tone="info">{info.model ?? info.provider}</Pill>,
    note: t("chat.liveNote", { model: info.model ?? info.provider }),
    blocked: false,
  };
}

const SUGGESTIONS = ["chat.suggest1", "chat.suggest2", "chat.suggest3", "chat.suggest4"] as const;

export function ChatPanel({ raceId, lap, driver, provider }: Props) {
  const banner = providerBanner(provider);
  const { messages, pending, send, reset } = useCopilotChat({ raceId, lap, driver });
  const [draft, setDraft] = useState("");
  const log = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = log.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (draft.trim().length < 2 || pending || banner.blocked) return;
    void send(draft);
    setDraft("");
  };

  return (
    <Panel
      title={t("copilot.title")}
      className="flex flex-col max-xl:h-[560px] xl:sticky xl:top-20 xl:h-[calc(100vh-6.5rem)]"
      right={banner.pill}
    >
      <div className="flex min-h-0 flex-1 flex-col">
        {banner.note && (
          <p className="border-b border-border px-3 py-2 text-[11px] text-muted">{banner.note}</p>
        )}
        <div
          ref={log}
          role="log"
          aria-live="polite"
          aria-label={t("chat.log")}
          className="min-h-0 flex-1 overflow-y-auto p-3"
        >
          <ol className="space-y-4">
            {messages.length === 0 ? (
              <li>
                <EmptyState title={t("chat.emptyTitle")}>{t("chat.emptyHint")}</EmptyState>
                <div className="mt-3 flex flex-col gap-2">
                  {SUGGESTIONS.map((k) => (
                    <button
                      key={k}
                      type="button"
                      disabled={pending || banner.blocked}
                      onClick={() => void send(t(k))}
                      className="rounded-md border border-border bg-surface-2 px-3 py-2 text-left text-xs hover:border-info/60 disabled:opacity-50"
                    >
                      {t(k)}
                    </button>
                  ))}
                </div>
              </li>
            ) : (
              messages.map((m) => <ChatMessageView key={m.id} message={m} />)
            )}
          </ol>
        </div>
        <form onSubmit={submit} className="space-y-2 border-t border-border p-3">
          <p className="text-[11px] text-muted">
            {t("chat.context", {
              lap,
              driver: driver ? t("chat.contextDriver", { driver }) : "",
            })}
          </p>
          <div className="flex gap-2">
            <label className="flex-1">
              <span className="sr-only">{t("chat.ask")}</span>
              <input
                value={draft}
                disabled={banner.blocked}
                onChange={(e) => setDraft(e.target.value)}
                maxLength={500}
                placeholder={t("chat.placeholder")}
                className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm outline-none placeholder:text-muted focus-visible:border-info"
              />
            </label>
            <button
              type="submit"
              disabled={pending || banner.blocked || draft.trim().length < 2}
              className="h-9 rounded-md bg-accent px-3 text-sm font-semibold text-accent-text disabled:opacity-50"
            >
              {t("chat.send")}
            </button>
          </div>
          {messages.length > 0 && (
            <button type="button" onClick={reset} className="text-[11px] text-muted underline">
              {t("chat.reset")}
            </button>
          )}
        </form>
      </div>
    </Panel>
  );
}
