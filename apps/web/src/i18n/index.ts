import { en, type StringKey } from "./en";

/** Look up a UI string. Placeholders like {name} are replaced from `vars`. */
export function t(key: StringKey, vars?: Record<string, string | number>): string {
  let text: string = en[key];
  if (vars) {
    for (const [k, v] of Object.entries(vars)) text = text.replaceAll(`{${k}}`, String(v));
  }
  return text;
}
