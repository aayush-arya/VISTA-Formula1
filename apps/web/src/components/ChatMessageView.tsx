import { Fragment, useId, useState } from "react";
import { t } from "../i18n";
import type { AssistantMessage, ChatMessage } from "../lib/chat";
import { CitationChip, CitationPanel } from "./CitationChip";
import { Pill } from "./Pill";
import { Skeleton } from "./states";
import { ToolCallChip } from "./ToolCallChip";

const TAG = /(\[rule:[^\]]+\])/;

type AnswerProps = {
  message: AssistantMessage;
  openId: string | null;
  onToggle: (id: string) => void;
  panelId: string;
};

function AnswerText({ message, openId, onToggle, panelId }: AnswerProps) {
  return (
    <p className="whitespace-pre-wrap text-sm leading-relaxed">
      {message.text.split(TAG).map((part, i) => {
        const id = /^\[rule:([^\]]+)\]$/.exec(part)?.[1];
        const citation = id ? message.citations.find((c) => c.id === id) : undefined;
        return citation ? (
          <CitationChip
            key={i}
            citation={citation}
            open={openId === citation.id}
            onToggle={() => onToggle(citation.id)}
            panelId={panelId}
          />
        ) : (
          <Fragment key={i}>{part}</Fragment>
        );
      })}
    </p>
  );
}

export function ChatMessageView({ message }: { message: ChatMessage }) {
  const [openId, setOpenId] = useState<string | null>(null);
  const panelId = useId();
  if (message.role === "user") {
    return (
      <li className="flex justify-end">
        <div className="max-w-[85%] rounded-lg border border-border bg-surface-3 px-3 py-2 text-sm">
          <span className="sr-only">{t("chat.you")}: </span>
          {message.text}
        </div>
      </li>
    );
  }
  const { done } = message;
  const withheld = done && done.stop_reason !== "answer";
  return (
    <li className="space-y-2">
      <p className="eyebrow">{t("chat.copilot")}</p>
      {message.steps.length > 0 && (
        <div className="space-y-1">
          {message.steps.map((s) => (
            <ToolCallChip key={s.id} step={s} />
          ))}
        </div>
      )}
      {message.status === "streaming" && message.text === "" && (
        <Skeleton className="h-10" label={t("chat.working")} />
      )}
      {message.status === "error" && (
        <div role="alert" className="rounded-md border border-negative p-3 text-sm">
          <b>{t("chat.error")}</b>
          <p className="mt-1 text-muted">{message.error}</p>
        </div>
      )}
      {message.text !== "" && (
        <div className={withheld ? "rounded-md border border-warning/40 bg-warning/10 p-3" : ""}>
          {withheld && (
            <p className="mb-1">
              <Pill tone="warning">
                {done.stop_reason === "abstained" ? t("chat.abstained") : t("chat.iterationCap")}
              </Pill>
            </p>
          )}
          <AnswerText
            message={message}
            openId={openId}
            onToggle={(id) => setOpenId((cur) => (cur === id ? null : id))}
            panelId={panelId}
          />
          {openId && message.citations.find((c) => c.id === openId) && (
            <div className="mt-2">
              <CitationPanel
                citation={message.citations.find((c) => c.id === openId)!}
                id={panelId}
              />
            </div>
          )}
        </div>
      )}
      {done && (
        <p className="num text-[11px] text-muted">
          {t("chat.provider", { provider: done.provider, steps: done.iterations })}
          {done.is_mock && ` · ${t("chat.mockBadge")}`}
        </p>
      )}
    </li>
  );
}
