# Live editor save and run safety

Item 17 protects ordinary Python flow authoring in the private live editor.
The backend lane is `local/weavem-item17-backend-task_270a0d296365`. Its Phase 1
base is `143334fd6cc92a1f12c6e88d291898e9ae5f628c`.

## Local integration

Apply these commits in order on the isolated live-editor integration branch.

1. `c015273ffd6012697d803ae824e7371d3b046dfb` brings in flow authoring recovery,
   runtime snapshots, discovery configuration and safe interface inspection
   from verified shared core `ed9edec303cec59e7620e96f96ffd8df402f598f`.
   It also takes the core CLI creation guard while retaining the editor
   launcher, structured CLI errors and the Phase 1 native dependency contract.
2. `9017a616ee54ae94899575b2864090a647dbcbe3` adds write-free review, locked
   apply, targeted edits to supported Python, affected-flow checks, and worker
   tracing from the saved flow document's source path.
3. `09b9b34fa807bf3cbfc4481f9a7495151a5831ee` preserves explicit marker identity
   in the worker and adds regression checks for late sharing, task insertion
   and removal, and write-free review with an interrupted transaction.

The branch tip also carries the upstream shared-source recovery regression
tests and this handoff. Integrate with Builder's matching save client before
reviewing the complete browser save, conflict recovery and Run interaction.

## Internal HTTP contract

Send `POST /api/flows/{name}` with the session token, `graph`, `layout` and
`expectedRevision`. Use `expectedRevision: null` for a new flow. Add
`mode: "review"` to get an `allowed` decision with the proposed `source`,
`changes` as `{path, diff}` objects, `affectedFlows` as names, and
`currentRevision`. `affectedDefinitions` also lists the specific TOML paths.
Files under the project use relative paths. Configured external roots use
absolute paths. An allowed review includes `reviewToken` for the same draft.
Send the same candidate and token without `mode` to apply. Successful apply
returns the authoritative saved flow and its `revision`. A bridge restart
invalidates earlier review tokens. Layout-only applies can omit the token.

Refusals include `allowed: false`, `code` and `error`. Conflicts use HTTP 409
with `stale_revision`, `stale_review`, `review_required` or `shared_source`.
Unsupported edits use HTTP 422 with `unsupported_edit`. The current revision
is included when available. Shared-source refusals identify the affected
definitions and issue no review token. Keep the draft on every refusal.
Run continues to submit `flowName`, the latest saved `revision` and `params`.

Existing flow edits use Python byte spans and must reconstruct the requested
graph on reparse. Refusals cover edits that would reorder retained Python
statements, discard comments, or require guessing at ambiguous source or TOML.
Existing task bindings stay declared when their last graph call is removed.
Layout-only saves preserve Python and TOML bytes and file identities. Source
changes fail closed if a configured flow sidecar shares the source or its
relationship cannot be established. No shared-source override is available.
Directory locks coordinate Weavem writers, and the final precommit check
revalidates selected bytes and discovery. An unrelated filesystem writer
can still race after the final check. Pending authoring recovery is handled
when opening a flow. Review leaves pending recovery state untouched.

## Verification

On CPython 3.14.10 and Prefect 3.9.0, the private runtime snapshot at
`09b9b34fa807bf3cbfc4481f9a7495151a5831ee` passed the 75-test authoring and
HTTP suite and the 33-test saved editor, Prefect and CLI parity suite. The final
20-test shared-core recovery rerun also checked pinned artifacts and recovery
through sibling definitions. The
real worker proof used a secondary configured directory and a renamed Python
file. It observed both Prefect node values, ran a handwritten flow, retained
matching last-run records after restart and rejected gated source, metadata
and symlink changes before user code ran. The CLI launcher served the exact
Phase 1 browser assets to Chromium Headless Shell 156.0.8078.4 on loopback.
SIGINT closed the listener.

Private evidence is under
`.artifacts/weavem-item17-task_270a0d296365/runtime` in the workspace.
`unit.log`, `integration.log`, `core-safety-final.log`, `proof-final.log` and
`launch-proof.log` record the checks. Browser evidence covers launcher and
asset loading. The integrated frontend review interaction and independent
adversarial assessment remain on the Reviewer lane.
