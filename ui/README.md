# Weavem visual flow editor

> **Unreleased private walkthrough.** The sales walkthrough evidence comes
> from candidate 02 at `07f5158deceb2c44ec23a645f3ed5ab6f5c3c6bb`. The private
> wheel carries version `0.1.0a2`. Use the archive and wheel digest identified
> by the review handoff.

The editor is a local authoring surface for ordinary Weavem flows. It reads a
project's task bindings and saved flow files, then saves the supported visual
subset back into the same configured flow directories used by code authors.
**Run saved** invokes the same local-flow loader used by the CLI. A flow
saved in the editor can run without the editor. Source-only flows can run
with their existing Python.

The older native-code example has its own contributor setup. See the
[source walkthrough](../examples/editor-local/README.md) and the
[unreleased editor reference](../docs/maintainers/editor-reference.md).

## Start the editor

The editor works with a project selected when the local bridge starts. It never
asks the browser to choose a filesystem path, Python interpreter, or arbitrary
code. The bridge is loopback-only and checks a per-session request token. This
reduces exposure; it is **not** a sandbox. Trusted task code still runs with the
local user's permissions and may have side effects.

### Installed candidate: no frontend tooling

Extract the private review ZIP into a new local directory. It contains the
private wheel, `sales-example.zip`, `manifest.json`, `START-HERE.txt` and
`run_review.py`. From that directory, verify both files and create a fresh
CPython 3.14 environment on Linux x86_64. The install command names the supplied
wheel by its local path. Third-party dependencies may require network access to
your Python package index.

```bash
python3.14 -I run_review.py --verify-only
python3.14 -m venv .venv
.venv/bin/python -m pip install ./weavem-0.1.0a2-py3-none-any.whl
.venv/bin/python -m pip check
.venv/bin/python -I run_review.py
```

If you already have a compatible dependency wheelhouse, set `WHEELHOUSE` to
that directory and use this offline install in place of the install line above.

```bash
.venv/bin/python -m pip install --no-index --find-links "$WHEELHOUSE" ./weavem-0.1.0a2-py3-none-any.whl
```

Open the printed `127.0.0.1` URL. The launcher checks both archive digests and
the installed wheel, then extracts a fresh example and sets private runtime
paths. It chooses a free loopback port and serves the packaged UI without Node.
Keep the terminal open. Ctrl+C stops the bridge and discards this session's
project and runtime. The disclosure named for the connected project shows its
path, interpreter and versions. Workers use that interpreter and the configured
Prefect environment.
For your own trusted project, install its task dependencies in the same
environment you use to run it headlessly.

For an editable checkout, contributors build assets with Node 24:

```bash
npm --prefix ui ci
python scripts/stage-editor.py
python -m weavem editor --project examples/editor-local
```

Staging copies the production build into package-owned `src/weavem/_ui/`. For an
unstaged frontend build, explicitly pass `--ui-dir ui/dist`. A missing packaged
build is an actionable error, not an implicit npm download.

### Choose flow locations

In `weavem.toml`, omit this setting to keep `flows/`, or replace the default:

```toml
[weavem]
flow_paths = ["pipelines", "shared-flows"]
```

The ordered, nonempty list accepts project-relative or explicit absolute directory
paths. Normalized duplicates are removed, preserving order. Only immediate
`*.toml` sidecars are discovered, not nested folders or arbitrary Python files;
reading the catalog never imports flow code. The sidecar stem remains the local
flow name across editor, CLI, and Python metadata. Two roots containing the same
stem are an error naming both paths, not an override mechanism.

New flows use the first configured root. Updating an existing flow preserves its
original root, declared Python source filename, metadata, and layout location.
Each flow still needs its normal metadata sidecar; the layout is optional and
non-executable. Invalid definitions appear with diagnostics in the editor; public
`Project.metadata()` remains strict. Configuration is trusted: an absolute root
allows writes outside the project. Symlinked roots/files are rejected, but this
is not a filesystem sandbox or a defense against a hostile local account.

### Author and run flows

1. Choose `sales_forecast` from **Open flow…**. If prompted, use **Replace
   draft** to switch to the project copy. **Flow name** identifies the flow
   and **Saved** shows its project revision. Use **Search tasks** to find
   `forecast_online` in the **Task library**. Before opening or saving a
   project revision, a fresh draft shows **Browser only**.
2. Select **Run saved**. The starting flow returns a total of **21**.
   Select the **Forecast online** node. In **Parameters**, the picker
   beside the connected `sales` argument is labelled **Sample sales → sales**.
   Select `online` under **Observed**. The first run supplies those observed
   fields. This edit marks the draft **Unsaved changes**. If you choose
   **Run saved** now, the saved revision still returns **21** and the draft
   keeps the `online` mapping.
