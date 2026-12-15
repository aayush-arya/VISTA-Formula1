import type { Meta, StoryObj } from "@storybook/react-vite";
import { newAssistant, type AssistantMessage, type ToolStep } from "../lib/chat";
import { ChatMessageView } from "./ChatMessageView";
import { CitationChip, CitationPanel } from "./CitationChip";
import { ToolCallChip } from "./ToolCallChip";

// Every value here is FICTIONAL demo data. The rule text is a synthetic example, not an FIA rule.
const STATE_STEP: ToolStep = {
  id: "1",
  name: "get_race_state",
  arguments: { race_id: "2099_Demo_Grand_Prix", lap: 10, driver: "BRV" },
  result: {
    type: "tool_result",
    id: "1",
    name: "get_race_state",
    ok: true,
    data: { lap: 10, flag: "GREEN" },
    error: null,
    latency_s: 0.012,
  },
};
const FAILED_STEP: ToolStep = {
  id: "2",
  name: "get_race_state",
  arguments: { race_id: "missing", lap: 10 },
  result: {
    type: "tool_result",
    id: "2",
    name: "get_race_state",
    ok: false,
    data: {},
    error: "unknown race 'missing'",
    latency_s: 0.002,
  },
};
const CITATION = {
  type: "citation" as const,
  id: "2099:D5.2",
  article: "D5",
  title: "Safety vehicle (synthetic example)",
  text: "SYNTHETIC EXAMPLE: While the safety vehicle is on track, cars may not overtake.",
  synthetic: true,
};
const DONE = {
  type: "done" as const,
  answer: "",
  stop_reason: "answer" as const,
  violations: [],
  iterations: 2,
  provider: "mock-rule-based",
  is_mock: true,
};

const answered: AssistantMessage = {
  ...newAssistant("a1"),
  status: "done",
  steps: [STATE_STEP],
  citations: [CITATION],
  text: "Overtaking is not allowed [rule:2099:D5.2].",
  done: { ...DONE, answer: "Overtaking is not allowed [rule:2099:D5.2]." },
};

const meta: Meta = {
  title: "Copilot/Chat",
  decorators: [
    (Story) => (
      <div className="max-w-md p-4">
        <ol>
          <Story />
        </ol>
      </div>
    ),
  ],
};
export default meta;
type Story = StoryObj;

export const ToolCallSucceeded: Story = { render: () => <ToolCallChip step={STATE_STEP} /> };
export const ToolCallFailed: Story = { render: () => <ToolCallChip step={FAILED_STEP} /> };
export const ToolCallRunning: Story = {
  render: () => <ToolCallChip step={{ ...STATE_STEP, result: undefined }} />,
};
export const CitationClosed: Story = {
  render: () => (
    <CitationChip citation={CITATION} open={false} onToggle={() => undefined} panelId="p1" />
  ),
};
export const CitationOpen: Story = {
  render: () => (
    <div className="space-y-2">
      <CitationChip citation={CITATION} open onToggle={() => undefined} panelId="p2" />
      <CitationPanel citation={CITATION} id="p2" />
    </div>
  ),
};
export const UserMessage: Story = {
  render: () => (
    <ChatMessageView message={{ id: "u1", role: "user", text: "Can cars overtake?" }} />
  ),
};
export const AssistantAnswer: Story = { render: () => <ChatMessageView message={answered} /> };
export const AssistantStreaming: Story = {
  render: () => (
    <ChatMessageView
      message={{ ...newAssistant("a2"), steps: [{ ...STATE_STEP, result: undefined }] }}
    />
  ),
};
export const AssistantAbstained: Story = {
  render: () => (
    <ChatMessageView
      message={{
        ...newAssistant("a3"),
        status: "done",
        steps: [FAILED_STEP],
        text: "I can't give a supported answer to that. No data or rules were retrieved to support an answer.",
        done: {
          ...DONE,
          stop_reason: "abstained",
          answer: "I can't give a supported answer to that.",
        },
      }}
    />
  ),
};
export const AssistantError: Story = {
  render: () => (
    <ChatMessageView
      message={{ ...newAssistant("a4"), status: "error", error: "Request failed (HTTP 500)" }}
    />
  ),
};
