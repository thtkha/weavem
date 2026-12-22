---
name: Weavem Phase 1 workbench
description: Shared rules for the Phase 1 gallery and the unreleased live editor.
colors:
  primary: "#90A96E"
  primary-hover: "#a8c08a"
  on-primary: "#192112"
  canvas: "#151816"
  panel: "#1c201d"
  surface: "#242925"
  control: "#2b312c"
  hover: "#353d36"
  border: "#363d37"
  control-border: "#7f8b80"
  text: "#edf1eb"
  muted: "#aeb9af"
  selected: "#303d2b"
  focus: "#c1e19a"
  success: "#a5c988"
  success-bg: "#263522"
  info: "#a9bced"
  info-bg: "#262e43"
  warning: "#e4c589"
  warning-bg: "#392f20"
  danger: "#f0aaa2"
  danger-bg: "#402925"
  neutral: "#bac2c8"
  neutral-bg: "#2c3336"
typography:
  caption:
    fontFamily: 'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
    fontSize: 11px
    lineHeight: 1.5
  label:
    fontFamily: "{typography.caption.fontFamily}"
    fontSize: 12px
    lineHeight: 1.5
  body:
    fontFamily: "{typography.caption.fontFamily}"
    fontSize: 14px
    lineHeight: 1.5
  component-title:
    fontFamily: "{typography.caption.fontFamily}"
    fontSize: 16px
    lineHeight: 1.15
  section-title:
    fontFamily: "{typography.caption.fontFamily}"
    fontSize: 20px
    lineHeight: 1.15
  page-title:
    fontFamily: "{typography.caption.fontFamily}"
    fontSize: 32px
    lineHeight: 1.15
  code:
    fontFamily: 'ui-monospace, "SFMono-Regular", Consolas, monospace'
    fontSize: "{typography.label.fontSize}"
    lineHeight: "{typography.label.lineHeight}"
rounded:
  control: 6px
  panel: 10px
  pill: 99px
spacing:
  space-1: 4px
  space-2: 8px
  space-3: 12px
  space-4: 16px
  space-5: 20px
  space-6: 24px
  space-8: 32px
  space-10: 40px
  space-12: 48px
  control-height: 34px
motion:
  state-change:
    duration: 140ms
    timingFunction: ease-out
components:
  button-primary:
    backgroundColor: "{colors.primary}"
    textColor: "{colors.on-primary}"
    rounded: "{rounded.control}"
    height: "{spacing.control-height}"
  button-primary-hover:
    backgroundColor: "{colors.primary-hover}"
    textColor: "{colors.on-primary}"
  button-secondary:
    backgroundColor: "{colors.control}"
    textColor: "{colors.text}"
    rounded: "{rounded.control}"
    height: "{spacing.control-height}"
  button-secondary-hover:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.text}"
  canvas:
    backgroundColor: "{colors.canvas}"
    textColor: "{colors.text}"
  panel:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.text}"
    rounded: "{rounded.panel}"
  helper-text:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.muted}"
  selected-row:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.text}"
  task-button-pressed:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.focus}"
  graph-node-pressed:
    backgroundColor: "{colors.selected}"
    textColor: "{colors.focus}"
  status-success:
    backgroundColor: "{colors.success-bg}"
    textColor: "{colors.success}"
  status-info:
    backgroundColor: "{colors.info-bg}"
    textColor: "{colors.info}"
  status-warning:
    backgroundColor: "{colors.warning-bg}"
    textColor: "{colors.warning}"
  status-danger:
    backgroundColor: "{colors.danger-bg}"
    textColor: "{colors.danger}"
  status-neutral:
    backgroundColor: "{colors.neutral-bg}"
    textColor: "{colors.neutral}"
---

# Design

## Overview

### Source of truth

**Active · 2026-12-22 · Phase 1 foundation and live-editor acceptance criteria.**
This is Weavem’s authoritative design document. The structured tokens give the
shared values and the prose gives their usage. The gallery CSS implements
these rules, and the sheets capture the gallery. The historical editor design
appears at the end of this file.

The gallery foundation and live-editor rework start from integration commit
`143334fd6cc92a1f12c6e88d291898e9ae5f628c`. October 28–30 owner decisions
establish ordinary Python and headless parity, matching wire and explicit
connection actions, interface hints and visual field selection, undo and
copy/paste, structured failures, and the workbench layout below.

Item 11 tested the historical editor at
`68179af20c1ac901eea61b13b4f55c8411b58770`. The real four-task walkthrough
returned 23 and rejected a stale overwrite. It used a raw path, left the
conflict visible after reopen, and showed waiting copy after the run completed.
The separate graph-to-source review matched editor and headless results before
and after a reconnect with the same native pin. The changed-graph save
regenerated handwritten Python, stripped a TOML comment, and silently changed
a sibling flow that shared the same source. A no-op graph save preserved source
and metadata bytes. These observations establish regression cases for the
candidate. The Phase 1 gallery remains a synthetic reference.
[Editor theme](ui/src/theme.css) · [Design review](docs/project/impeccable-lab-design-review.md) · [Integrated editor acceptance](docs/project/core-editor-final-acceptance.md)

