import type { Meta, StoryObj } from "@storybook/react-vite";
import { GapBadge } from "./GapBadge";

const meta: Meta<typeof GapBadge> = { title: "Timing/GapBadge", component: GapBadge };
export default meta;
export const Ahead: StoryObj<typeof GapBadge> = { args: { seconds: -0.5 } };
export const Behind: StoryObj<typeof GapBadge> = { args: { seconds: 1.234 } };
