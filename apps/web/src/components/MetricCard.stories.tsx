import type { Meta, StoryObj } from "@storybook/react-vite";
import { MetricCard } from "./MetricCard";

const meta: Meta<typeof MetricCard> = { title: "Metrics/MetricCard", component: MetricCard };
export default meta;
export const Placeholder: StoryObj<typeof MetricCard> = {
  args: { label: "Placeholder pace", value: "1:23.456", hint: "demo value, not race data" },
};
