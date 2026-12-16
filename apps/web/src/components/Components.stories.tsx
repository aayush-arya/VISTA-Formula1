import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";
import { MemoryRouter } from "react-router";
import { ClipList } from "./ClipList";
import { EvaluationTable } from "./EvaluationTable";
import { KindTable } from "./KindTable";
import { FlagPill } from "./FlagPill";
import { IntervalBar } from "./IntervalBar";
import { LapScrubber } from "./LapScrubber";
import { Pill } from "./Pill";
import { RaceCard } from "./RaceCard";
import { TimingTower } from "./TimingTower";
import { TrackMap } from "./TrackMap";
import { DEMO_EVAL_ROWS, DEMO_KIND_ROWS, DEMO_RACE, DEMO_ROWS } from "./fixtures";

// Every value here is FICTIONAL demo data (see fixtures.ts).
const meta: Meta = {
  title: "Components/Replay and library",
  decorators: [
    (Story) => (
      <MemoryRouter>
        <div className="max-w-3xl p-4">
          <Story />
        </div>
      </MemoryRouter>
    ),
  ],
};
export default meta;
type Story = StoryObj;

export const LapSlider: Story = {
  render: function Render() {
    const [lap, setLap] = useState(10);
    return <LapScrubber lap={lap} max={30} onChange={setLap} />;
  },
};

export const Timing: Story = {
  render: function Render() {
    const [focus, setFocus] = useState("ALP");
    return (
      <TimingTower rows={DEMO_ROWS} lap={10} totalLaps={30} focus={focus} onFocus={setFocus} />
    );
  },
};

export const Track: Story = {
  render: function Render() {
    const [focus, setFocus] = useState("ALP");
    return <TrackMap drivers={DEMO_ROWS} focus={focus} onFocusChange={setFocus} />;
  },
};

export const Pills: Story = {
  render: () => (
    <div className="flex flex-wrap gap-2">
      <Pill>Neutral</Pill>
      <Pill tone="positive">Positive</Pill>
      <Pill tone="warning">Warning</Pill>
      <Pill tone="info">Info</Pill>
      <Pill tone="negative">Negative</Pill>
      <FlagPill flag="GREEN" />
      <FlagPill flag="SC" />
      <FlagPill flag="VSC" />
    </div>
  ),
};

export const RaceCardSelected: Story = {
  render: () => <RaceCard race={DEMO_RACE} index={0} selected onSelect={() => undefined} />,
};

export const Clips: Story = { render: () => <ClipList race={DEMO_RACE} /> };
export const ClipsEmpty: Story = {
  render: () => <ClipList race={{ ...DEMO_RACE, clips: [] }} />,
};

export const Interval: Story = {
  render: () => <IntervalBar value={0.12} low={0.08} high={0.16} max={0.25} />,
};

export const Evaluation: Story = { render: () => <EvaluationTable rows={DEMO_EVAL_ROWS} /> };
export const EvaluationByKind: Story = { render: () => <KindTable rows={DEMO_KIND_ROWS} /> };
