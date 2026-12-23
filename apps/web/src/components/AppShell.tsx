import { NavLink, Outlet, useLocation } from "react-router";
import { t } from "../i18n";
import type { StringKey } from "../i18n/en";
import { useHealth } from "../api/hooks";
import { AmbientBackground } from "./AmbientBackground";
import { Icon, type IconName } from "./Icon";
import { TopBar } from "./TopBar";
import { VistaLogo } from "./VistaLogo";

type NavItem = { to: string; label: StringKey; icon: IconName };

const GROUPS: { id: string; label: StringKey; items: NavItem[] }[] = [
  {
    id: "nav-race",
    label: "nav.group.race",
    items: [
      { to: "/", label: "nav.home", icon: "home" },
      { to: "/replay", label: "nav.replay", icon: "replay" },
      { to: "/library", label: "nav.library", icon: "library" },
    ],
  },
  {
    id: "nav-analysis",
    label: "nav.group.analysis",
    items: [
      { to: "/evaluation", label: "nav.evaluation", icon: "evaluation" },
      { to: "/models", label: "nav.models", icon: "models" },
      { to: "/data", label: "nav.data", icon: "data" },
    ],
  },
];
const NAV = GROUPS.flatMap((g) => g.items);

function useIsActive() {
  const { pathname } = useLocation();
  return (to: string) =>
    to === "/"
      ? pathname === "/"
      : pathname.startsWith(to) || (to === "/replay" && pathname.startsWith("/races/"));
}

export function AppShell() {
  const isActive = useIsActive();
  const health = useHealth();
  const current = NAV.find((n) => isActive(n.to) && n.to !== "/") ?? NAV[0]!;

  return (
    <div className="min-h-screen md:grid md:grid-cols-[68px_minmax(0,1fr)] lg:grid-cols-[240px_minmax(0,1fr)]">
      <AmbientBackground />
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-2"
      >
        {t("app.skipToContent")}
      </a>
      <aside className="side-rail">
        <div className="side-rail-inner">
          <div className="side-brand">
            <span className="max-lg:hidden">
              <VistaLogo />
            </span>
            <span className="lg:hidden">
              <VistaLogo compact />
            </span>
            <p className="side-tagline max-lg:hidden">{t("app.short")}</p>
            <div className="side-lapline max-lg:hidden" aria-hidden="true">
              <i />
            </div>
            {/* Keyed by screen, so the sweep replays on every change of screen. */}
            <span key={current.to} className="side-flash" aria-hidden="true" />
          </div>
          <nav aria-label={t("nav.primary")} className="side-nav">
            {GROUPS.map((group) => (
              <div key={group.id} className="side-group">
                <p id={group.id} className="side-group-label">
                  {t(group.label)}
                </p>
                <ul aria-labelledby={group.id}>
                  {group.items.map((item) => {
                    const active = isActive(item.to);
                    return (
                      <li key={item.to}>
                        <NavLink
                          to={item.to}
                          aria-current={active ? "page" : undefined}
                          className={`side-link ${active ? "is-active" : ""}`}
                        >
                          <span className="side-tile">
                            <Icon name={item.icon} />
                          </span>
                          <span className="side-text">{t(item.label)}</span>
                          <span className="side-chevron" aria-hidden="true">
                            <Icon name="chevron" size={14} />
                          </span>
                        </NavLink>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </nav>
          <div className={`side-status ${health.data ? "is-up" : "is-down"}`}>
            <span aria-hidden="true" className="side-pulse" />
            <span className="min-w-0 flex-1">
              <b>{health.data ? t("status.api") : t("state.error")}</b>
              {health.data && (
                <small>
                  {health.data.is_demo ? t("status.mode.demo") : t("status.mode.local")}
                </small>
              )}
            </span>
            {health.data && <span className="side-version num">v{health.data.version}</span>}
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-col">
        <TopBar
          screen={current.to}
          title={current.label}
          group={(GROUPS.find((g) => g.items.includes(current)) ?? GROUPS[0]!).label}
          icon={current.icon}
        />
        <main id="main" className="min-w-0 flex-1 p-4 pb-24 md:p-6 md:pb-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
