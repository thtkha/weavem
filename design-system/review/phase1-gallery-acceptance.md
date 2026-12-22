# Weavem Phase 1 gallery acceptance

Item 14 covers the shared design rules, interactive Storybook gallery, and sheets rendered from it. The editor baseline is `68179af20c1ac901eea61b13b4f55c8411b58770` on `feat/editor-core-contracts`. Review the gallery as a dense desktop workbench for technical users who prefer minimal coding. Use synthetic data throughout.

## Setup

1. Record the Builder commit and the provenance of the static build. Serve a copy on a free loopback port from a private review directory. To build from source, check out that exact commit in an isolated worktree. From its `design-system/` package use Node 24, `npm ci`, then `npm run storybook` on private loopback port 6006 or `npm run build-storybook -- --output-dir <private-path>` for static output. Keep build files, dependency caches, browser data, and evidence under the approved private review directory.
2. Use a fresh browser profile, 100% zoom, and a 1440 × 900 CSS-pixel story viewport. Log browser version, viewport, zoom, OS, and build command or static build checksum. Open each sheet at `/iframe.html?id=<id>&viewMode=story`. For an interaction, start on the sheet or follow the corresponding interactive story in the gallery index. Record the actual story ID and visible controls. A required journey with no reachable interactive fixture fails coverage.
3. Use a fresh fixture for each case unless the steps continue a prior case. Open the primary gallery entry once to review navigation, then use the standalone story frames to measure the actual workbench content. Confirm the preview identifies its synthetic data and that the browser makes no project API calls. Keep the existing editor and project data outside the test.

| Sheet ID | Check |
| --- | --- |
| `reference-foundations--sheet` | F1 palette, typography, spacing, icons and contrast |
| `reference-controls--sheet` | C1 keyboard path, focus, forms, dialogs and control states. D1 comparison for persistent pressed cues |
| `reference-workflow--sheet` | W1–W6 on the synthetic flow |
| `reference-density--sheet` | D1 desktop widths, long labels, empty containers and selection |
| `reference-feedback--sheet` | C1 announcements, W4–W6 recovery states and D1 empty states |

### Fixture

Open `sales_forecast` with four tasks and four directed connections. Search for `forecast_online` to find **Forecast online**. The online input initially maps `previous_online`; change it to `online` through the visual chooser. Use the same graph for all input methods.

| From | Into | Expected after correction |
| --- | --- | --- |
| Sample sales → `online` (12) | Forecast online → `sales` | Online forecast 14 |
| Sample sales → `retail` (8) | Forecast retail → `sales` | Retail forecast 9 |
| Forecast online → whole result | Combine totals → `online` | 14 |
| Forecast retail → whole result | Combine totals → `retail` | 9 |

The final result exposes online **14**, retail **9**, and total **23**. The earlier real-editor fixture used `previous_online=10`, giving 12 online and 21 total before the mapping change. Use that result as a negative control where the gallery carries the same historical values.

## Manual cases

### F1 · Foundations and contrast

- **Setup** — Foundations plus the selected, focused, error and run states from Controls, Workflow and Feedback.
- **Steps** — Inspect the live colors of text, icons, controls, focus cues and necessary graph marks against their rendered adjacent backgrounds. Measure composite colors when translucent. Inspect default, hover, focus, selected, disabled and semantic states. Review a grayscale view and the accessibility tree.
- **Pass** — The workbench uses neutral charcoal layers, with restrained sage `#90A96E` for primary actions and selection. Focus and selection are separately identifiable. Spacing and type establish hierarchy at desktop density. WCAG 2.2 targets used here are at least 4.5:1 for normal text, 3:1 for large text (18 pt regular or 14 pt bold), and 3:1 for required graphical and control indicators against adjacent colors. Record applicable inactive-control exceptions. Warning, error, success, in-progress, pins and selection convey meaning through text, icons, shape or another visible cue alongside color. Interactive state also appears programmatically where applicable.
- **Retain** — Contrast table with actual color pairs, state, ratio and criterion. Annotated capture or reference to Operator evidence and accessibility-tree excerpts.

### C1 · Keyboard and focus

