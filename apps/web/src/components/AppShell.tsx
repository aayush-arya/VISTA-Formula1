import { NavLink, Outlet } from "react-router";
import { t } from "../i18n";
import { useUi } from "../store";
import { DemoTag } from "./DemoTag";

const NAV = [
  { to: "/", label: "nav.library" },
  { to: "/evaluation", label: "nav.evaluation" },
  { to: "/models", label: "nav.models" },
  { to: "/data", label: "nav.data" },
] as const;

export function AppShell() {
  const { theme, toggleTheme } = useUi();
  return (
    <div className="flex min-h-screen">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:z-10 focus:bg-[var(--color-surface)] focus:p-2"
      >
        {t("app.skipToContent")}
      </a>
      <nav
        aria-label={t("nav.primary")}
        className="w-52 shrink-0 border-r border-[var(--color-border)] bg-[var(--color-surface)] p-4"
      >
        <p className="text-lg font-semibold tracking-wide">{t("app.name")}</p>
        <ul className="mt-6 space-y-1">
          {NAV.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `block rounded-md px-3 py-2 text-sm focus-visible:outline-2 focus-visible:outline-[var(--color-accent)] ${
                    isActive
                      ? "bg-[var(--color-surface-2)] font-medium"
                      : "text-[var(--color-text-muted)] hover:bg-[var(--color-surface-2)]"
                  }`
                }
              >
                {t(item.label)}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-[var(--color-border)] px-6 py-3">
          <p className="text-sm text-[var(--color-text-muted)]">{t("app.tagline")}</p>
          <div className="flex items-center gap-3">
            <DemoTag />
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={t("theme.toggle")}
              className="rounded-md border border-[var(--color-border)] px-3 py-1 text-sm"
            >
              {theme === "dark" ? t("theme.light") : t("theme.dark")}
            </button>
          </div>
        </header>
        <main id="main" className="min-w-0 flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
