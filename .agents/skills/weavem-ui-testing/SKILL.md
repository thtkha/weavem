---
name: weavem-ui-testing
description: Plan, write, or run focused Weavem Phase 1 gallery verification. Use for executable interaction regressions, keyboard and pointer assertions, state matrices, screenshot capture, or verifying that sheets come from reproducible gallery states.
---

# Weavem UI testing

Read the repository-root [PRODUCT.md](../../../PRODUCT.md) and
[DESIGN.md](../../../DESIGN.md) first. They own product and design decisions.
If either is missing or describes an earlier phase, identify the gap and
refer unresolved expectations to the Writer. Run independent checks against
confirmed requirements and flag the remaining coverage.

1. Confirm the gallery entry point, fixture and expected state. Use existing
   local tooling and deterministic synthetic data. Gallery and sheet checks
   require no editor bridge, execution of project tasks, or user data.
2. Run the smallest check that proves the requested behavior. Use the
   browser for real focus, keyboard and pointer input, scrolling and
   overflow. Assert the visible outcome and, where relevant, accessible
   name, focus return or announcement. Use a static check for token and
   fixture wiring and record that evidence separately.
3. Capture sheets from the interactive gallery using the same fixture
   states and components. Record revision, scene, state, viewport and
   browser with each capture so it can be reproduced. A screenshot records
   appearance at capture time. Verify interaction through browser actions.
4. Report commands or manual steps, assertions, pass/fail, evidence location
   and gaps. If a browser or dependency is unavailable, record the skipped
   expectation and the static evidence available. Use installed tools for
   this workflow and keep artifacts in the agreed location.

Phase 1 verification covers the gallery, its interaction contracts and its
derived sheets. Editor or headless integration claims require separate
evidence from their owning lanes.
