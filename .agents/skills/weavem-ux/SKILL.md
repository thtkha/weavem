---
name: weavem-ux
description: Specify Weavem gallery or live-editor interactions, keyboard and pointer affordances, state transitions, feedback and recovery.
---

# Weavem UX

Read [PRODUCT.md](../../../PRODUCT.md) and [DESIGN.md](../../../DESIGN.md).
Use the live acceptance criteria for real project actions and the gallery
examples for synthetic interactions.

1. Start with the project's state and the user's next task. Specify the
   action, feedback, focus destination and recovery or exit. Include empty,
   pending, invalid, disabled and error states that change the workflow.
2. Specify equivalent pointer and keyboard routes for adding, connecting,
   reconnecting and removing. Name the target argument and mapped field.
   Prefer typed controls and visual field choices. Keep recognized,
   observed and unknown hints identifiable, and leave the raw path optional
   for common authoring.
3. For live saves and runs, spell out which draft is recoverable, which
   revision is saved and which revision the run executed. Specify what a
   refusal, reopen, cancel or narrow-window recovery preserves. Use
   [the live criteria](../../../DESIGN.md#live-editor-acceptance) for source
   review and shared-source refusal. Label gallery data and state as simulated.
4. Hand off a short interaction spec with observable outcomes. Route product
   decisions to Writer and implementation gaps to the assigned owner.

Use UI design for styling, review for verdicts, and testing for execution.
For secondary lookups see [external references](../REFERENCES.md).