### Brand

A calm, precise desktop workbench for sustained technical work. Build trust
through legible information, visible provenance, compact rows and predictable
controls. Let task, field and revision data lead. Use neutral charcoal layers,
restrained sage, and simple functional icons.

### Product goals

Help authors find a task, understand its interface, compose mappings, check
what is saved and inspect a run. Phase 1 provides shared rules, synthetic
interactive examples and visual sheets. The live editor applies those rules
to a real project and must prove safe writes and unchanged headless semantics.
[Product context](PRODUCT.md)

### Personas and jobs

- A technically capable flow author who prefers minimal coding can find a
  known task by name or ID, set an argument, connect an upstream result, and
  tell whether the working draft differs from the saved flow or last run.
- A task author or maintainer can inspect task identity, source, version and
  pin, diagnose a failed mapping, and protect handwritten Python and shared
  source when reviewing a change.
- A contributor can locate a reusable component, try its states from the
  keyboard, and match the rendered result to the visual reference.

### Design principles

Use one task and flow vocabulary. Reveal the next decision in context, with
advanced details one step away. Keep authoring state and run evidence
traceable to the file, task version and source revision they describe.
Preserve the user’s work when validation, an external edit or a run fails.

### Visual language

Use alignment and tone to make dense information legible. Reserve stronger
contrast for actions, focus and state transitions where users need to act.

## Colors

Use canvas for the work area, panel for adjacent tools, surface for contained
records, and control for interactive fields. The quiet `border` divides
regions. Use `control-border` where the boundary identifies an interactive
control. Use `primary` for the strongest action in a group and as a selection
indicator. Pair filled primary controls with `on-primary`.

- **Selected table row.** Use `selected` for the row fill and keep
  `colors.text` for its body cells. Interactive controls inside the row
  retain their own button states. In forced colors, mark the selected row
  with a system-colored leading bar. Underline the pressed row toggle and
  active density mode so they remain identifiable after focus moves.
- **Pressed task button or graph node.** The label may use light sage
  `colors.focus` (`--color-focus`) on the `selected` fill. Keep a
  persistent selection cue such as a border or marker, plus the programmatic
  selection state. In forced colors use a visible double border. Underline
  the current sheet link.
- **Keyboard focus.** Draw a separate, unobscured solid ring using
  `colors.focus` or the appropriate system color. Keep the ring visible on
  both selected and unselected controls, with a gap between the ring and
  the control’s boundary. Selection remains visible after focus moves.

Use semantic foreground/background pairs with text and a recognizable icon
or shape. Success indicates a completed operation, info indicates progress or
observed evidence, warning indicates review or conflict, danger indicates
failure or destructive intent, and neutral covers idle, unknown, skipped or
read-only states. Each label names the actual state. Keep local/released source
and version pins visible as text. Use semantic color sparingly around them.

## Typography

Use the UI sans stack with local fallbacks. Reserve monospace for exact task
IDs, paths, revisions, field names and values. Use 11 px for secondary
metadata, 12 px for compact labels and code, and 14 px for reading and recovery
copy. Use 16 px for component titles, 20 px for section titles and 32 px for
the gallery page title. Prefer normal case, clear weights and steady line
height. Allow long technical values to wrap, or provide an accessible way to
read and copy the full value.

## Layout

Use the 4 px spacing cadence. Align labels, values and actions across compact
rows. Use spacing and short headings to group tools, with the primary action
at the decision it affects. Keep progress and recovery near the action.
Reserve visual weight for the selected item, its inputs, and the working
state. Use flat, scannable rows for search and results.

### Information architecture

The gallery groups Foundations, Controls, Workflow, Density and Feedback.
Each group has a **Sheet** story for capture. Keep isolated component states
and a bounded workflow example easy to find. The synthetic `sales_forecast`
starts with Sample sales flowing into Forecast online and Forecast retail.
Both forecasts feed Combine totals. The saved starting revision uses
`previous_online` and returns 12 + 9 = 21. Choosing `online` for Forecast
online’s sales argument, saving a new revision and running it returns
14 + 9 = 23. Retry uses the snapshot of the failed attempt even if a newer
revision has since been saved.

In the live editor, name the connected project and the current flow beside
the flow actions. Keep the searchable library and collapsible inspector on
resizable sides of the canvas. Give each divider one visible boundary.
Keep zoom and fit at the bottom left of the canvas and fullscreen at its
top right. Place **Run** and **Cancel** at the right of the action bar,
aligned with fullscreen and visually apart from editing actions. Pair run and
cancel labels with meaningful icons. Keep execution details, the selected
wiring and the final result available together. Use a slim scrollbar whose
thumb and focus remain visible.

### Responsive behavior

Review at 1280, 1440 and 1920 CSS px, with additional checks for browser zoom,
long labels and narrower windows. At constrained widths wrap or stack gallery
sections and move secondary actions to a labelled menu. Keep the primary action
and state together. Keep text, targets and focus affordances large enough to
use. Confine necessary horizontal scrolling to wide data or graph regions,
keep independent scrolling predictable, and keep focused controls in view.
Gallery reflow is separate from the desktop editor’s authoring support policy.
For the live workbench, use the baseline 1100 CSS px authoring boundary until
a supported alternative is verified. Below it, show the width notice and a
reachable **Export draft** action. Returning to the authoring view should
preserve the project, working draft and selection. Check the recovery path
at a narrow window and actual browser zoom.

