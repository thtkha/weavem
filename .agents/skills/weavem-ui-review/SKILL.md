---
name: weavem-ui-review
description: Critique or audit an existing Weavem live editor, gallery state or visual sheet. Use to return prioritized findings grounded in implementation and rendered evidence.
---

# Weavem UI review

Read [PRODUCT.md](../../../PRODUCT.md) and [DESIGN.md](../../../DESIGN.md).
Identify the exact revision and surface under review. Apply the corresponding
acceptance criteria.

- Walk through the user journey. For the live editor, follow project discovery,
  task selection, wiring and mapping, source review, save, reopen, run and
  inspection. Compare visible project, draft, saved and executed identity.
  Check how stale or shared source and unsupported edits affect the draft and
  the next available action. For gallery sheets, compare the captured state
  with the matching synthetic story.
- Check keyboard/pointer equivalence, accessible names, persistent selection,
  focus return, contrast and status announcements. Include dense values,
  forced colors and narrow-window recovery where relevant. Check the theme
  roles against the design contract.
- Report material findings with priority, location, evidence, impact and a
  bounded correction. Distinguish observed failures from design judgment and
  claims that need further verification.

Use UI testing when executable checks or new reproduction evidence are the
deliverable. Use the [pinned Impeccable procedure](references/impeccable-audit.md)
for an explicitly requested detector run on approved inputs. See
[external references](../REFERENCES.md) for a deeper comparison.
