import { render, screen } from "@testing-library/react";
import { ConfidenceBar } from "./ConfidenceBar";
import { GapBadge } from "./GapBadge";
import { TyreChip } from "./TyreChip";

test("GapBadge formats sign and precision", () => {
  render(<GapBadge seconds={-0.5} />);
  expect(screen.getByText("-0.500s")).toBeInTheDocument();
});

test("TyreChip shows compound and age", () => {
  render(<TyreChip compound="HARD" age={7} />);
  expect(screen.getByText("HARD")).toBeInTheDocument();
  expect(screen.getByText("7 laps")).toBeInTheDocument();
});

test("ConfidenceBar clamps to 0-100", () => {
  render(<ConfidenceBar value={1.7} label="c" />);
  expect(screen.getByRole("meter")).toHaveAttribute("aria-valuenow", "100");
});