## Elevation & Depth

Use tonal layering and quiet rules for structure. A dialog or menu can use a
backdrop or restrained shadow to show that it sits above a panel. Use a single
clear boundary for ordinary panels. Keep inactive structure quiet enough for
selected items, focus, errors and current progress to stand out.

## Shapes

Match control corners across buttons, inputs and selectors. Reserve the panel
radius for contained groups and the pill shape for short status or selection
labels. Use consistent stroke weights and visible hit areas. Label interactive
icons, and pair semantic icons with text. Keep illustrations and ornament out
of workflows and sheets.

## Motion & Micro-interaction

Use quick local changes for hover, selection and feedback. Keep focus rings and
drag previews immediate. Preserve graph geometry, panel widths and scroll
position as state changes. A wire follows the pointer during a drag and shows
valid targets through color plus another cue. An explicit Connect action
shows the same eligibility and preview. Use an immediate state change under
reduced motion. Keep progress readable as text and avoid decorative loops.

## Voice & Content Strategy

### Content voice

Write calm, precise, sentence-case labels with verbs that name the result,
such as **Add task**, **Connect**, **Save flow**, **Reopen saved flow** and
**Retry run**. Use **task**, **flow**, **argument**, **field**, **draft**,
**saved flow**, **last run** and **pin** consistently. Keep messages close
to the affected control. Include the affected item, what happened, and the
next available action. For example, “This source changed on disk. Your draft
is kept. Reopen the saved flow to compare.” Clear the conflict message after
successful recovery and announce the result once. Label fixtures and runs in
the gallery as simulated.

## Components

Use native buttons, fields, selectors, disclosure controls, dialogs and tables
where their semantics fit. Keep control height and label alignment consistent.
Use one primary action per decision group, outlined secondary controls, and
quiet buttons for low-priority actions. Show hover, focus, pressed, selected,
disabled and read-only states as applicable. Show a short visible reason for
unavailable actions. Disabled actions are unavailable. Read-only data remains
readable and copyable.

| Example | Shared behavior |
| --- | --- |
| Task search and rows | Search by task name or ID. Show identity, local or released source, resolved version and a pin when fixed. Keep version changes explicit. Save and run examples retain the selected pin. |
| Connections | Show which source and field supply each destination argument. Drag from a handle or invoke **Connect** and choose a source, target and argument from labelled controls. Both routes use the same rules, input choices and final mapping. Expose reconnect and remove on the same connection row. Reject duplicates, cycles and invalid targets without changing existing mappings. Keep focus and the previous connection on cancellation or rejection. |
| Field picker and inputs | Offer nested keys or indexes when known. Mark fields **Recognized** when supported by a declaration or static metadata, **Observed** when seen in a specific run, and **Unknown** when evidence is unavailable. Observed fields can vary between runs. When fields are unknown, keep the existing mapping visible and offer **Whole result** as an explicit choice wherever it can be attempted. It passes the complete output unchanged. The receiving input still validates the value it gets. A mapping change affects the draft until saved. Keep an optional labelled raw path disclosure for exact or unavailable fields, with inline validation and independent Apply/Cancel. Preserve literal and unknown inputs and apply defaults only when the author agrees. |
| Save and source review | Keep **Draft** (including browser autosave), **Saved** (project source and revision) and **Last run** (executed saved revision and result) separately identifiable. Preserve handwritten code, comments, names, encoding, newline style and unchanged sidecar bytes. Show proposed file changes and affected flows before a live source edit. For this live pass, shared source and unsafe edits are refused and the draft is kept. The gallery demonstrates a synthetic shared-source confirmation. |
| Execution and results | Keep concise progress and failure next to the run action. Show the recorded revision, task version and relevant result or structured error in read-only details. Older evidence stays labelled when the draft or saved revision changes. If retry is offered, identify the revision it will use. Cancelling an execution can leave side effects. |
| Dialogs and disclosures | Use a named modal dialog for destructive replacement and source-change review. Start focus inside, keep the background inert, support Escape for safe cancellation and restore focus to the trigger or a meaningful successor. Keep field values and validation when a section is closed and reopened. |

### Accessibility

Target WCAG 2.2 AA in review. Check 4.5:1 for ordinary text, 3:1 for large
text and 3:1 for meaningful non-text boundaries against their adjacent layers.
Ensure keyboard controls, readable labels, a predictable tab order and a
visible focus indicator in standard and forced colors. Keep controls at least
24 × 24 CSS px or provide WCAG-compliant target spacing. Expand small graph
handle hit areas and provide the same actions through labelled buttons and
selectors. Announce loading and recoveries through a polite status region,
and urgent errors through an appropriate alert. Use labelled controls and
described errors. Avoid moving focus for routine updates. Review reduced
motion, focus visibility and return, zoom, forced colors and combined
focus/selection states on each rendered surface. Selecting a library task,
node or connection should expose its selection programmatically and in the
inspector. Selection remains visible when keyboard focus moves. A removed
connection returns focus to a reachable control for the current selection.