3. Select **Save** and read **Review project changes**. Check the affected
   flow and the proposed Python change. **Keep editing** closes the review
   and keeps the browser draft. To write the proposal, open **Save** again
   and choose **Confirm save**. The saved revision updates, the draft shows
   **In sync**, and the previous run shows **Earlier revision**.
4. Reopen `sales_forecast` from **Open flow…**, check the mapping, and
   choose **Run saved** again. The total is now **23**. **Last run** shows
   the recorded result. Open **Run details** for the executed revision and
   run ID, or **Full result** for the structured result.

The review example saves to `pipelines/sales_forecast.py` as configured in
`weavem.toml`. To check headless parity before the launcher discards the project,
keep the editor open. From the extracted review directory in a second terminal,
use the `Project` path printed by the launcher and the same interpreter.

```bash
read -r -p 'Project path printed by the editor: ' review_project
headless_dir=$(mktemp -d "$PWD/weavem-headless.XXXXXXXX")
PREFECT_HOME="$headless_dir/prefect" WEAVEM_ARTIFACTS_DIR="$headless_dir/runtime" \
  PREFECT_SERVER_ANALYTICS_ENABLED=false \
  .venv/bin/python -I -m weavem --project "$review_project" flow run sales_forecast
```

The editable subset is intentionally narrow: module-level Weavem task bindings,
a bare `@flow`, sequential keyword task calls with JSON literals or earlier
results, and a dictionary return of terminal results. The editor preserves
unsupported Python and can still run it with JSON flow arguments, but it does
not rewrite it or promise arbitrary-Python round-tripping. It does not provide
nested-flow nodes, loops, parallel scheduling, publication, collaboration, or
a browser execution engine.

A connection supplies one named target argument. A unique unused name can be
suggested from a complete core declaration, not guessed from descriptive text. Literal parameters and a
connection cannot supply the same argument; cycles, missing argument mappings,
and stale release pins stop a run. Descriptive metadata is not a complete type
system, so a graph that saves can still fail in Python at runtime.

### Work with task parameters and results

The core safely describes authored Python without importing or running it, and
schema-2 task manifests preserve that interface for published/native tasks. The
editor projects these same declarations into ordinary parameter names, defaults, docstrings,
`Literal` choices, nullable annotations, locally declared `TypedDict` fields,
and a return annotation. It does not invent UI definitions for task authors.

The following situations remain intentionally general:

- An annotation the inspector cannot safely classify uses a JSON control.
- A schema-2 compiled/released task retains its authored interface without the
  original source. Legacy or incomplete interfaces use advisory metadata or a
  general JSON fallback; descriptive prose never drives wire auto-selection.
- Positional-only arguments, `*args`, and `**kwargs` are not exposed as named
  editor controls.
- Parameter and output hints are advisory. They do not prove the task accepts a
  value or guarantee a downstream result shape.

The field picker sits beside the connected argument in **Parameters**.
**Connection settings** opens the connection controls. From a selected wire,
use **Edit upstream field** to return to the picker. Choose **Whole result**
to pass the upstream value unchanged. Use **Advanced field path** for a
specific key or index path such as `["customers", 0, "email"]`.

The saved Python flow uses ordinary indexing for a selected path. A missing
key or index fails at execution. Observed fields come from a recorded result
and can vary between runs. When fields are unknown, the picker keeps the
existing path visible. Truncated results do not offer observed field choices.

Use **Run parameters** for optional keyword arguments to the flow itself.
Enter a JSON object and correct any **Check JSON** message before running.
Leave the default empty object for the sales example.

Supported built-in results have expandable tree views. Lists of record-like
values can also use a table view. Other Python values have a bounded textual
preview. See the editor reference for the exact preview limits and persistence
boundaries.

### Edit safely

- Use **Undo** and **Redo**, or Ctrl/Cmd+Z and Ctrl/Cmd+Shift+Z (Ctrl/Cmd+Y also
  redoes), outside text fields. History retains 100 edits.
- Use Ctrl/Cmd-click to select several nodes. Ctrl/Cmd+C and Ctrl/Cmd+V copy and
  paste nodes and internal connections using an editor-local clipboard; this
  does not read or write the operating-system clipboard.
- Viewport and panel adjustments, selections, and run results are not history.
  Undo never reverses task side effects.
- **Export draft** and **Open draft** move an editable browser draft. They do not
  publish a task or flow. Browser autosave is local to the URL and browser, not
  a project backup or credential store.

### Recover from a project change

If the loaded flow changes on disk, a save can stop with **Project changed**.
Open **Conflict details** for the reason and current revision when available.
Use **Export draft** to keep your unsaved mapping. Choose **Reopen saved
flow** and confirm **Replace draft** to load the disk version. This clears
the resolved conflict notice. Check the mapping before running or editing
again.

While a run is active, graph editing is locked. Cancelling asks the worker
process to stop. Task side effects can persist.

### Inspect the last run

