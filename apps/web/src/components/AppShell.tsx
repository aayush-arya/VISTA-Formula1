import { NavLink, Outlet, useLocation } from "react-router";
import { t } from "../i18n";
import type { StringKey } from "../i18n/en";
import { useHealth } from "../api/hooks";
import { useUi } from "../store";
import { DemoTag } from "./DemoTag";
import { Icon, type IconName } from "./Icon";
import { VistaLogo } from "./VistaLogo";

const NAV: { to: string; label: StringKey; icon: IconName }[] = [
  { to: "/", label: "nav.home", icon: "home" },
  { to: "/replay", label: "nav.replay", icon: "replay" },
  { to: "/library", label: "nav.library", icon: "library" },
  { to: "/evaluation", label: "nav.evaluation", icon: "evaluation" },
  { to: "/models", label: "nav.models", icon: "models" },
  { to: "/data", label: "nav.data", icon: "data" },
];

function useIsActive() {
  const { pathname } = useLocation();
  return (to: string) =>
    to === "/"
      ? pathname === "/"
      : pathname.startsWith(to) || (to === "/replay" && pathname.startsWith("/races/"));
}

export function AppShell() {
  const { theme, toggleTheme } = useUi();
  const isActive = useIsActive();
  const health = useHealth();
  const current = NAV.find((n) => isActive(n.to) && n.to !== "/") ?? NAV[0]!;

  return (
    <div className="min-h-screen md:grid md:grid-cols-[68px_minmax(0,1fr)] lg:grid-cols-[220px_minmax(0,1fr)]">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-2"
      >
        {t("app.skipToContent")}
      </a>
      <aside className="z-30 border-border bg-surface max-md:fixed max-md:inset-x-0 max-md:bottom-0 max-md:h-16 max-md:border-t md:sticky md:top-0 md:h-screen md:border-r">
        <div className="flex h-full flex-col px-2 py-2 md:py-5 lg:px-3">
          <div className="hidden px-2 pb-7 md:block">
            <span className="max-lg:hidden">
              <VistaLogo />
            </span>
            <span className="lg:hidden">
              <VistaLogo compact />
            </span>
          </div>
          <nav aria-label={t("nav.primary")}>
            <ul className="flex gap-1 max-md:justify-around md:flex-col">
              {NAV.map((item) => {
                const active = isActive(item.to);
                return (
                  <li key={item.to} className="max-md:flex-1">
                    <NavLink
                      to={item.to}
                      aria-current={active ? "page" : undefined}
                      className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors max-md:flex-col max-md:gap-1 max-md:px-1 max-md:text-[11px] md:max-lg:justify-center ${
                        active
                          ? "bg-surface-2 font-medium text-text shadow-[inset_2px_0_var(--color-accent)]"
                          : "text-muted hover:bg-surface-2 hover:text-text"
                      }`}
                    >
                      <span className={active ? "text-accent-warm" : undefined}>
                        <Icon name={item.icon} />
                      </span>
                      <span className="md:max-lg:sr-only">{t(item.label)}</span>
                    </NavLink>
                  </li>
                );
              })}
            </ul>
          </nav>
          <div className="mt-auto hidden items-start gap-2 border-t border-border px-2 pt-4 text-xs lg:flex">
            <span
              aria-hidden="true"
              className={`mt-1 h-2 w-2 rounded-full ${health.data ? "bg-positive" : "bg-negative"}`}
            />
            <span>
              <b className="block font-semibold">
                {health.data ? t("status.api") : t("state.error")}
              </b>
              {health.data && (
                <small className="text-muted">
                  {health.data.is_demo ? t("status.mode.demo") : t("status.mode.local")}
                </small>
              )}
            </span>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-border bg-bg/90 px-4 backdrop-blur md:h-[68px] md:px-6">
          <div className="md:hidden">
            <VistaLogo compact />
          </div>
          <div className="hidden md:block">
            <p className="eyebrow">{t("app.workspace")}</p>
            <p className="font-display text-lg font-semibold">{t(current.label)}</p>
          </div>
          <div className="flex items-center gap-3">
            <DemoTag />
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={t("theme.toggle")}
              className="rounded-md border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
            >
              {theme === "dark" ? t("theme.light") : t("theme.dark")}
            </button>
          </div>
        </header>
        <main id="main" className="min-w-0 flex-1 p-4 pb-24 md:p-6 md:pb-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
