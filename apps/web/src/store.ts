import { create } from "zustand";

export type Theme = "dark" | "light";

type UiState = {
  theme: Theme;
  toggleTheme: () => void;
};

function initialTheme(): Theme {
  try {
    return localStorage.getItem("vista-theme") === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

function apply(theme: Theme) {
  document.documentElement.dataset.theme = theme;
  try {
    localStorage.setItem("vista-theme", theme);
  } catch {
    /* storage may be unavailable; the theme still applies for this session */
  }
}

export const useUi = create<UiState>((set, get) => {
  const theme = initialTheme();
  if (typeof document !== "undefined") apply(theme);
  return {
    theme,
    toggleTheme: () => {
      const next: Theme = get().theme === "dark" ? "light" : "dark";
      apply(next);
      set({ theme: next });
    },
  };
});
