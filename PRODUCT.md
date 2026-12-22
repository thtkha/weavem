# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Developers and data-oriented flow authors. Developers author Python tasks; visual
users compose explicit parameters and connections without implementing UI widgets.

## Product Purpose

A local-first, code-first task and flow framework. The editor is another authoring
surface for ordinary project Python, not a separate execution engine or mandatory
pipeline service. Success is save/run/reopen parity with CLI and Python.

## Positioning

Reusable tasks and flows can integrate with existing software and Prefect rather
than requiring a central workflow platform. Weavem has runtime dependencies; this
is not a claim of zero installed dependencies.

## Operating Context

The unreleased editor is a desktop-browser workbench. A local bridge opens one
trusted project, discovers its bindings and saved flows, and executes through
the normal loader. Static previews show synthetic states. See the [editor
guide](ui/README.md) for the recorded baseline and candidate status.

## Capabilities and Constraints

Task catalog, graph authoring, advisory Python interface hints, explicit argument
and upstream-field mapping, bounded undo/redo, saved flow execution, structured
errors, and bounded result inspection. Unsupported Python remains source-only
rather than being silently rewritten. No new orchestration, accounts, publication,
collaboration, or mobile authoring is introduced by this experiment.

## Brand Commitments

Use **task** and **flow** consistently. Keep the owner’s palette direction and
the compact charcoal and sage workbench developed in Phase 1. [Design](DESIGN.md)

## Evidence on Hand

DESIGN.md, ui/README.md, examples/editor-local, metadata fixtures, and source tests.
Synthetic preview data must be identified as synthetic. No customer claims,
performance benchmarks, or production-readiness claims may be invented.

## Product Principles

- Python remains authoritative and runnable without the editor.
- Unknown interfaces stay unknown; observed examples are not guarantees.
- Preserve drafts and unsupported source; execution is not undoable.
- Show truthful state and provenance, not decorative confidence.

## Accessibility & Inclusion

Keyboard access, visible focus, readable contrast, reduced motion and
forced-color support. Preserve access to draft recovery below the desktop
authoring threshold. The baseline uses 1100 CSS px.

## Confirmation

The October 28–30 owner decisions established the authoring loop and workbench
preferences. The owner approved the live rework on Orchestrator’s item 16
after Phase 1 review.

## Phase 1 design foundation

Phase 1 serves technically capable flow authors who prefer minimal coding,
alongside the developers who provide their tasks. A flow author should be
able to find the intended task and version, supply a value, connect a result
to an argument, and understand what can be recovered, what is saved to the
project, and what actually ran. A task author should be able to trace a result
to the source revision and dependency pin and see which flows a source edit
would affect.

The deliverables are shared design rules in [DESIGN.md](DESIGN.md), a local
interactive component gallery and visual sheets captured from the gallery.
The gallery uses a four-task synthetic sales forecast to demonstrate task
search, configuration, wiring, save conflicts and run inspection. Changing
the online field and running the newly saved revision changes the total
from 21 to 23. The draft, saved revision and run record live in browser memory
and reset on reload. The gallery simulates these interactions without writing
project files or running project code. Phase 1 has its own review and signoff.

## Live editor rework

The owner approved applying the foundation to the real project, task library,
canvas, inspector and run details. Common authoring should require no JSON.
Authors should find a bound task, see its source and version or pin, enter a
value, connect an upstream result to a named argument and choose a field.
Pointer and keyboard actions must produce the same saved Python mapping.
Interface hints name recognized, observed and unknown fields. Exact raw paths
remain available for advanced use.

The October owner decisions establish ordinary Python in the normal flow
directories, equivalent headless execution, interfaces derived from the task,
undo and redo, copy and paste, and concise structured failure inspection.
Tasks remain usable without GUI-specific definitions. A run identifies the
saved revision it executed. Browser recovery, the saved flow and the recorded
run each have their own identity.

For the live candidate, show the proposed change before writing source,
preserve unrelated handwritten content, refuse shared-source or unsafe edits,
and keep the draft on conflict. A layout-only save preserves Python and
metadata bytes. The [live-editor criteria](DESIGN.md#live-editor-acceptance)
define the workflow and evidence required before documenting it as implemented.