- **Setup** — Controls, Feedback and Workflow. Start at the top of the frame.
- **Steps** — Use Tab and Shift+Tab between regions, arrow keys in composite controls, and Enter or Space to activate. Search, select a task, configure an input, open and close a mapping or confirmation dialog, run the fixture and inspect the result without a mouse. Dismiss each overlay, including a cancel path and Escape where supported. Compare editable, read-only and loading examples. Trigger a status change and one error with a screen reader if available.
- **Pass** — Every primary action is reachable in a logical order. Focus is visible against the dark surfaces, stays accessible while scrolling, and is never wholly obscured by sticky UI. Modal focus stays inside while open and returns to the opener or a logical next control when it disappears. Nonmodal panels allow keyboard exit. Controls and links have accurate names, read-only values remain readable, errors are associated with fields, and status changes are exposed to assistive technology without taking focus unnecessarily.
- **Retain** — Forward and reverse focus sequence, opener/return elements, focus captures or trace, and status announcements or an explicit screen-reader gap.

### W1 · Find, configure and identify pins

- **Setup** — Workflow library and inspector.
- **Steps** — Search by task name and ID, select Forecast online, edit a supported input, switch selection and return. Open a pinned fixture entry and compare its library, selected task and details labels with a local/unpinned entry.
- **Pass** — Search matches the correct item. The edited value survives the selection change and stays bound to its task. The task ID and version are legible, with pin status and provenance available without relying on hover or color. Display any supplied immutable pin identifier or digest in reachable details, with a way to read its full value. Changing selection or viewing a pin leaves the binding intact.
- **Retain** — Search result, input before and after, pin details with synthetic ID/version, and comparison to the local/unpinned entry.

### W2 · Equivalent connection actions

- **Setup** — Reset to the same diamond with the Sample sales → Forecast online edge removed.
- **Steps** — Create that edge by dragging, then repeat from reset using clicks without dragging, then using only the keyboard. In each pass bind `online` to `sales`, inspect both endpoints, and remove the edge using the equivalent controls. Compare graphs after create and remove. Attempt a duplicate and cancel an in-progress connection. If the story offers draggable placement or resizing, compare the non-drag alternatives too.
- **Pass** — All paths permit the same four connections and mappings, with exactly one edge for the operation and the same three edges after removal. Cancellation leaves the prior graph intact. A duplicate attempt never creates a second edge to the same input. Inspecting either endpoint shows the same mapping. Non-drag pointer and keyboard alternatives are independently usable.
- **Retain** — Matched before/after graph details from each input path, including endpoint, field, target argument and edge count, plus the cancel state.

### W3 · Visual field mapping

- **Setup** — Workflow with an existing `previous_online → sales` mapping.
- **Steps** — Open the connection in an unknown-output fixture, then in a sample or observed-output fixture. Inspect the existing path and Whole result. Select `online → sales` using visual controls, confirm, leave the panel, and return. If declared fields also appear, compare the source labels.
- **Pass** — Existing mappings remain readable when the schema is unknown. Unknown output is explicit and offers a usable Whole result choice. Sample or observed fields identify their source and uncertainty. The corrected connection is visible in the inspector and graph details with its source field and target argument. The fixture journey requires no JSON or Python entry, and dismissing an unapplied change preserves the current mapping.
- **Retain** — Unknown and sample states, initial and applied mapping, and the chooser’s field-source label.

### W4 · Validation, failure and retry

- **Setup** — Workflow and Feedback with a missing required mapping and a simulated run failure.
- **Steps** — Attempt to save or run with the missing mapping. Correct it and retry the blocked action. Start the valid simulated run, trigger the failure, then exercise the offered retry once with the corrected fixture.
- **Pass** — The missing field and recovery action are identifiable and invalid work never becomes the saved revision or a run. Edits survive the error. The run has distinct progress and failure states with enough task context to recover. Retry creates one simulated attempt for the intended saved revision, clears transient errors on success, and exposes four successful tasks and total **23**.
- **Retain** — Invalid state, corrected state, progress, failure, retry and completion with synthetic revision or attempt identifiers.

### W5 · Stale save and shared-source impact

- **Setup** — Workflow and Feedback with a competing saved revision and a sibling flow sharing the source.
- **Steps** — Start from saved A. Make an unmistakable draft edit such as the corrected online field. Trigger the competing save to B using the simulator, then attempt Save from A. Inspect the conflict and shared-source details. Cancel a proposed recovery, verify the draft still exists, then use the explicit compare/reopen and reapply path to save against B. Exercise cancel and confirm on the shared-source warning.
- **Pass** — A stale save leaves B intact and preserves the local edit, including through the recovery decision. The UI identifies which revision is current, the source at risk, and the sibling flow or scope of impact before commit. Recovery never performs a blind overwrite. Cancel leaves saved state and the draft intact. After successful recovery, the conflict clears and only the intended change lands. Shared-source effects follow the shown impact.
- **Retain** — Draft marker and revision before/after refusal, named shared source and sibling, cancel/confirm states, and revision after recovery with the former warning cleared.

### W6 · Browser draft, saved flow and last run

