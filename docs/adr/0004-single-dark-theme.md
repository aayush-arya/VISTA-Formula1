# ADR 0004: One dark theme

Status: accepted

## Context
The first plan called for a dark theme by default plus a light theme. The approved visual design is
dark only, and the project owner decided that the product ships that single theme.

## Decision
- Ship one dark theme. `design/tokens.json` holds one colour set and `scripts/build-tokens.mjs`
  writes it to `:root` with `color-scheme: dark`.
- No theme toggle, no theme store and no light-theme tests or Storybook switcher.
- Accessibility (WCAG AA contrast) is still checked with axe on every route in CI.

## Consequences
- Less code and one set of contrast checks to maintain.
- Printing and bright-environment readability are not addressed. Revisit only if a reviewer asks.
