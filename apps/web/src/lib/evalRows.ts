import type { components } from "../api/schema";

type Row = components["schemas"]["EvalRow"];

/** True for an offline stand-in for a language model. The rule-based policy (E) has no model by
 *  design: it is the baseline being compared, not a stand-in. Older saved runs flag it as one. */
export function isStandIn(row: Row): boolean {
  return Boolean(row.is_mock) && row.provider !== "rule-based-policy";
}
