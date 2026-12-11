import { ConfidenceBar } from "./components/ConfidenceBar";
import { GapBadge } from "./components/GapBadge";
import { MetricCard } from "./components/MetricCard";
import { TyreChip } from "./components/TyreChip";

export function App() {
  return (
    <main className="p-6">
      <h1 className="text-2xl font-semibold">VISTA</h1>
      <p className="text-[var(--color-text-muted)]">
        Component preview. All values below are placeholders, not race data.
      </p>
      <div className="mt-6 flex flex-wrap items-center gap-4">
        <TyreChip compound="SOFT" age={12} />
        <GapBadge seconds={1.234} />
        <MetricCard label="Placeholder pace" value="1:23.456" hint="demo value" />
        <ConfidenceBar value={0.72} label="Placeholder confidence" />
      </div>
    </main>
  );
}