**Last run** opens a read-only record for the selected flow without changing the
current draft. It contains the captured definition, parameters, node statuses,
bounded logs, and bounded result previews. The record survives a bridge restart,
but a restart does not restore a worker process, cancellation control, or live
tracking. A record that was running at restart is displayed as last observed,
not as a resumable run. Code, dependencies, services, and data may change after
a record is captured, so it is inspection evidence rather than a replay promise.

Run records can contain source, parameters, logs, result previews, and exception
messages. Keep the configured artifact directory private and gitignored. There
is no automatic secret detection or redaction guarantee.

### Handle structured errors

A task may raise `TaskError` to provide an optional machine-readable error code,
affected input, remediation, and retryability advice. It is still a regular
Python exception; retryability does not authorize repeating side effects or
change Prefect's configured retry policy. The exact constructor and the CLI,
worker, and editor representations are in the
[editor reference](../docs/maintainers/editor-reference.md#structured-task-errors).

The CLI writes both the human message and structured `TaskError` JSON to
**stderr** and exits nonzero. Ordinary exceptions remain valid; they have a
best-effort unclassified representation. Do not parse stdout for editor or CLI
failure details.

## Visual-only development server

The Vite development server is useful for visual work but has no execution
bridge. It opens a disconnected workbench without synthetic demo tasks. From the repository root, use Node.js 24 and
npm:

```bash
cd ui
npm ci
npm run dev
```

Vite prints a local URL, normally `http://localhost:5173/`; open the URL printed
by that process and stop it with Ctrl+C. If port 5173 is occupied, choose an
explicit alternative such as `npm run dev -- --port 5174` rather than connecting
to an unrelated listener. Use the [local execution walkthrough](../examples/editor-local/README.md)
and its Python bridge for real task execution. Do not expose a development server
to the public internet.

## Frontend contribution conventions

The editor uses React, TypeScript, Vite, React Flow, and Tailwind CSS. It builds
static assets in `dist/`; Node is required to develop or build the frontend, not
to consume an installed editor or run a saved Python flow. The local Python bridge retains responsibility for
task execution.

- Use semantic tokens in `src/theme.css` for shared colors, typography, spacing,
  and radii. Preserve the approved olive workbench palette and layout.
- Reuse `Button` for standard actions and `Field` for labelled input groups.
  Both retain native props, refs, and accessibility attributes. Keep graph state,
  network calls, and parameter validation outside shared controls.
- Use explicit Tailwind classes for new local layout. Use shared `@apply` recipes
  only for genuinely repeated controls; never construct class names dynamically.
- Preserve the documented cascade layers. Do not casually re-import React Flow
  CSS or add Tailwind Preflight: either can alter forms and canvas behavior.
- Keep canvas, resizer, fullscreen, and scrollbar integration CSS where it
  expresses behavior more clearly. Delete replaced rules rather than retaining
  competing copies.

## Verify editor changes

From `ui/`, run the frontend checks:

```bash
npm run typecheck
npm run lint
npm test
npm run build
export PLAYWRIGHT_BROWSERS_PATH="$PWD/../.artifacts/node-editor/browsers"
npx playwright install chromium
npm run test:e2e
```

The browser suite requires a Playwright Chromium installation and a loopback port
for its preview server. After the frontend build and browser installation, run
this repository-root runtime smoke check:

```bash
node scripts/verify-editor.mjs
```

It starts and stops its own loopback bridge, opens the saved sample flow, runs the
native/Python chain, and retains evidence under `.artifacts/node-editor/live/`.

Keep browser binaries, reports, screenshots, and runtime evidence in the
project's gitignored `.artifacts/node-editor/` directory until review. The
[local execution walkthrough](../examples/editor-local/README.md) gives the
exact setup and operational checks; the [editor reference](../docs/maintainers/editor-reference.md)
covers compatibility and persistence details.

## Design boundary

Core editor data types live in `src/types.ts` and are independent of React Flow.
An editor draft, executable graph, layout file, task manifest and published flow
release have distinct roles. See the [design contract](../DESIGN.md) and
[prototype history](../docs/project/node-editor-prototype.md).

### Installed walkthrough coverage

The clean sales example uses four local Python tasks. The design contract
lists the wider candidate acceptance checks, including released task pins
and shared-source handling. On Linux with CPython 3.14.10 and Chromium,
the candidate 02 sales walkthrough verified that reviewing and cancelling left the
project files intact, and that confirming changed only the intended Python
expression while preserving the metadata. The CLI and Python loader matched
the editor’s two saved results, 21 and 23. Candidate 02 also has a known
canvas obstruction after **Fit View**, **Save** and **Run saved**. The private
packaging rehearsal records the original viewport path. The Phase 1 gallery
uses a synthetic simulation with its own signoff.
[Live acceptance criteria](../DESIGN.md#live-editor-acceptance)
