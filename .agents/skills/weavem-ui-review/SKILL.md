---
name: weavem-ui-review
description: Critique or audit an existing Weavem Phase 1 design, gallery surface, or visual sheet and return prioritized findings. Use when the deliverable is an assessment grounded in an existing artifact. Use weavem-ui-testing when executable checks or reproduction evidence are the deliverable.
---

# Weavem UI review

Read the repository-root [PRODUCT.md](../../../PRODUCT.md) and
[DESIGN.md](../../../DESIGN.md) first. They own product and design decisions.
If either is missing or describes an earlier phase, identify the gap and
refer unresolved decisions to the Writer. Review against confirmed rules and
mark any verdict that depends on the missing revision.

- For a critique, walk through the example in the order the user would use
  it. Check whether hierarchy, density, labels and cues make task identity,
  the current state and the next action easy to scan. Compare the sheet with
  the equivalent gallery state when both are available.
- For an audit, inspect the implementation and the rendered states when
  available. Check names and roles, visible focus, keyboard paths and focus
  return, contrast, status announcements, overflow and motion preferences
  as relevant. Check the actual theme roles used for focus, selection and
  semantic status, including neighboring states.
- Report each material finding with priority, location or state, evidence,
  user impact and a bounded correction. Label judgment, observed failures
  and checks needing a live browser. Limit any conformance claim to the
  criteria and states actually checked. A review returns findings and any
  suggested fixes for the responsible owner.

The local critique and audit adapt Impeccable's two review modes and
Vercel's accessibility and interaction checks. They run with the evidence
and tools already available. See [external references](../REFERENCES.md)
only for an explicitly requested deeper comparison.
For an explicitly requested detector run on approved gallery inputs, see the
[pinned Impeccable audit procedure](references/impeccable-audit.md).