- **Setup** — Workflow with no run recorded, then a completed run.
- **Steps** — Open the saved `sales_forecast` with `previous_online → Forecast online.sales`. Change it to `online → Forecast online.sales` through the visual chooser and save. Use the gallery's saved-flow reopen action and verify the mapping survives. Run that saved revision and record the run identity, executed revision, four task results and executed field mapping in **Last run**. In the draft, change the online mapping back to `previous_online`. Reopen **Last run** and compare its mapping and revision with the edited draft. Save the changed draft as a new revision without running, then inspect **Last run** again. Reload the frame separately to exercise any stated browser persistence.
- **Pass** — No-run state is explicit. Browser draft edits and saved flow changes have separate status and identity. Reopen loads the saved `online → Forecast online.sales` mapping. Last run displays **14 + 9 = 23** with the run identity and executed revision. The recorded mapping still reads `online → Forecast online.sales` after the draft and later saved revision show `previous_online → Forecast online.sales`. Any reset on reload is described accurately as fixture behavior. Ended progress clears and run details leave the graph readable.
- **Retain** — Corrected mapping after saved-flow reopen, IDs and four task results for the completed run, and the same executed-mapping view after changing the draft and after saving the later revision. Include browser reload behavior.

### D1 · Desktop density and empty states

- **Setup** — Density plus Workflow and Feedback.
- **Steps** — Check 1920 × 1080, 1440 × 900 and 1280 × 800 CSS pixels. At 1280, repeat search, mapping and run inspection with a 60+ character task, field or source label. Try 200% zoom and inspect the narrow fallback. Search for no matches, clear search, then open empty canvas, no selection and no run.
- **Pass** — At 1280 × 800 the library, canvas, inspector and execution details coexist with usable contained scrolling, no overlap, no lost action, and no page-wide horizontal scroll to reach controls. Truncated labels have a keyboard-accessible full value. At zoom the supported compact presentation or desktop fallback keeps recovery reachable. Each empty state explains what is empty and offers the relevant next action when there is one.
- **Retain** — Viewport and zoom measurements, width-specific captures or Operator references, plus long-label, empty and recovery states.

#### Selection and density

- **Steps** — On Density at 1440 and 640 CSS px, repeat in standard colors and Chromium forced light and dark. Start with **online** selected. Tab to **retail**, observe its focus ring before selection, activate it with Space, and verify **Selected forecast** displays `combine_totals.retail` and **9**. Tab away and inspect the row and its embedded pressed button again. Use Enter to switch back to online and verify `combine_totals.online` and **14**. Switch **Compact → Comfortable → Compact** by keyboard, move focus elsewhere after each switch, and verify the row and inspector retain the same selection. On Controls, Tab onto the pressed **Online** specimen and then away to compare its checkmark with the keyboard ring.
- **Pass** — Row and embedded pressed-button selection remain visually identifiable with focus elsewhere in each palette. The current mode also keeps a visible pressed cue. A separate keyboard focus ring appears on the focused control even before it is selected. Each switch updates the inspector and leaves only the current row button and current mode pressed. Switching rows does not shift or clip the table or inspector. Comfortable increases row height and returning to Compact restores it. Controls keeps its pressed checkmark after focus leaves.
- **Retain** — Captures with focus on and away from the toggles, separate row and button paint evidence, inspector field and value, both mode states and a viewport/palette record. Record Chromium media emulation separately from native OS high-contrast and live assistive-technology testing.

