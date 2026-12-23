import { useEffect, useState } from "react";
import { t } from "../i18n";
import type { StringKey } from "../i18n/en";
import { DemoTag } from "./DemoTag";
import { Icon, type IconName } from "./Icon";
import { VistaLogo } from "./VistaLogo";

/** Wall-clock time of the viewer's own machine. */
function Clock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return (
    <div className="top-clock">
      <span>{t("top.localTime")}</span>
      <time className="num" dateTime={now.toISOString()}>
        {now.toLocaleTimeString("en-GB", { hour12: false })}
      </time>
    </div>
  );
}

/** Screen header. The title and the start lights replay whenever the screen changes. */
export function TopBar({
  screen,
  title,
  group,
  icon,
}: {
  screen: string;
  title: StringKey;
  group: StringKey;
  icon: IconName;
}) {
  return (
    <header className="top-bar">
      <div className="md:hidden">
        <VistaLogo compact />
      </div>
      <div key={screen} className="top-title">
        <span className="top-icon">
          <Icon name={icon} size={22} />
        </span>
        <div>
          <p className="top-crumb">
            {t("app.workspace")}
            <Icon name="chevron" size={11} />
            <span>{t(group)}</span>
          </p>
          <p className="top-name">{t(title)}</p>
        </div>
      </div>
      <div className="flex items-center gap-3">
        {/* Five start lights that come on in turn, then go out: the race-start sequence. */}
        <div key={screen} className="start-lights" aria-hidden="true">
          {[0, 1, 2, 3, 4].map((i) => (
            <i key={i} style={{ animationDelay: `${0.18 * i}s` }} />
          ))}
        </div>
        <Clock />
        <DemoTag />
      </div>
      <span className="top-line" aria-hidden="true" />
    </header>
  );
}
