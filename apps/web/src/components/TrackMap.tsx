import type { components } from "../api/schema";
import { t } from "../i18n";
import { driverColor } from "../lib/colors";
import { VIEW_H, VIEW_W, fractionForGap, pathD, pointAt } from "../lib/track";
import { Panel } from "./Panel";

type Driver = components["schemas"]["DriverStateOut"];
const PATH = pathD();

type Props = {
  drivers: Driver[];
  focus: string | undefined;
  onFocusChange: (driver: string) => void;
};

/** Abstract circuit with one dot per car, placed by gap behind the leader (not by GPS). */
export function TrackMap({ drivers, focus, onFocusChange }: Props) {
  const lapTime = drivers[0]?.last_lap_s ?? 90;
  const order = drivers.map((d) => d.driver).join(", ");
  const [sx, sy] = pointAt(0);
  return (
    <Panel
      title={t("map.title")}
      right={
        <label className="flex items-center gap-2 text-xs text-muted">
          {t("map.focus")}
          <select
            value={focus ?? ""}
            onChange={(e) => onFocusChange(e.target.value)}
            className="rounded-md border border-border bg-surface-2 px-2 py-1 text-xs text-text"
          >
            {drivers.map((d) => (
              <option key={d.driver} value={d.driver}>
                {d.driver}
              </option>
            ))}
          </select>
        </label>
      }
    >
      <div className="p-3">
        <svg
          viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
          role="img"
          aria-label={t("map.label", { order })}
          className="h-[235px] w-full"
        >
          <path
            d={PATH}
            fill="none"
            stroke="var(--color-surface-3)"
            strokeWidth="18"
            strokeLinejoin="round"
          />
          <path d={PATH} fill="none" stroke="#66717d" strokeWidth="2" strokeDasharray="2 5" />
          <line
            x1={sx - 8}
            y1={sy}
            x2={sx + 8}
            y2={sy}
            stroke="var(--color-text)"
            strokeWidth="2"
          />
          {[...drivers].reverse().map((d) => {
            const [x, y] = pointAt(fractionForGap(d.gap_to_leader_s, lapTime));
            const isFocus = d.driver === focus;
            return (
              <g key={d.driver}>
                <circle
                  cx={x}
                  cy={y}
                  r={isFocus ? 7 : 5}
                  fill={driverColor(d.driver)}
                  stroke={isFocus ? "var(--color-text)" : "var(--color-surface)"}
                  strokeWidth={isFocus ? 2 : 3}
                />
                {isFocus && (
                  <text
                    x={x}
                    y={y - 12}
                    textAnchor="middle"
                    fill="var(--color-text)"
                    fontSize="11"
                    fontWeight="700"
                    fontFamily="var(--font-mono)"
                  >
                    {d.driver}
                  </text>
                )}
              </g>
            );
          })}
        </svg>
        <p className="mt-1 text-center text-[11px] text-muted">{t("map.note")}</p>
      </div>
    </Panel>
  );
}
