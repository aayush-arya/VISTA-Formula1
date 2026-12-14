const CIRCUIT =
  "M80 462C32 352 154 221 294 259c102 28 151 17 234-91 71-91 216-78 253 26 31 86 163 63 221 139 72 95-17 229-137 206-114-22-178 62-297 77C364 642 142 605 80 462Z";

/** Decorative backdrop: an abstract circuit (not a real layout) with two slow runner dots. */
export function AmbientBackground() {
  return (
    <div className="race-background" aria-hidden="true">
      <svg className="ambient-circuit" viewBox="0 0 1200 760" preserveAspectRatio="xMidYMid slice">
        <path className="circuit-halo" d={CIRCUIT} />
        <path className="circuit-core" pathLength="100" d={CIRCUIT} />
        <path className="circuit-runner runner-two" pathLength="100" d={CIRCUIT} />
        <path className="circuit-runner" pathLength="100" d={CIRCUIT} />
      </svg>
      <div className="speed-streams">
        <i />
        <i />
        <i />
        <i />
      </div>
    </div>
  );
}