Reference criteria for F1, C1 and W2 include use of color, text and non-text contrast, keyboard access, focus order and visibility, focus not obscured, dragging alternatives, target size, error identification and status messages. Check 24 × 24 CSS-pixel pointer targets or document the applicable spacing or other exception for dense controls. [WCAG 2.2](https://www.w3.org/TR/WCAG22/)

## Independent critique and automation

- **Impeccable critique.** Make the visual and usability assessment before reading detector output. Walk the task path as a technical user, a keyboard-dependent user and a user recovering from a failed save. Check hierarchy, recognition of state, error prevention and recovery, type legibility, control density, and the need for coding. Record specific issues and their story/controls, severity, impact and fix. If a local detector is available without global setup, run it against the isolated gallery markup and retain JSON and tool version. Mark a single-reviewer heuristic pass as such. Record detector or full-workflow gaps separately.
- **Vercel review.** Apply the read-only local source and browser checklist for accessible control names, native semantics, focus return, drag alternatives, inline validation, announcements, reduced motion and long content. Record the source location and story ID for each finding. A locally available accessibility scan supplements the manual pass. [Vercel Web Interface Guidelines](https://vercel.com/design/guidelines)
- **Automated smoke.** Run the gallery's documented local checks from its package and retain commands, versions, exit codes and test counts. Prefer existing Storybook interaction/browser tests for the four edges, mapping, result, retries and conflict retention. Check the static story index for all five IDs, and check the loaded stories for page errors and unexpected project-service traffic. Keep automated and manual verdicts independent.

### Focus and incomplete-save regression check

Run [phase1-regressions.mjs](phase1-regressions.mjs) with Node 24 and the existing Playwright verification tooling. The artifact root must contain `revision.txt` with the full gallery commit first, `static-sha256.txt` in `sha256sum` format with paths relative to `storybook-static/`, and the static directory. Pass a new evidence directory whose private parent already exists. The runner serves verified bytes on an automatically selected loopback port and closes the browser and server when it finishes.

```bash
WEAVEM_REVIEW_PLAYWRIGHT=/absolute/path/to/verification/node_modules/playwright/index.mjs \
WEAVEM_REVIEW_BROWSER=/absolute/path/to/chrome-headless-shell \
node design-system/review/phase1-regressions.mjs \
  /absolute/path/to/pinned-artifact FULL_GALLERY_COMMIT /private/review/new-run
```

The browser override is optional when the Playwright-managed Chromium is installed. The runner drives the Controls confirmation and Workflow using their visible roles and labels. Intentional changes to those controls may require updating the locators. Each case records assertions, observed values and capture filenames in `results.json`. Exit 0 means all three pass, exit 1 means a behavioral assertion failed, and exit 2 means a build, tooling or interaction setup error. Check the recorded browser and commit before comparing runs.

On frozen gallery `5a1c2d78f1c3b33d536c4a70ab25c85226847083`, removal leaves focus on the document body when the trigger disappears, Run leaves focus there during progress and after completion, and incomplete Save replaces the runnable snapshot. The test also checks that the incomplete mapping stays editable and that correcting it restores a runnable saved revision and result **23**.

On the four-task gallery, the initial `previous_online` mapping yields **21**. The focus run saves the remap to `online` through the shared-source confirmation before asserting **23**. The incomplete-save case preserves the original runnable revision while the draft is missing its input, then confirms the corrected save and run.

### Density selection regression check

Use the same pinned artifact setup and pass `density-selection` as the fourth argument to [phase1-regressions.mjs](phase1-regressions.mjs). Point `WEAVEM_REVIEW_PLAYWRIGHT` to the verification package's Playwright entry point so the runner can also resolve its existing `pngjs` dependency. The suite runs Density and Controls at each width and palette. It compares paint for the same row, its button and each mode with focus held elsewhere. The row comparison excludes the embedded button so a button cue alone cannot satisfy it.

```bash
WEAVEM_REVIEW_PLAYWRIGHT=/absolute/path/to/verification/node_modules/playwright/index.mjs \
WEAVEM_REVIEW_BROWSER=/absolute/path/to/chrome-headless-shell \
node design-system/review/phase1-regressions.mjs \
  /absolute/path/to/pinned-artifact FULL_GALLERY_COMMIT /private/review/new-density-run density-selection
```

The original Density failure control is `9e731af92133143e3fa911f4d30eaf434f7a4c48`. Selection, mode and inspector behavior work there. In forced colors the rows, row buttons and density mode buttons lose their persistent visual selection cues when focus moves away. The Controls checkmark remains visible.

## Evidence and gate

Record one row per case and method with story ID, exact gallery revision, setup, expected and actual behavior, verdict, and evidence path. Use **Pass** or **Fail** only for executed checks. Put **Not run** (available, pending) and **Unavailable** (missing prerequisite, with reason) in separate result sections. Report failures with reproduction steps and their concrete effect. Reference the Operator's gallery sheets or captures where available and keep diagnostic traces private.

Gallery evidence covers simulated interaction, accessibility, responsive behavior and truthful state cues. A real-backend claim would require separately authorized evidence such as a saved Python diff and revision, conflict refusal with unchanged file bytes, preserved sibling source, and real per-task results linked to a run ID and executed revision. The prior editor's run illustrates the distinction. [Integrated editor acceptance](../../docs/project/core-editor-final-acceptance.md)

Accept the gallery when the required cases pass on the same identified build and the five sheets reflect that build. A lost draft, misleading saved/run state, unreachable primary keyboard path, or required contrast failure blocks acceptance. At protocol handoff the Builder reported the build in progress. Gallery manual and automated checks are pending. Full Impeccable critique and detector results are unavailable for this handoff. No gallery acceptance verdict has been issued.
