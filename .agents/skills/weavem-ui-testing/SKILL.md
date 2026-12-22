---
name: weavem-ui-testing
description: Verify Weavem live-editor or Phase 1 gallery behavior. Use for executable interaction regressions, keyboard and pointer assertions, source and run evidence, or reproducible captures.
---

# Weavem UI testing

Read [PRODUCT.md](../../../PRODUCT.md) and [DESIGN.md](../../../DESIGN.md).
Use the [live acceptance criteria](../../../DESIGN.md#live-editor-acceptance)
or the [gallery signoff](../../../DESIGN.md#gallery-token-map-and-signoff)
to choose the smallest check that proves the requested result.

1. Pin the revision and fixture. For the gallery, drive the matching static
   build and synthetic story. For the live editor, use a private fixture
   project and the normal loopback launcher and Python loader. Record the
   source, dependency pins, environment and starting revisions.
2. Use real browser actions to verify keyboard and pointer behavior,
   focus, selection, zoom, overflow and narrow-window recovery. Record the
   state and viewport for each capture. Assert the visible outcome and, where
   relevant, its accessible name, focus return or announcement.
3. For live save and run claims, capture file bytes or hashes, the authoritative
   saved revision, and the executed revision and run ID. Exercise refusal and
   recovery, include shared and handwritten source where in scope, and compare
   headless results from the same saved files and pins. Gallery checks verify
   the synthetic model and rendered behavior.
4. Report commands, assertions, outcomes, evidence location and untested
   cases. Use the agreed private evidence directory and stop any fixture
   bridge or child process started for verification.
