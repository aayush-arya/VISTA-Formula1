import { describe, expect, it } from "vitest";
import { isStandIn } from "./evalRows";

const row = (provider: string, is_mock: boolean) =>
  ({ provider, is_mock }) as Parameters<typeof isStandIn>[0];

describe("isStandIn", () => {
  it("flags offline stand-ins for a model and nothing else", () => {
    expect(isStandIn(row("mock-rule-based", true))).toBe(true);
    expect(isStandIn(row("gemini:gemini-3.5-flash-lite", false))).toBe(false);
  });

  it("does not call the rule-based baseline a stand-in, even in runs saved as one", () => {
    expect(isStandIn(row("rule-based-policy", true))).toBe(false);
  });
});