### Interaction states

| State | Expected response |
| --- | --- |
| Loading or slow | Keep current content when available and show what is loading. Keep source, draft and selection visible. |
| Empty or no match | Say what belongs in the region. Offer **Add task**, **Clear search** or another action that fits the cause. |
| Invalid mapping or value | Identify the input and the accepted shape. Keep the draft and preceding valid mapping. |
| Offline or failed save | Indicate whether the draft is still recoverable and whether disk writes occurred when known. Offer retry or export from a stable point. |
| Stale or shared source | Keep the unsaved draft. Show the changed source or affected flows and the available recovery. Reopen or compare only by explicit action. Clear resolved conflict feedback after a successful reopen. Keep browser autosave distinct from project save. |
| Running, failed or completed | Name the current state and revision. Preserve prior evidence with its own label. Replace pending copy when final results or a failure arrive. Mark simulated execution in the gallery. |

## Do's and Don'ts

- Reuse shared token roles and native interaction patterns. Keep sage limited
  to priority and selection, with a separate visible focus treatment.
- Give graph actions a pointer and a keyboard path. Keep technical values
  inspectable and editable where allowed, with code-shaped inputs optional
  for common jobs.
- Protect drafts and ordinary Python. Keep source, version, revision and
  execution state visible wherever they affect a decision.
- Keep sample status, screenshots and review claims tied to the exact surface
  they describe. Gallery interactions demonstrate the design. Editor behavior
  needs separate testing against real files and the normal loader.

## Implementation constraints

The local Storybook package is a standalone, development-only reference.
The example keeps drafts, saved revisions and runs in browser memory and
resets them on reload. It has no connection to the editor bridge. Its
shared-source and conflict dialogs demonstrate recovery choices for
synthetic snapshots. Real Python saves and headless execution belong to
the editor and its loader. Keep gallery and sheets outside package runtime
and release paths. Apply the shared token roles through the editor theme, with
the existing React Flow renderer and accessible native controls. Orchestrator
owns integration.

### Live editor acceptance

These are requirements for a private candidate. Use a configured local
project and its normal Python environment. Record the candidate commit,
project fixture and expected results with the review.

1. **Project and library.** Open a saved flow and keep its active name and
   project visible. Discover actual bindings by name and ID, including a
   local task and a pinned dependency. Show the source and selected version
   or pin. Identify unavailable bindings and unresolved pins. Keep version
   changes explicit and verify an unrelated edit retains the resolved pin.
2. **Canvas and inspector.** Use a branching flow. Add a task, set an ordinary
   argument and change a field visually. Compare drag and click/keyboard
   connect, reconnect and remove. Confirm they show the same destination
   argument and persist the same mapping. Check invalid targets, cancellation,
   undo/redo and copy/paste. Keep recognized fields, observed fields with run
   provenance, and unknown fields identifiable. Show the existing path when
   no field is known. Offer **Whole result** wherever it can be attempted and
   put raw paths behind an optional disclosure. Choosing common arguments
   and fields requires no JSON.
3. **Save and recover.** Review is read-only. Show the proposed file changes
   and affected flow names before an allowed source write. Refuse shared
   source and unsupported or ambiguous edits. An external edit or a changed
   proposal invalidates the review and requires a fresh review before apply.
   Verify refusal and cancellation leave the draft and disk intact.
   Verify layout-only writes leave Python and TOML
   byte-identical and a supported patch preserves unrelated code, names,
   comments, encoding and line endings. On successful save, display the
   returned project revision. Offer a way to export the dirty draft before
   explicitly reopening after a conflict. Verify the expected disk mapping
   and clear the resolved feedback.
4. **Run and inspect.** Run the saved revision after reopen. When there are
   unsaved edits, identify the saved revision that will run and keep the draft
   intact. Show the run ID, executed revision, mappings, task results and
   structured failure details where available. Completion replaces waiting
   copy and keeps the graph and result reachable. Save a newer revision and
   confirm the prior run record still describes the revision it executed.
   Close the bridge and compare
   outputs from the same saved source and resolved task pin through the CLI
   and normal Python loader. Check that save and run leave the project
   dependency store intact.
5. **Access and recovery.** Check pointer and keyboard selection, focus return,
   status announcements, reduced motion, forced colors and persistent
   selection. Review 1280, 1440 and 1920 CSS px and long values. Verify that
   narrow windows and zoom leave draft recovery reachable.

