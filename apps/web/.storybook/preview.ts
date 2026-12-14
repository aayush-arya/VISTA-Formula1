import type { Preview } from "@storybook/react-vite";
import "../src/index.css";

// One dark theme: tokens apply to :root, so no theme switcher is needed.
const preview: Preview = {
  parameters: { backgrounds: { disable: true } },
};
export default preview;
