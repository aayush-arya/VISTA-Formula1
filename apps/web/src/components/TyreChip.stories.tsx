import type { Meta, StoryObj } from "@storybook/react-vite";
import { TyreChip } from "./TyreChip";

const meta: Meta<typeof TyreChip> = { title: "Timing/TyreChip", component: TyreChip };
export default meta;
export const Soft: StoryObj<typeof TyreChip> = { args: { compound: "SOFT", age: 12 } };
export const Hard: StoryObj<typeof TyreChip> = { args: { compound: "HARD" } };