Update the [unreleased editor guide](ui/README.md) after the candidate
walkthrough. The [gallery signoff](#gallery-token-map-and-signoff) covers the
synthetic states.

### Gallery token map and signoff

The mapping below was verified against `design-system/src/tokens.css` at
gallery commit `a4c09f87eddee34b14013da67728e2bb6b29327d`. Check the stylesheet
and rendered stories again on the integration revision. The older editor
palette in the appendix remains historical evidence.

| Document token | Gallery CSS |
| --- | --- |
| `colors.primary`, `primary-hover`, `on-primary` | `--color-accent`, `--color-accent-hover`, `--color-on-accent` |
| Remaining `colors.<role>` | `--color-<role>`, including foreground and `-bg` pairs |
| `typography.*.fontFamily` | `--font-ui` for the six UI styles, `--font-mono` for code |
| `typography.{caption,label,body,component-title,section-title,page-title}.fontSize` | `--text-xs`, `--text-sm`, `--text-base`, `--text-lg`, `--text-xl`, `--text-title` in order. Code shares `--text-sm`. |
| `typography.*.lineHeight` | `--line-normal` for caption, label, body and code. `--line-tight` for titles. |
| `spacing.space-<n>`, `rounded.<role>` | `--space-<n>`, `--radius-<role>` |
| `spacing.control-height` (shared by both buttons) | `--control-height` |
| `motion.state-change.duration`, `timingFunction` | `--motion-fast`, `--motion-ease`. Reduced motion overrides duration to `0ms`. |

1. Select the integration revision and record the docs commit, gallery commit
   and static build identity. Lint `DESIGN.md` against the Google Labs format.
   Resolve aliases and compare each mapped value with the committed CSS, using
   normalized units, hex and font lists. Inspect each CSS variable’s use in
   components and reconcile missing, extra semantic or duplicated literal
   values. Derive component colors and radii from mapped primitives.
2. In the actual stories, verify computed styles for controls, semantic pairs,
   selected and focus states, type roles, dimensions and reduced motion.
   Check contrast, keyboard and pointer equivalence, errors and responsive
   density against the same revision. Record the observed results.
3. Build the gallery and capture its five `Reference/*` **Sheet** stories
   from the Storybook index at 1280, 1440 and 1920 CSS px. Verify fonts, assets,
   overflow and full content capture. Record browser, viewports, gallery SHA
   and sheet checksums. Rebuild and recapture when token or story changes
   change the visuals.

**Gallery baseline verification.** All 49 mapped CSS custom properties and
the reduced-motion override match the frozen build. Chromium at 1440 × 900
verified representative styles in all five sheets, including the type sizes
and line heights for the six specimens, 12 px/18 px code, and 16 px/18.4 px
panel headings. With the stronger `#7f8b80` boundary, unselected task borders
measure 4.64:1 against the panel, 4.16:1 against the resting fill and 3.16:1
against the hovered fill. The secondary button border also measures 3.16:1
against its hovered fill. The five status badges have text and an icon, with
text contrast between 7.00:1 and 7.90:1. Reduced motion stops the progress
spinner and sets the primary button transition to 0 ms.

In standard colors the selected Density row’s body text measured 10.06:1
against its fill. Pressed library task and graph node labels use light sage
at 7.93:1. The solid 2 px keyboard ring with a 3 px offset coexists with
the selected border and remains visible on graph ports.

The current build shows a double border on pressed library tasks and graph
nodes, and an underline on the current sheet, in Chromium’s forced light
and dark palettes. The separate focus ring remains visible. Graph wires
and port indicators measure 21:1 in both forced palettes. In Density at
640 and 1440 CSS px, switching rows and density modes with the keyboard
keeps the selected row’s 3 px bar and the pressed row and mode’s 2 px
underlines after focus moves to navigation. The bar measures 21:1 against
the computed row fill in both tested forced palettes. The solid 2 px focus
ring at a 3 px offset stays distinct while each control has focus.
Standard-color selection measurements match the preceding build.

In Density the detail panel stacks below the table at 760 CSS px and
below. At actual 200% Chromium page zoom, a 1280 px window yielded a
640 CSS px viewport. The table and detail panel had no overlap, and the
Value header remained reachable from its center and right edge. The local
unknown-output story kept the `units` path at saved r1 until the author
explicitly saved **Whole result**. Running r2 passed the synthetic scalar
12 to the numeric input.

The Google Labs linter reported zero errors and two warnings for the
structural and control borders, whose use is specified in prose. Run it with
`npx @google/design.md@0.5.0 lint DESIGN.md --format json` using an
approved local tool or package cache. Its component color checks cover text
and backgrounds. Structural borders, control boundaries, focus rings and
interaction need the rendered gallery review above.
[Google Labs DESIGN.md format specification](https://github.com/google-labs-code/design.md/blob/326ec860e51fce0241ce4d750df0fe880a374759/docs/spec.md)

## Open questions

- [ ] Builder and Reviewer confirm live labels, selection/focus, mappings and
  narrow-window recovery on the runnable candidate.
- [ ] Operator verifies source review and refusal, byte preservation, pinned
  execution and headless parity on that same candidate. Writer reconciles
  current usage with the verified result before Orchestrator integrates it.

## Historical editor reference

The prior design at the pinned editor commit is retained below. Its former
token block is a read-only snapshot and its prose records the 2026-10-30
Expressive editor decisions. Its values, branch status and implementation claims
describe that earlier work.

```text
name: Weavem selected Expressive workbench
description: Expressive composition with owner-approved sage and olive palette
colors:
  canvas: "#0c0f09"
  panel: "#080a06"
  surface: "#212818"
  control: "#262e1b"
  control-hover: "#323d24"
  line: "#374227"
  control-line: "#72845e"
  running: "#aebcff"
  running-line: "#8197ef"
  failed: "#f0a19a"
  failed-line: "#d77b74"
  skipped: "#bdc5c7"
  skipped-line: "#879196"
  pending: "#d9bc88"
  pending-line: "#b99763"
  line-hover: "#485733"
  ink: "#edf1e7"
  muted: "#c6d2b4"
  accent: "#90a96e"
  accent-hover: "#aabd90"
  on-accent: "#10140c"
  soft: "#c2cfaf"
  secondary-line: "#596b3f"
  local-line: "#728a52"
  released: "#b4c1ff"
  released-line: "#566494"
  danger: "#754645"
  danger-hover: "#875252"
  danger-ink: "#efb1ae"
  warning: "#d8c28a"
  error: "#e0ab6f"
  scrollbar: "#5e704a"
typography:
  label:
    fontFamily: 'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif'
    fontSize: "12px"
    fontWeight: 650
rounded:
  control: "7px"
  field: "6px"
  card: "8px"
spacing:
  base: "4px"
  group: "8px"
```

### Design — selected Expressive composition

### Colors

Extracted theme tokens appear in the frontmatter; `ui/src/theme.css` remains
the executable source. This experiment preserves canvas, panel, accent and text
colors, strengthening control boundaries and tokenizing execution states.

### Typography

System UI sans-serif with monospace reserved for identifiers/code. Functional
metadata has an 11px floor; explanatory help uses 12px. These are practical
legibility changes, not a claim of WCAG conformance.

### Source of truth

Status: Owner-selected composition and palette · 2026-10-30 · Surface: local node editor.
Branch: `experiment/impeccable-expressive`; based on practical checkpoint `d193682`.
The owner selected the Expressive composition while explicitly restoring the
approved sage/olive palette. This branch is not yet merged into the continuation
branch or released; selection is not a publication claim.
Evidence: the owner-approved interactive/dark/React Flow choices; masterplan v8
sections 18, 26 (Visual representation), and 29.7; the existing
[project metadata API](docs/users/reference.md#local-project-metadata-python-api).
The selected design uses the owner-provided sage/olive palette and the Expressive
instrument-desk composition, retaining the three-region workbench and all execution
semantics. The earlier blue-black/cyan palette is historical, not the current
visual authority. The comparison brief is recorded in
[the lab design review](docs/project/impeccable-lab-design-review.md).
This is a prototype design contract, not a new supported Python feature.

### Brand

A precise, calm engineering workbench. Trust comes from visible task identity,
version, provenance, local state, and honest prototype labels. Avoid gradients,
glass panels, decorative charts, fake execution status, and invented task types.

### Product goals

Prove that people can find tasks, compose a flow, inspect its metadata, and
save ordinary Python in the project's existing `flows/` directory. Python is
the executable source of truth: the UI is another authoring surface, not another
execution engine. CLI, Python, and GUI use the same saved flow and project
bindings. Optional layout data must not affect execution. Visual round-tripping
supports a conservative Python subset; other code stays intact and runnable,
with visual rewriting disabled. Native preparation is automatic, not a
confirmation dialog. Success is save/run/reopen parity without the UI, explicit
argument wiring, observable execution, and no silent data replacement. Publication, accounts,
and remote execution remain outside this prototype.

### Personas and jobs

Flow authors and data-oriented users exploring visual composition. Framework
maintainers evaluate the metadata/editor boundary. Desktop browsers are primary;
no Python installation is required to open the non-executable demo UI. Running
real tasks requires the project's supported Python environment.

### Information architecture

One workbench: top application/draft toolbar; left searchable task library;
central graph canvas; right node inspector; bottom lightweight state/graph summary.
Library and inspector widths are independently resizable and remembered locally as a
versioned layout preference; the canvas always retains a minimum usable width.
New/import/open/export and project-connection actions are explicit. Run/cancel,
per-node statuses, result previews, and logs expose actual execution. Owner-facing prototype records stay
separate from the released application-user manual.

### Design principles

One task vocabulary, another authoring surface. React Flow owns presentation,
never Weavem execution. Node instances reference task records; duplicate instances
are allowed. Each executable wire names its destination argument and passes the
whole upstream result or an explicit nested-field path; task descriptions are not machine-validated type schemas. The canvas and inspector read the same draft edge list: both incoming and outgoing wires remain inspectable, mappable, selectable, and deletable. Reconnecting a wire on an empty canvas disconnects it; invalid, cancelled, and outside-canvas releases preserve it.
Published provenance is metadata, not a claim of verified bytes or trusted code.
Preserve current work when input is invalid; confirm before replacing a draft.

### Visual language

Deep olive canvas (#0c0f09), dark olive panels (#080a06), task surfaces
(#212818), and control surfaces (#262e1b). Text is off-white (#edf1e7),
secondary text is muted sage (#c6d2b4), and sage (#90a96e) marks execution,
wires, focus and selection. Control boundaries use #72845e; quiet structural
rules use #374227. Error/warning/provenance remain distinct
and labelled rather than decorative.

The instrument-desk identity comes from stronger hierarchy: 16px task titles,
14px inspector sections, 12px prose/controls, 11px metadata; a named flow row,
compact labelled-for-accessibility history controls, and a separate execution
group anchored to the canvas boundary. Details use local/system sans and code
identifiers use monospace. No remote fonts or image assets.

The normal workbench has no decorative or perpetual motion. Selected nodes use
an offset outline; panels, native scrolling, and graph geometry remain stable.
The opt-in Motion lab is the only ambitious effect: a native View Transition
morphs an illustrative whole-result value into one selected field. It never
runs tasks, edits drafts, or signals real execution. Unsupported/reduced-motion
paths show the same sample instantly. Native dialog handles Escape, background
inertness, and focus; closing returns to the Motion lab trigger.

#### Scrollbars

Native scrolling uses a slim, rounded olive thumb (`#5e704a`) on a transparent
track, brightening to sage (`#90a96e`) on thumb hover/drag where supported.
Chromium/Edge/WebKit use 6px scrollbars without arrow buttons; Firefox uses
standard thin scrollbars with browser-defined geometry. Apply consistently to
panels, logs, text fields, and horizontal overflow; do not replace browser
scrolling with JavaScript. Forced-colors mode retains system scrollbar styling.

Implementation is limited to CSS plus regression checks for appearance, native
wheel/keyboard/thumb scrolling, narrow panels, and forced-colors fallback.
[Browser styling precedence](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/::-webkit-scrollbar)
requires resetting standard scrollbar properties to `auto` when using the
pseudo-element styling path. Platform overlay/autohide preferences still apply.

### Components

Task library/search/provenance filters, metadata-driven task node with generic
handles, graph controls/minimap, draft toolbar/status, node inspector, JSON
parameter editor, incoming/outgoing connection lists with mapping controls,
reconnectable wire endpoints, and draggable/keyboard panel separators. Run/cancel sits at the
right of the shared draft-action toolbar with play/stop icons and no divider line.
The toolbar aligns with the canvas at the default panel widths and stays anchored
when either panel is resized; resizing the window still adapts its width.
Task-library cards use a pointer (hand) cursor to signal interaction; their existing
drag and Add task behaviors are unchanged.
The canvas header controls only
canvas fullscreen; React Flow retains its bottom-left zoom and fit controls.
Panel boundaries use only the resizer line. Cancel uses a muted red fill with
bright off-white text and icons; idle Run uses the sage accent.
Keyboard connection controls, replacement confirmation, and visible
import/storage errors remain available. Tailwind theme tokens own the shared palette and control styles; native CSS retains canvas and layout integration.
Outgoing connections contain a collapsible Add connection control. Its choices
reflect the same graph and eligibility rules as pointer wiring: existing targets
are marked connected and duplicate wires cannot be added. Wire parameter labels
are hidden on the canvas; mappings remain editable in the inspector and are
preserved for execution and export.
Port dots meet the wires continuously with no dark border. Direction is available
through accessible labels and hover tooltips, not repeated input/output text on
every card.
Execution controls and status labels reuse the same components with the candidate
sage/olive palette; semantic status labels remain unchanged.

#### Inspector comparison: collapsible sections

The collapsible inspector variant gives each selected task a compact identity
header followed by Parameters, Connections, Result (when execution data exists),
and Details. Parameters and Connections begin open; Details begins closed.
Native disclosure sections preserve their mounted bodies, so temporarily
collapsing Parameters never loses an unapplied value or JSON validation state.
The panel remembers section openness while moving between task selections.
Details owns node label, notes, and descriptive task metadata. A destructive
action appears once at the bottom of the inspector, outside collapsed Details.
Selecting a wire changes the
header to identify that connection rather than incorrectly describing the
inspector as empty. Connection rows name their peer once and expose one
argument-mapping control; they do not repeat the same mapping as decorative
text. Section headings use 14px, field labels and controls 12px, helper
metadata 11px, and the established 8/12/16px spacing rhythm.

#### Styling and component boundaries

Preserve the approved appearance while migrating incrementally. `ui/src/theme.css`
is the semantic palette, typography, spacing, and radius source for both Tailwind
utilities and remaining CSS. Shared control recipes use Tailwind `@apply`; new
one-off layout can use explicit utility classes. Do not construct utility names
from runtime strings or duplicate palette literals in new controls.

Cascade order is theme → base → React Flow → components → utilities. React Flow's
stylesheet is imported into its own layer from the editor stylesheet. Tailwind
Preflight is deliberately omitted: existing base styles and native form behavior
are part of this prototype's approved baseline. Revisiting the reset requires a
separate visual and accessibility review.

Button and Field components own only repeated presentation/native semantics.
Callers own state, actions, validation and execution. ParameterEditor owns pending
JSON state; its field renderer owns only the type-specific control markup. Keep
these mounted when inspector sections collapse. Do not add generic component
factories, inheritance or a parallel graph state model to satisfy DRY/SOLID.

Keep custom CSS for the grid/resizers, React Flow ports and edges, fullscreen,
responsive rules and 6px native scrollbars. Metadata/raw-JSON and browser
scrollbar fallbacks remain intentional compatibility paths. Tailwind is a build
dependency, not a runtime service: static output and the local bridge are unchanged.

### Accessibility

Aim for WCAG 2.2 AA patterns without claiming an audited conformance level.
Use semantic buttons/labels, visible focus, readable contrast, and live status
messages. Keep React Flow keyboard accessibility enabled. Provide button-based
node creation and inspector-based connection/deletion, not drag-only workflows.
Respect reduced-motion preferences; never communicate provenance by color alone.

### Responsive behavior

Full three-panel editing at desktop widths of 1100px and above. Panel widths clamp
to 220–480px (library) and 260–560px (inspector), preserving a 430px canvas.
Below that,
show a clear desktop-workbench notice instead of compressed, unusable controls;
leave an export/recovery action available. No touch-first editor promise.

### Interaction states

Demo/empty/restored drafts are distinct. Invalid imports leave current work
unchanged. Catalog replacement starts a new draft after confirmation. Import
metadata is not graph reconstruction from Python flows. Autosave is local to
this browser; failures remain visible and export remains available. Corrupt
stored content is not silently overwritten by a demo fallback. Connection failures
do not discard the draft. Running locks graph changes; results belong to the
saved source revision. Native preparation is automatic. Reload can reconnect to
the same backend's active run. Observed task states follow actual Python/Prefect
execution; the UI must not change retry, failure, or orchestration semantics.

### Draft parameters

Use guided fields when the connected project supplies static source-signature or
metadata hints. Show defaults without silently applying them; keep JSON editing
available and preserve unknown keys. Mapped inputs name their upstream node
instead of offering an editable value. Canvas connections and inspector fields
share the same draft edges. Invalid or unapplied edits must not silently run.
Hints are suggestions, not runtime type enforcement; inspecting source never
imports or executes task code.

### Content voice

Use tasks, flows, drafts, catalog, local, released, and prototype. Never capabilities.
Say what is known: descriptive metadata, argument mapping, browser autosave,
and actual run state. Do not label editor output published or sandboxed. Synthetic
demo tasks cannot run, and imported paths do not grant filesystem access.

### Implementation constraints

React + TypeScript + Vite + @xyflow/react, Tailwind CSS via its Vite plugin, and
an npm lockfile; no new state, component-library, or backend framework. Weavem owns a versioned JSON-safe draft
model containing catalog, node instances, edges, configuration, and viewport.
Renderer state is converted to/from it; no React Flow serialization contract.
Import only JSON in the browser; no eval, HTML injection, or outbound telemetry.
An explicit loopback-only standard-library Python bridge serves the built UI,
scopes execution to one project and interpreter, checks host/origin/session token,
and starts a fresh process for each run. No JavaScript task execution engine.
Metadata may contain local paths; browser storage and downloaded files are not
secret stores. Tests cover pure data logic and real browser interactions.
Keep task/flow artifact manifests, dependencies, package version and releases
unchanged. The versioned execution graph is distinct from the layout draft and
from a published flow. Draft schema 1 remains readable; unmapped wires cannot run.

### Open questions

Typed ports, credentials management, parallel execution,
loops, nested flows, scheduling, collaboration, publication, and production
deployment remain deferred. Execution is trusted local code, not a sandbox;
cancellation cannot undo side effects.

### Editor experience extension

Task authors own Python behavior and ordinary interfaces; the editor owns control
presentation. Declared and observed output structures are labelled separately.
Selecting upstream dictionary keys/list indexes generates normal Python code.
Unknown types remain unknown and supported JSON editing remains available.

Draft history records meaningful authoring actions, not selection, viewport,
panel changes, or execution status. Copy/paste preserves internal wires with fresh
identities. Execution side effects are never described as undoable.

Edit flow and Last run are separate views: the former is the current working
code; the latter is read-only recorded evidence tied to a source revision.
Standard tree/table viewers suffice; no task-bundled JavaScript or plugin system.
Toolbar controls share sizing and typography, with execution anchored to the
canvas boundary and secondary actions accessible through More when constrained.


### Selected palette and alignment verification

The selected variant keeps the Expressive 16px task titles, 14px section titles,
12px prose/controls and 11px metadata rather than reverting to the practical
variant's denser type scale. The run JSON field is explicitly 12px monospace;
the project flow picker uses the shared 650 control weight instead of an invalid
font shorthand falling back to 400. Flow-row buttons and the Run button align
to the adjacent input's bottom edge; narrow layouts may wrap the name field
onto its own row. Canvas/header action right edges remain aligned at the default
panel widths with the existing 16px inset. Resized panels intentionally do not
move the default-canvas-anchored toolbar.

The Motion lab backdrop and minimap mask are semantic olive tokens rather than
stray blue-black literals. Hover, selection, focus, native scrollbars, warning,
failure, and provenance colors keep their distinct roles. Semantic blue/purple
provenance or running status does not imply a return to the discarded cyan theme.
