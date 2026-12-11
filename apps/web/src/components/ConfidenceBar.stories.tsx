import type { Meta, StoryObj } from "@storybook/react-vite";
import { ConfidenceBar } from "./ConfidenceBar";

const meta: Meta<typeof ConfidenceBar> = {
  title: "Metrics/ConfidenceBar",
  component: ConfidenceBar,
};
export default meta;
export const Medium: StoryObj<typeof ConfidenceBar> = {
  args: { value: 0.72, label: "Placeholder confidence" },
};
