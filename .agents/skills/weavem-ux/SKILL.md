---
name: weavem-ux
description: Specify Weavem user tasks and interaction behavior for Phase 1 gallery examples. Use for action sequence, keyboard and pointer affordances, state transitions, feedback, and recovery. Use the other Weavem skills for styling, verdicts on existing work, or running tests.
---

# Weavem UX

Read the repository-root [PRODUCT.md](../../../PRODUCT.md) and
[DESIGN.md](../../../DESIGN.md) first. They own product and design decisions.
If either is missing or describes an earlier phase, identify the gap and
refer unresolved decisions to the Writer. Use confirmed rules for any
independent work.

1. Start with the user's job, the relevant starting state and the next
   action. For each meaningful transition, record the action, visible
   feedback, focus destination and recovery or exit. Include empty, pending,
   invalid, disabled or error states when they affect that path.
2. Prefer direct manipulation and labelled controls that minimize typing.
   Keep the target and consequence legible. Where the example has drag
   interactions, specify the equivalent keyboard path. State what a cancel,
   retry or dismiss action preserves and where focus returns.
3. Use Weavem task and flow vocabulary. Describe discovery as reading the
   project's task catalog. Keep ordinary Python as the executable source,
   layout as presentation, and editor and headless behavior aligned. Label
   gallery data and run feedback as simulated. Distinguish declared
   interfaces, observed data, and unknowns where the example uses them.
4. Hand off a short interaction spec with the relevant gallery fixture
   states and observable success conditions. Flag product decisions for the
   Writer and implementation gaps for the assigned owner.

Phase 1 specifications apply to gallery examples and their visual sheets.
The local workflow needs no external tools. For a requested secondary lookup,
see [external references](../REFERENCES.md).
