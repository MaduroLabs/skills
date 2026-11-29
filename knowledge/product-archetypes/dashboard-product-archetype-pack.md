# Dashboard Product Archetype Pack

Resource ID: `PA-DASH-01`
Version: `0.1.0`
Maturity: `K1` — documented; no usability or runtime validation in this prototype.

## Intent

Support recurring monitoring, comparison, decision, and action work across a workspace with multiple data states and user roles.

## Working principles

- Establish the user’s current status, next decision, and highest-value action early.
- Separate overview from drill-down; do not expose every control at the first level.
- Make loading, empty, stale, error, and recovery states explicit.
- Preserve scanability across dense tables, charts, filters, and navigation.
- Keep destructive or high-impact actions distinct from routine status controls.

## Minimal example

A dashboard home can present a compact status summary, one prioritized alert, a filterable work list, and a clear path to detail. The layout should keep the active filter, data freshness, and recovery affordance visible when they affect decisions.

## Counterexamples

- A wall of equal cards with no priority or next action.
- Hiding data freshness and errors behind decorative status colors.
- Treating a dashboard as a marketing landing page when users need repeated operational work.
