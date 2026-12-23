import type { CSSProperties } from "react";
import { t } from "../i18n";

/** Original VISTA mark: a one-off "car resolves into the logo" animation, then a wordmark whose
 *  letters drive in, with speed streaks and a passing light (see styles/brand.css). */
export function VistaLogo({ compact = false }: { compact?: boolean }) {
  const name = t("app.name");
  return (
    <div className={`vista-logo ${compact ? "compact" : ""}`}>
      <svg className="vista-symbol" viewBox="0 0 42 30" aria-hidden="true">
        <g className="symbol-car">
          <path className="car-trail" d="M-24 18H5" />
          <path d="M5 18h8l4-4 2-4h7l3 5 9 3v3H5v-3Z" />
          <path d="M5 14v8M7 14h7M34 16h6M38 15v7M16 17l17 1" />
          <path d="M21 14v-2c0-2 4-2 4 0v3M20 12h6" />
          <circle className="car-wheel" cx="11" cy="22" r="3" />
          <circle className="car-wheel" cx="33" cy="22" r="2.6" />
        </g>
        <path className="symbol-rail" d="M2 5h35L24 17H13Z" />
        <path className="symbol-rail rail-two" d="M8 20h14l-5 5H3Z" />
        <path className="symbol-apex" d="M30 19h10l-6 6H24Z" />
      </svg>
      <span className="vista-word" role="img" aria-label={name}>
        <span className="vista-streaks" aria-hidden="true">
          <i />
          <i />
          <i />
        </span>
        <span className="vista-letters" aria-hidden="true">
          {Array.from(name).map((letter, i) => (
            <b key={i} data-letter={letter} style={{ "--i": i } as CSSProperties}>
              {letter}
            </b>
          ))}
        </span>
      </span>
    </div>
  );
}
